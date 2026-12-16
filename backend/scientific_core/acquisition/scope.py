"""The owner-reviewed January 2024 FIRMS pilot and its execution gate."""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

PILOT_ID = "FIRMS-JAN2024-PILOT"
HOST = "firms.modaps.eosdis.nasa.gov"
BOX = (73, 26, 78, 30)
FIRST_DAY = date(2024, 1, 1)
DAYS = tuple(FIRST_DAY + timedelta(days=offset) for offset in range(5))
LAST_DAY = DAYS[-1]
DEADLINE_SECONDS = 30
MAX_BODY_BYTES = 8_454_144
MAX_LOGICAL_ROWS = 40_100
MAX_REQUESTS = 5
BATCH_SECONDS = DEADLINE_SECONDS * MAX_REQUESTS


@dataclass(frozen=True)
class Request:
    number: int
    source: str
    route_template: str
    platforms: tuple[str, ...]
    byte_limit: int
    row_limit: int


def _area(number: int, source: str, *platforms: str) -> Request:
    return Request(
        number,
        source,
        f"/api/area/csv/{{MAP_KEY}}/{source}/73,26,78,30/5/2024-01-01",
        platforms,
        2_097_152,
        10_000,
    )


REQUESTS = (
    Request(1, "ALL", "/api/data_availability/csv/{MAP_KEY}/ALL", (), 65_536, 100),
    _area(2, "MODIS_SP", "TERRA", "AQUA"),
    _area(3, "VIIRS_SNPP_SP", "SUOMI_NPP"),
    _area(4, "VIIRS_NOAA20_SP", "NOAA_20"),
    _area(5, "VIIRS_NOAA21_SP", "NOAA_21"),
)


@dataclass(frozen=True)
class Scope:
    host: str = HOST
    scheme: str = "https"
    port: int = 443
    method: str = "GET"
    accept_encoding: str = "identity"
    box: tuple[int, int, int, int] = BOX
    first_day: date = FIRST_DAY
    last_day: date = LAST_DAY
    requests: tuple[Request, ...] = REQUESTS
    max_requests: int = MAX_REQUESTS
    max_body_bytes: int = MAX_BODY_BYTES
    max_logical_rows: int = MAX_LOGICAL_ROWS
    deadline_seconds: int = DEADLINE_SECONDS
    redirects: int = 0
    retries: int = 0
    substitutions: int = 0
    max_in_flight: int = 1


PILOT = Scope()


class Execution(StrEnum):
    SYNTHETIC = "SYNTHETIC"
    LIVE = "LIVE"


def authorize(scope: Scope, execution: Execution) -> Scope:
    """Validate every fixed scope field before allowing a synthetic execution."""
    if type(scope) is not Scope or scope != PILOT:
        raise PermissionError("Request scope differs from the approved FIRMS pilot.")
    if execution is not Execution.SYNTHETIC:
        raise PermissionError("Live FIRMS execution is disabled in Task 011B1-A.")
    return PILOT
