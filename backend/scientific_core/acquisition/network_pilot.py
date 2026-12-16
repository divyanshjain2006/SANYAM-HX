"""Execute the fixed pilot through its supervised worker and durable gates."""

import re
import time
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path
from threading import Event

from .authorization import Authority, AuthorizationError, Grant, production_authority
from .csv_profiles import Eligibility
from .https_transport import LoopbackEndpoint, _loopback_exchange, _production_exchange
from .journal import BatchTiming, _Journal, open_journal
from .manifest import CoverageNotice, Receipt
from .runner import _run_authorized, _start_attempt
from .scope import BATCH_SECONDS, PILOT, Execution, Request, Scope, authorize
from .storage import SyntheticAssetStore, _ProductionAssetStore
from .transport import AdmittedBody, ProductionCredential, ResponseFailure, SyntheticCredential


def run_production_pilot(grant_id: str | None = None) -> dict:
    """Run only against a grant issued through the installed production authority."""
    if grant_id is None:
        raise AuthorizationError("DATA-03_OWNER_GRANT_REQUIRED")
    authority = production_authority()
    grant = authority.load(grant_id)
    if grant.evidence["mode"] != "PRODUCTION" or authority.validate_environment(grant) is None:
        raise AuthorizationError("PRODUCTION_AUTHORITY_REQUIRED")
    return _run_granted(authority, grant, cancel=None)


def run_authorized_loopback_pilot(
    grant_id: str,
    *,
    fixture_authority: Path,
    endpoint: LoopbackEndpoint,
    credential_channel: str,
    credential_provider: Callable[[], SyntheticCredential],
    cancel: Event | None = None,
) -> dict:
    """Verify owner-file lifecycle with artificial grants and numeric loopback only."""
    if type(endpoint) is not LoopbackEndpoint:
        raise AuthorizationError("LOOPBACK_ENDPOINT_REQUIRED")
    authority = Authority(fixture_authority, "LOOPBACK")
    grant = authority.load(grant_id)
    if credential_channel != grant.evidence["credential_channel"]:
        raise AuthorizationError("CREDENTIAL_CHANNEL_MISMATCH")
    return _run_granted(
        authority,
        grant,
        endpoint=endpoint,
        fixture_provider=credential_provider,
        cancel=cancel,
    )


def _run_granted(
    authority: Authority,
    grant: Grant,
    *,
    cancel: Event | None,
    endpoint: LoopbackEndpoint | None = None,
    fixture_provider: Callable[[], SyntheticCredential] | None = None,
) -> dict:
    live = endpoint is None
    store_type = _ProductionAssetStore if live else SyntheticAssetStore
    store = store_type(grant.asset_dir, identity=grant.asset_identity)
    store.validate()
    authority.recheck(grant)
    timing = BatchTiming.start(authority.clock_id(), grant.expires_at)
    with open_journal(
        grant.journal_dir,
        authorization=grant.evidence,
        identity=grant.journal_identity,
        timing=timing,
    ) as journal:
        authority.consume(grant, journal.run_id, timing)
        try:
            if live:
                credential = ProductionCredential(authority.credential(grant))
            else:
                credential = fixture_provider()
                if type(credential) is not SyntheticCredential:
                    raise ValueError
        except Exception:
            raise AuthorizationError("CREDENTIAL_CHANNEL_UNAVAILABLE") from None

        def authorize_slot() -> str | None:
            try:
                authority.recheck(grant)
            except AuthorizationError:
                return "BATCH_STOPPED_AUTHORIZATION"
            return None

        def exchange(request, deadline, cancelled):
            if live:
                return _production_exchange(
                    grant.evidence["grant_id"],
                    grant.evidence["grant_sha256"],
                    journal.run_id,
                    request,
                    credential,
                    deadline,
                    cancelled,
                )
            try:
                authority.claim_worker_slot(grant, journal.run_id, request.number, deadline)
            except AuthorizationError:
                raise ResponseFailure("AUTHORIZATION_FAILURE") from None
            return _loopback_exchange(endpoint, request, credential, deadline, cancelled)

        return _run_network(
            journal,
            store,
            credential,
            exchange,
            scope=PILOT,
            notices=(),
            source_revision=grant.evidence["source_revision"],
            cancel=cancel,
            request_seconds=PILOT.deadline_seconds,
            batch_seconds=BATCH_SECONDS,
            check_grant=authorize_slot,
            prior_batch_deadline=timing.deadline,
            reserve=lambda reservation: authority.reserve_worker_slot(
                grant, journal.run_id, reservation
            ),
            authorization=grant.evidence,
            live=live,
        )


def run_loopback_pilot(
    endpoint: LoopbackEndpoint,
    credential: SyntheticCredential,
    *,
    asset_dir: Path,
    journal_dir: Path,
    cancel: Event | None = None,
    scope: Scope = PILOT,
    notices: tuple[CoverageNotice, ...] = (),
    source_revision: str | None = None,
    request_seconds: float = PILOT.deadline_seconds,
    batch_seconds: float = BATCH_SECONDS,
) -> dict:
    """Run the fixed pilot against a synthetic local TLS fixture in a new journal."""
    scope = authorize(scope, Execution.SYNTHETIC)
    if type(endpoint) is not LoopbackEndpoint or type(credential) is not SyntheticCredential:
        raise PermissionError("Explicit synthetic loopback evidence is required.")
    if not 0 < request_seconds <= PILOT.deadline_seconds or not 0 < batch_seconds <= BATCH_SECONDS:
        raise ValueError("Loopback time limits must fit the approved pilot budgets.")
    if source_revision is not None and not re.fullmatch(r"[a-f0-9]{40}", source_revision):
        raise ValueError("Source revision must be a full lowercase Git SHA.")
    if not all(type(notice) is CoverageNotice for notice in notices):
        raise ValueError("Only typed synthetic coverage notices are supported.")
    if asset_dir.resolve() == journal_dir.resolve():
        raise ValueError("Raw assets and the request journal require separate directories.")
    store = SyntheticAssetStore(asset_dir)
    store.validate()
    batch_deadline = time.monotonic() + batch_seconds
    with open_journal(journal_dir) as journal:
        return _run_network(
            journal,
            store,
            credential,
            lambda request, deadline, blocked: _loopback_exchange(
                endpoint,
                request,
                credential,
                deadline,
                blocked,
            ),
            scope=scope,
            notices=notices,
            source_revision=source_revision,
            cancel=cancel,
            request_seconds=request_seconds,
            batch_seconds=batch_seconds,
            prior_batch_deadline=batch_deadline,
        )


def _run_network(
    journal: _Journal,
    store: SyntheticAssetStore,
    credential: SyntheticCredential | ProductionCredential,
    exchange: Callable,
    *,
    scope: Scope,
    notices: tuple[CoverageNotice, ...],
    source_revision: str | None,
    cancel: Event | None,
    request_seconds: float,
    batch_seconds: float,
    check_grant: Callable[[], str | None] | None = None,
    reserve: Callable[[dict], None] | None = None,
    authorization: dict | None = None,
    live: bool = False,
    prior_batch_deadline: float | None = None,
) -> dict:
    cancelled = cancel if cancel is not None else Event()
    batch_deadline = (
        prior_batch_deadline
        if prior_batch_deadline is not None
        else time.monotonic() + batch_seconds
    )

    def stop() -> str | None:
        if cancelled.is_set():
            return "BATCH_STOPPED_CANCELLED"
        if check_grant is not None and (reason := check_grant()):
            return reason
        if time.monotonic() >= batch_deadline:
            return "BATCH_STOPPED_DEADLINE"
        return None

    def attempt(
        request: Request, cap: int, eligibility: Eligibility | None
    ) -> tuple[Receipt, AdmittedBody | None]:
        if reserve is None:
            journal.dispatch(request)
            deadline = min(time.monotonic() + request_seconds, batch_deadline)
        else:
            reservation = journal.reservation(request, eligibility)
            deadline = reservation["deadline"]
            reserve(reservation)
            journal.dispatch(request, reservation)
        with ExitStack() as stack:
            receipt, body = _start_attempt(
                request,
                lambda absolute: stack.enter_context(exchange(request, absolute, cancelled)),
                credential,
                time.monotonic,
                request_seconds,
                cap,
                deadline,
            )
        if body is not None and (cancelled.is_set() or time.monotonic() >= deadline):
            receipt.reason = "CANCELLED" if cancelled.is_set() else "TRANSPORT_FAILURE"
            assert receipt.response is not None
            if not cancelled.is_set():
                receipt.response.diagnostic = "DEADLINE_EXCEEDED"
            receipt.response.rejected_bytes = receipt.response.received_bytes
            body = None
        return receipt, body

    manifest = _run_authorized(
        attempt,
        store,
        scope=scope,
        notices=notices,
        source_revision=source_revision,
        stop_requested=stop,
        record=journal.record,
        run_id=journal.run_id,
        require_media_type=True,
        live=live,
    )
    manifest["versions"]["mechanism"] = "DATA-03-A" if authorization else "DATA-02"
    if authorization is not None:
        manifest["authorization"] = authorization
    journal.finalize(manifest)
    return manifest
