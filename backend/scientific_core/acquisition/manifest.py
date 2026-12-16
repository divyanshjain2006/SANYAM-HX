"""Separate request execution, response completeness and date coverage evidence."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from .csv_profiles import DIALECT, RAW_AREA_DIALECT, Eligibility, Row
from .scope import DAYS, PILOT, PILOT_ID, REQUESTS, Request
from .storage import RawAssetReference
from .transport import ResponseMetadata

_RESOLVED_SKIPS = {"UNAVAILABLE_STREAM", "WINDOW_OUTSIDE_REPORTED_BOUNDS"}
_SCOPE_GAPS = {"EXPECTED_PLATFORM_NOT_RETURNED", "PLATFORM_UNRESOLVED"}


@dataclass
class Receipt:
    request: Request
    disposition: str
    reason: str
    eligibility: Eligibility | None = None
    started_at: str | None = None
    retrieved_at: str | None = None
    elapsed_seconds: float | None = None
    response: ResponseMetadata | None = None
    structurally_valid: bool = False
    asset: RawAssetReference | None = None
    parsed_rows: int | None = None
    diagnostic_logical_records: int | None = None
    rows: tuple[Row, ...] = ()
    dialect: str = DIALECT


@dataclass(frozen=True)
class CoverageNotice:
    """Dated synthetic evidence for the exact planned platform (and therefore stream)."""

    platform: str
    day: date
    reports_missing: bool

    def __post_init__(self) -> None:
        if (
            self.platform
            not in {platform for request in REQUESTS for platform in request.platforms}
            or type(self.day) is not date
            or self.day not in DAYS
            or type(self.reports_missing) is not bool
        ):
            raise ValueError("A synthetic coverage notice must name an in-scope platform and day.")


def _row_counts(rows: tuple[Row, ...]) -> dict[str, int]:
    counts = Counter(row.disposition for row in rows)
    return {
        "parsed": len(rows),
        "accepted": counts["ACCEPTED"],
        "quarantined": counts["QUARANTINED"],
        "excluded": counts["EXCLUDED"],
    }


def _platform(
    receipt: Receipt, platform: str, notices: tuple[CoverageNotice, ...]
) -> dict[str, Any]:
    rows = tuple(row for row in receipt.rows if row.platform == platform)
    unknown_platform = tuple(row for row in receipt.rows if row.platform is None)
    if receipt.disposition != "SUCCEEDED":
        reason = receipt.reason
    elif not receipt.rows:
        reason = "ZERO_RETURNED_ROWS"
    elif rows:
        reason = "PLATFORM_ROWS_RETURNED"
    elif unknown_platform:
        reason = "PLATFORM_UNRESOLVED"
    else:
        reason = "EXPECTED_PLATFORM_NOT_RETURNED"

    dates = []
    for day in DAYS:
        dated_rows = tuple(row for row in rows if row.acquisition_day == day)
        ambiguous = any(row.acquisition_day in (day, None) for row in unknown_platform)
        ambiguous |= any(row.acquisition_day is None for row in rows)
        reports = {notice.reports_missing for notice in notices if notice.day == day}
        coverage = "UNVERIFIED_COVERAGE"
        if True in reports:
            coverage = (
                "COVERAGE_EVIDENCE_CONFLICT"
                if False in reports or any(row.disposition == "ACCEPTED" for row in dated_rows)
                else "KNOWN_MISSING_DAY"
            )
        dates.append(
            {
                "date": day.isoformat(),
                "coverage": coverage,
                "coverage_evidence": [
                    "SYNTHETIC_MISSING_NOTICE" if missing else "SYNTHETIC_DELIVERY_NOTICE"
                    for missing in sorted(reports)
                ],
                "counts": _row_counts(dated_rows)
                if receipt.disposition == "SUCCEEDED" and not ambiguous
                else None,
                "row_ordinals": [row.ordinal for row in dated_rows],
            }
        )
    return {
        "request_number": receipt.request.number,
        "source": receipt.request.source,
        "platform": platform,
        "disposition": reason,
        "attributed_counts": _row_counts(rows) if receipt.disposition == "SUCCEEDED" else None,
        "unresolved_platform_attribution": (
            len(unknown_platform) if receipt.disposition == "SUCCEEDED" else None
        ),
        "dates": dates,
    }


def _receipt(receipt: Receipt) -> dict[str, Any]:
    request = receipt.request
    eligibility = receipt.eligibility.as_evidence() if receipt.eligibility else None
    rows = [
        {
            **asdict(row),
            "acquisition_day": row.acquisition_day.isoformat() if row.acquisition_day else None,
            "locator": {
                "asset_id": receipt.asset.asset_id,
                "dialect": receipt.dialect,
                "logical_record_ordinal": row.ordinal,
            },
        }
        for row in receipt.rows
    ]
    return {
        "request": {
            **asdict(request),
            "method": PILOT.method,
            "host": PILOT.host,
            "region_crs84": PILOT.box,
            "dates_utc": (DAYS[0].isoformat(), DAYS[-1].isoformat()),
        },
        "disposition": receipt.disposition,
        "reason": receipt.reason,
        "eligibility": eligibility,
        "started_at": receipt.started_at,
        "retrieved_at": receipt.retrieved_at,
        "elapsed_seconds": receipt.elapsed_seconds,
        "response": receipt.response.as_evidence() if receipt.response else None,
        "structurally_valid": receipt.structurally_valid,
        "asset": asdict(receipt.asset) if receipt.asset else None,
        "parsed_rows": receipt.parsed_rows,
        "diagnostic_logical_records": receipt.diagnostic_logical_records,
        "row_counts": (
            _row_counts(receipt.rows)
            if request.platforms and receipt.disposition == "SUCCEEDED"
            else None
        ),
        "rows": rows,
    }


def build_manifest(
    receipts: list[Receipt],
    notices: tuple[CoverageNotice, ...],
    *,
    run_id: str,
    source_revision: str | None,
    python_version: str,
    logical_rows_charged: int,
    live: bool = False,
) -> dict[str, Any]:
    area_receipts = receipts[1:]
    platforms = [
        _platform(
            receipt, platform, tuple(notice for notice in notices if notice.platform == platform)
        )
        for receipt in area_receipts
        for platform in receipt.request.platforms
    ]
    succeeded = sum(receipt.disposition == "SUCCEEDED" for receipt in area_receipts)
    if not succeeded:
        execution = "FAILED_REQUEST_EXECUTION"
    elif all(
        receipt.disposition == "SUCCEEDED"
        or (receipt.disposition == "UNATTEMPTED" and receipt.reason in _RESOLVED_SKIPS)
        for receipt in area_receipts
    ):
        execution = "COMPLETE_REQUEST_EXECUTION"
    else:
        execution = "INCOMPLETE_REQUEST_EXECUTION"

    full_scope = (
        execution == "COMPLETE_REQUEST_EXECUTION"
        and succeeded == len(area_receipts)
        and not any(platform["disposition"] in _SCOPE_GAPS for platform in platforms)
        and all(
            day["coverage"] == "UNVERIFIED_COVERAGE"
            for platform in platforms
            for day in platform["dates"]
        )
    )
    if not any(receipt.structurally_valid for receipt in area_receipts):
        acquisition = "FAILED_ACQUISITION"
    elif full_scope:
        acquisition = "COMPLETE_RESPONSE_SET"
    else:
        acquisition = "PARTIAL_ACQUISITION"

    request_counts = Counter(receipt.disposition for receipt in receipts)
    responses = [receipt.response for receipt in receipts if receipt.response is not None]
    rows = tuple(row for receipt in area_receipts for row in receipt.rows)
    return {
        "pilot_id": PILOT_ID,
        "run_id": run_id,
        "source_revision": source_revision,
        "versions": {
            "mechanism": "011B1-A",
            "python": python_version,
            "dialect": RAW_AREA_DIALECT if live else DIALECT,
        },
        "data_origin": "REAL" if live else "SYNTHETIC",
        "live_authorized": live,
        "scientific_sample_qualification": "PENDING_TASK_011B2",
        "observation_opportunity": "UNVERIFIED",
        "scientific_coverage": "UNVERIFIED",
        "missing_data_table": "UNAVAILABLE_IN_TASK_011A_REVIEW_NO_REQUEST_PLANNED",
        "request_execution": execution,
        "acquisition_scope": acquisition,
        "request_counts": {
            "planned": len(receipts),
            "attempted": request_counts["SUCCEEDED"] + request_counts["FAILED"],
            "succeeded": request_counts["SUCCEEDED"],
            "failed": request_counts["FAILED"],
            "unattempted": request_counts["UNATTEMPTED"],
        },
        "request_reason_counts": dict(Counter(receipt.reason for receipt in receipts)),
        "budgets": {
            "admitted_byte_limit": PILOT.max_body_bytes,
            "logical_data_row_limit": PILOT.max_logical_rows,
            "logical_data_rows_charged": logical_rows_charged,
            "firms_weighted_transactions": None,
        },
        "bytes": {
            "received": sum(response.received_bytes for response in responses),
            "admitted": sum(response.admitted_bytes for response in responses),
            "rejected": sum(response.rejected_bytes for response in responses),
        },
        "area_row_counts": _row_counts(rows) if succeeded else None,
        "area_row_reason_counts": dict(Counter(row.reason for row in rows)),
        "receipts": [_receipt(receipt) for receipt in receipts],
        "platforms": platforms,
        "limitations": (
            "RAW_CSV_PENDING_PROVIDER_QUALIFICATION"
            if live
            else "SYNTHETIC_PROFILE_PENDING_SAMPLE_VERIFICATION",
            "RESPONSE_SET_IS_NOT_SCIENTIFIC_COVERAGE",
            "EMPTY_CSV_ONLY_COUNTS_RETURNED_ROWS",
        ),
    }
