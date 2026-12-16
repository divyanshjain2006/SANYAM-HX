"""Sequential orchestration of the synthetic-only FIRMS pilot."""

import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from platform import python_version
from typing import Any
from uuid import uuid4

from .csv_profiles import (
    AREA_HEADER,
    AVAILABILITY_HEADER,
    RAW_AREA_DIALECT,
    RAW_AVAILABILITY_DIALECT,
    CsvFailure,
    Eligibility,
    Row,
    assess_rows,
    availability,
    parse_csv,
)
from .manifest import CoverageNotice, Receipt, build_manifest
from .scope import PILOT, Execution, Request, Scope, authorize
from .storage import StorageFailure, SyntheticAssetStore
from .transport import (
    STOP_REASONS,
    AdmittedBody,
    CredentialProvider,
    Response,
    ResponseFailure,
    ResponseMetadata,
    ProductionCredential,
    SyntheticCredential,
    SyntheticTransport,
    receive,
)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _start_attempt(
    request: Request,
    exchange: Callable[[float], Response],
    credential: SyntheticCredential | ProductionCredential,
    clock: Callable[[], float],
    deadline_seconds: float,
    byte_cap: int,
    hard_deadline: float = float("inf"),
) -> tuple[Receipt, AdmittedBody | None]:
    started_at = _utc_now()
    started = clock()
    deadline = min(started + deadline_seconds, hard_deadline)
    metadata = ResponseMetadata()
    receipt = Receipt(
        request, "FAILED", "TRANSPORT_FAILURE", started_at=started_at, response=metadata
    )
    try:
        body = receive(
            lambda: exchange(deadline),
            credential,
            metadata,
            deadline=deadline,
            clock=clock,
            cap=byte_cap,
        )
    except ResponseFailure as error:
        receipt.reason = str(error)
        return receipt, None
    else:
        return receipt, body
    finally:
        receipt.elapsed_seconds = round(max(0.0, clock() - started), 6)
        if metadata.body_complete:
            receipt.retrieved_at = _utc_now()


def run_pilot(
    transport: SyntheticTransport,
    credential_provider: CredentialProvider,
    store: SyntheticAssetStore,
    *,
    execution: Execution,
    scope: Scope = PILOT,
    notices: tuple[CoverageNotice, ...] = (),
    clock: Callable[[], float] = time.monotonic,
    source_revision: str | None = None,
) -> dict[str, Any]:
    """Run a synthetic pilot and return a credential-free, JSON-ready manifest."""
    scope = authorize(scope, execution)
    if type(transport) is not SyntheticTransport or type(store) is not SyntheticAssetStore:
        raise PermissionError("A synthetic transport and asset store are required.")
    if source_revision is not None and not re.fullmatch(r"[a-f0-9]{40}", source_revision):
        raise ValueError("Source revision must be a full lowercase Git SHA.")
    if not all(type(notice) is CoverageNotice for notice in notices):
        raise ValueError("Only typed synthetic coverage notices are supported.")
    store.validate()
    transport.begin()
    try:
        credential = credential_provider()
        if type(credential) is not SyntheticCredential:
            raise ValueError
    except Exception:
        raise PermissionError("Synthetic credential provision failed.") from None

    def attempt(
        request: Request, cap: int, _eligibility: Eligibility | None
    ) -> tuple[Receipt, AdmittedBody | None]:
        return _start_attempt(
            request,
            lambda deadline: transport.get(request, credential, deadline),
            credential,
            clock,
            scope.deadline_seconds,
            cap,
        )

    return _run_authorized(
        attempt,
        store,
        scope=scope,
        notices=notices,
        source_revision=source_revision,
    )


def _run_authorized(
    attempt: Callable[[Request, int, Eligibility | None], tuple[Receipt, AdmittedBody | None]],
    store: SyntheticAssetStore,
    *,
    scope: Scope,
    notices: tuple[CoverageNotice, ...],
    source_revision: str | None,
    stop_requested: Callable[[], str | None] | None = None,
    record: Callable[[Receipt], None] | None = None,
    run_id: str | None = None,
    require_media_type: bool = False,
    live: bool = False,
) -> dict[str, Any]:
    receipts = []
    eligible: dict[str, Eligibility] = {}
    stop = None
    remaining_bytes = scope.max_body_bytes
    remaining_rows = scope.max_logical_rows
    for request in scope.requests:
        eligibility = eligible.get(request.source)
        skip = (
            stop
            or (stop_requested() if stop_requested is not None else None)
            or (eligibility.reason if eligibility and eligibility.reason != "ELIGIBLE" else None)
        )
        if skip:
            skipped = Receipt(request, "UNATTEMPTED", skip, eligibility=eligibility)
            receipts.append(skipped)
            if record is not None:
                record(skipped)
            continue

        receipt, body = attempt(request, min(request.byte_limit, remaining_bytes), eligibility)
        receipts.append(receipt)
        receipt.eligibility = eligibility
        metadata = receipt.response
        assert metadata is not None
        if body is not None:
            response_fields = metadata.response_fields
            assert response_fields is not None
            is_area = bool(request.platforms)
            row_cap = min(remaining_rows, request.row_limit)
            records = None
            try:
                if response_fields.media_type == "unsupported" or (
                    require_media_type and response_fields.media_type is None
                ):
                    raise CsvFailure("MALFORMED_RESPONSE")
                records = parse_csv(
                    body.data,
                    (None if live else AREA_HEADER) if is_area else AVAILABILITY_HEADER,
                    row_cap,
                    response_fields.charset,
                )
                remaining_rows -= len(records)
                availability_result = None if is_area else availability(records)
                receipt.structurally_valid = True
                receipt.asset = store.retain(body)
                if live:
                    receipt.dialect = RAW_AREA_DIALECT if is_area else RAW_AVAILABILITY_DIALECT
            except CsvFailure as error:
                receipt.reason = str(error)
                receipt.diagnostic_logical_records = error.logical_prefix
                if records is None:
                    remaining_rows -= min(error.logical_prefix, row_cap)
            except StorageFailure as error:
                receipt.reason = str(error)
                receipt.diagnostic_logical_records = len(records)
            else:
                receipt.disposition = "SUCCEEDED"
                receipt.parsed_rows = len(records)
                metadata.admitted_bytes = len(body.data)
                remaining_bytes -= len(body.data)
                if is_area:
                    receipt.rows = (
                        tuple(
                            Row(i, "QUARANTINED", "PENDING_SAMPLE_QUALIFICATION")
                            for i in range(1, len(records) + 1)
                        )
                        if live
                        else assess_rows(request, records)
                    )
                    receipt.reason = (
                        "VALIDATED_CSV_WITH_ROWS" if records else "VALIDATED_ZERO_RETURNED_ROWS"
                    )
                else:
                    assert availability_result is not None
                    eligible = availability_result
                    receipt.reason = "VALIDATED_AVAILABILITY"
            metadata.rejected_bytes = metadata.received_bytes - metadata.admitted_bytes

        if record is not None:
            record(receipt)
        stop = STOP_REASONS.get(receipt.reason)
        if not request.platforms and receipt.disposition != "SUCCEEDED" and not stop:
            stop = "AVAILABILITY_GATE_FAILED"

    return build_manifest(
        receipts,
        notices,
        run_id=run_id or str(uuid4()),
        source_revision=source_revision,
        python_version=python_version(),
        logical_rows_charged=scope.max_logical_rows - remaining_rows,
        live=live,
    )
