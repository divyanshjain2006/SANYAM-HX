"""C6.1 native mask/QA and PGS scan-clock interpretation."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite

from ...errors import require

MASK = (
    "UNPROCESSED_MISSING_INPUT",
    "UNPROCESSED_OBSOLETE",
    "UNPROCESSED_OTHER_REASON",
    "NATIVE_NON_FIRE_WATER",
    "NATIVE_CLOUD",
    "NATIVE_NON_FIRE_LAND",
    "NATIVE_UNKNOWN",
    "FIRE_LOW",
    "FIRE_NOMINAL",
    "FIRE_HIGH",
)
# NASA PGS TAI93 uses elapsed SI seconds from its UTC epoch. USNO/IERS
# insertions are pinned through 2024-12-31, the verified decision horizon.
_EPOCH = datetime(1993, 1, 1, tzinfo=UTC)
_LEAPS = (
    (1993, 7),
    (1994, 7),
    (1996, 1),
    (1997, 7),
    (1999, 1),
    (2006, 1),
    (2009, 1),
    (2012, 7),
    (2015, 7),
    (2017, 1),
)
_TRANSITIONS = tuple(
    (instant, (instant - _EPOCH).days * 86400 + index)
    for index, (year, month) in enumerate(_LEAPS, start=1)
    for instant in (datetime(year, month, 1, tzinfo=UTC),)
)
_CLOCK_LIMIT = (datetime(2025, 1, 1, tzinfo=UTC) - _EPOCH).days * 86400 + len(_LEAPS)


@dataclass(frozen=True, slots=True)
class ScanClock:
    raw_tai93: float
    civil_utc: str | None
    utc: str | None
    status: str


def decode_clock(raw: float, fill: float = -2e9) -> ScanClock:
    if raw == fill:
        return ScanClock(raw, None, None, "UNAVAILABLE")
    if not isfinite(raw):
        return ScanClock(raw, None, None, "INVALID")
    if not 0 <= raw < _CLOCK_LIMIT:
        return ScanClock(raw, None, None, "CLOCK_OUTSIDE_QUALIFIED_RANGE")

    # Identify the raw civil second before rounding its fractional part.
    # Cap serialization at its last microsecond to preserve leap-second membership.
    whole = int(raw)
    fraction = min(round((raw - whole) * 1_000_000), 999_999)
    offset = 0
    for instant, tai in _TRANSITIONS:
        if whole < tai - 1:
            break
        if whole == tai - 1:
            previous = instant - timedelta(seconds=1)
            suffix = f".{fraction:06}" if fraction else ""
            label = previous.strftime("%Y-%m-%dT%H:%M:60") + suffix + "Z"
            return ScanClock(raw, label, None, "UTC_LEAP_SECOND_UNREPRESENTABLE")
        offset += 1
    utc = _EPOCH + timedelta(seconds=whole - offset, microseconds=fraction)
    label = utc.isoformat().replace("+00:00", "Z")
    return ScanClock(raw, label, label, "AVAILABLE")


def scan_support(
    frames: int, width: int, native_scan_number: int, l1_presence: int
) -> tuple[str, str, int | None]:
    if l1_presence not in (-1, 0, 1) or (
        (frames > 0 and (native_scan_number == 0 or l1_presence == 0))
        or (frames == 0 and l1_presence == 1)
    ):
        return "INCONSISTENT_SCAN_METADATA", "INVALID", None
    if frames == 0:
        return "MISSING_SCAN", "UNAVAILABLE", width
    if frames > width:
        return "INCONSISTENT_FRAME_COUNT", "INVALID", None
    if l1_presence == -1:
        return "SCAN_SUPPORT_UNAVAILABLE", "UNAVAILABLE", width - frames
    if 0 < frames < width:
        return "PARTIAL_SCAN", "UNRESOLVED", width - frames
    return "COMPLETE_FRAME_COUNT", "UNRESOLVED", 0


def mask_state(value: int) -> str:
    require(0 <= value < len(MASK), "INVALID_MASK_CODE", "MODIS mask code is outside 0–9.")
    return MASK[value]


def decode_qa(mask: int, word: int) -> dict:
    state = mask_state(mask)
    require(0 <= word <= 0xFFFFFFFF, "INVALID_QA", "MODIS algorithm QA must be unsigned 32-bit.")
    fire = mask >= 7
    processed = mask >= 3
    potential = bool(word & 32)
    active = processed and potential
    return {
        "mask_state": state,
        "qa_word_present": True,
        "qa_raw_uint32": word,
        "qa_raw_hex": f"0x{word:08x}",
        "qa_reserved_bits_set": [i for i in (6, 17, 18, 19, 29, 30, 31) if word & (1 << i)],
        "land_water_raw": word & 3,
        "bit_2_raw": (word >> 2) & 1,
        "effective_thermal_band": 21 + ((word >> 2) & 1) if active or fire else None,
        "atmospheric_correction": bool(word & 8) if processed else None,
        "day_algorithm": bool(word & 16) if processed else None,
        "potential_fire": potential if processed else None,
        "background_radius": (word >> 7) & 15 if active else None,
        "fire_tests_bits_11_to_16": (word >> 11) & 63 if active else None,
        "adjacency": "AVAILABLE" if fire else "NOT_APPLICABLE_ON_NON_FIRE",
        "adjacent_cloud": bool(word & (1 << 20)) if fire else None,
        "adjacent_water": bool(word & (1 << 21)) if fire else None,
        "sun_glint_level": (word >> 22) & 3 if active else None,
        "sun_glint_bit_23": bool(word & (1 << 23)),
        "rejection_bits_24_to_28": (word >> 24) & 31 if active else None,
        "valid_non_detection": False if not processed else None,
        "observation_opportunity": None,
    }


def decode_packed(raw: int | float, attributes: dict) -> tuple[int | float | None, str]:
    if "_FillValue" in attributes and raw == attributes["_FillValue"][1][0]:
        return None, "UNAVAILABLE"
    if not isfinite(raw):
        return None, "INVALID"
    if "valid_range" in attributes:
        lower, upper = attributes["valid_range"][1]
        if not lower <= raw <= upper:
            return None, "INVALID"
    return (
        raw * attributes["scale_factor"][1][0] if "scale_factor" in attributes else raw
    ), "AVAILABLE"
