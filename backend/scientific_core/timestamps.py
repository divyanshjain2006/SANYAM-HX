"""Gregorian UTC representatives and acquisition support semantics."""

import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from .errors import Diagnostic, ScientificError, require

_UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-5][0-9](?:\.[0-9]{1,6})?Z")


def parse_utc(value: str) -> datetime:
    """Read an explicit UTC Z label with at most microsecond precision."""
    if isinstance(value, str) and _UTC.fullmatch(value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    raise ScientificError(
        Diagnostic("input", "INVALID_UTC", "Expected a Gregorian UTC Z timestamp.")
    )


def validate_acquisition(stamp: Mapping[str, Any]) -> None:
    """Check a structurally validated acquisition record without inferring precision."""
    precision = stamp["precision"]
    instant = parse_utc(stamp["utc"]) if stamp["utc"] is not None else None
    if instant is not None:
        aligned = {
            "DAY": (instant.hour, instant.minute, instant.second, instant.microsecond)
            == (0, 0, 0, 0),
            "MINUTE": (instant.second, instant.microsecond) == (0, 0),
            "SECOND": instant.microsecond == 0,
            "MILLISECOND": instant.microsecond % 1000 == 0,
        }
        require(
            aligned.get(precision, True),
            "TIME_PRECISION_MISMATCH",
            "Acquisition representative is inconsistent with its source precision.",
            "utc",
        )
    if "interval" in stamp:
        interval = stamp["interval"]
        start = parse_utc(interval["start_utc"])
        end = parse_utc(interval["end_utc"])
        require(
            start < end and (instant is None or start <= instant < end),
            "INVALID_ACQUISITION_INTERVAL",
            "Expected ordered half-open bounds containing any representative.",
            "interval",
        )


def has_reported_time(stamp: Mapping[str, Any]) -> bool:
    """Check representative eligibility for the documented minute-or-finer policy."""
    return (
        stamp["utc"] is not None
        and stamp["precision"] not in {"UNKNOWN", "DAY"}
        and stamp.get("interval", {}).get("basis") != "GRANULE_SUPPORT"
    )
