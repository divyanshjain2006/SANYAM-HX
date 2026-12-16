"""Provisional CSV profiles for synthetic availability and Area responses."""

import csv
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO
from threading import Lock

from .scope import BOX, FIRST_DAY, LAST_DAY, REQUESTS, Request

DIALECT = "FIRMS_SYNTHETIC_CSV_V1"
RAW_AREA_DIALECT = "FIRMS_AREA_RAW_CSV_V1"
RAW_AVAILABILITY_DIALECT = "FIRMS_AVAILABILITY_RAW_CSV_V1"
AVAILABILITY_HEADER = ("data_id", "min_date", "max_date")
AREA_HEADER = ("latitude", "longitude", "acq_date", "satellite", "version")
PLATFORM_TOKENS = {"T": "TERRA", "A": "AQUA", "N": "SUOMI_NPP", "N20": "NOAA_20", "N21": "NOAA_21"}
_CSV_LIMIT_LOCK = Lock()


class CsvFailure(Exception):
    def __init__(self, reason: str, logical_prefix: int = 0) -> None:
        super().__init__(reason)
        self.logical_prefix = logical_prefix


@dataclass(frozen=True)
class Eligibility:
    reason: str
    bounds: tuple[tuple[date | None, date | None], ...] = ()

    def as_evidence(self) -> dict:
        return {
            "reason": self.reason,
            "bounds": [
                [item.isoformat() if item else None for item in pair] for pair in self.bounds
            ],
        }


@dataclass(frozen=True)
class Row:
    ordinal: int
    disposition: str
    reason: str
    platform: str | None = None
    acquisition_day: date | None = None


def parse_csv(
    data: bytes, header: tuple[str, ...] | None, limit: int, charset: str | None
) -> list[list[str]]:
    """Count bounded logical records. A missing header argument selects raw Area review."""
    rows: list[list[str]] = []
    try:
        if charset == "unsupported":
            raise CsvFailure("MALFORMED_RESPONSE")
        codec = "ascii" if charset == "us-ascii" else "utf-8"
        text = data.decode(codec)
        # A UTF-8 or ASCII field cannot contain more characters than the admitted body has bytes.
        # csv.field_size_limit is process-wide, so serialize this package's readers and restore it.
        with _CSV_LIMIT_LOCK:
            previous_limit = csv.field_size_limit()
            widen = previous_limit < len(data)
            if widen:
                csv.field_size_limit(len(data))
            try:
                source = csv.reader(StringIO(text, newline=""), strict=True)
                expected_header = next(source, None)
                if header is None:
                    if (
                        not expected_header
                        or len(set(expected_header)) != len(expected_header)
                        or any(
                            not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", name)
                            for name in expected_header
                        )
                        or not set(AREA_HEADER) <= set(expected_header)
                    ):
                        raise CsvFailure("MALFORMED_RESPONSE")
                elif expected_header != list(header):
                    raise CsvFailure("MALFORMED_RESPONSE")
                for row in source:
                    if len(rows) == limit:
                        raise CsvFailure("ROW_LIMIT_EXCEEDED", len(rows) + 1)
                    if row == expected_header:
                        raise CsvFailure("MALFORMED_RESPONSE", len(rows))
                    rows.append(row)
            finally:
                if widen:
                    csv.field_size_limit(previous_limit)
    except (csv.Error, UnicodeError):
        raise CsvFailure("MALFORMED_RESPONSE", len(rows)) from None
    return rows


def utc_day(value: str) -> date | None:
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    return None


def availability(rows: list[list[str]]) -> dict[str, Eligibility]:
    if not rows:
        raise CsvFailure("MALFORMED_RESPONSE")
    records: dict[str, list[tuple[date | None, date | None]]] = {
        request.source: [] for request in REQUESTS[1:]
    }
    for ordinal, row in enumerate(rows, 1):
        if len(row) != 3 or not re.fullmatch(r"[A-Za-z0-9_]{1,64}", row[0]):
            raise CsvFailure("MALFORMED_RESPONSE", ordinal - 1)
        source, earliest, latest = row
        if source in records:
            records[source].append((utc_day(earliest), utc_day(latest)))

    result = {}
    for source, observations in records.items():
        reason = "UNAVAILABLE_STREAM"
        if len(observations) > 1:
            reason = "AVAILABILITY_UNVERIFIED"
        if len(observations) == 1:
            earliest, latest = observations[0]
            if earliest is None or latest is None or earliest > latest:
                reason = "AVAILABILITY_UNVERIFIED"
            elif earliest <= FIRST_DAY and latest >= LAST_DAY:
                reason = "ELIGIBLE"
            else:
                reason = "WINDOW_OUTSIDE_REPORTED_BOUNDS"
        result[source] = Eligibility(reason, tuple(observations))
    return result


def _point(latitude: str, longitude: str) -> tuple[Decimal, Decimal] | None:
    if any(
        not re.fullmatch(r"[+-]?[0-9]{1,3}(?:\.[0-9]{1,24})?", value)
        for value in (latitude, longitude)
    ):
        return None
    try:
        lat, lon = Decimal(latitude), Decimal(longitude)
    except InvalidOperation:
        return None
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return lat, lon
    return None


def assess_rows(request: Request, records: list[list[str]]) -> tuple[Row, ...]:
    """Exercise scope dispositions in artificial rows and preserve native text in the raw asset."""
    return tuple(_assess_row(request, ordinal, row) for ordinal, row in enumerate(records, 1))


def _assess_row(request: Request, ordinal: int, row: list[str]) -> Row:
    if len(row) != len(AREA_HEADER):
        return Row(ordinal, "QUARANTINED", "FIELD_COUNT_MISMATCH")
    latitude, longitude, label, satellite, version = row
    platform = PLATFORM_TOKENS.get(satellite)
    day = utc_day(label)
    point = _point(latitude, longitude)
    disposition = "QUARANTINED"
    if platform is None:
        reason = "PLATFORM_UNRESOLVED"
    elif day is None or point is None:
        reason = "INVALID_REQUIRED_FIELD"
    else:
        disposition = "EXCLUDED"
        lat, lon = point
        expected = "6.1" if request.source == "MODIS_SP" else "2.0"
        if platform not in request.platforms:
            reason = "UNEXPECTED_PLATFORM"
        elif not FIRST_DAY <= day <= LAST_DAY:
            reason = "OUTSIDE_DATES"
        elif not BOX[0] <= lon <= BOX[2] or not BOX[1] <= lat <= BOX[3]:
            reason = "OUTSIDE_BOX"
        elif re.fullmatch(r"[0-9]+\.[0-9]+(?:NRT|RT|URT)", version):
            reason = "NON_STANDARD_MODE"
        elif re.fullmatch(r"[0-9]+\.[0-9]+", version) and version != expected:
            reason = "UNEXPECTED_COLLECTION"
        elif version != expected:
            disposition, reason = "QUARANTINED", "MODE_UNVERIFIED"
        else:
            disposition, reason = "ACCEPTED", "VALID_SAMPLE_ROW"
    return Row(ordinal, disposition, reason, platform, day)
