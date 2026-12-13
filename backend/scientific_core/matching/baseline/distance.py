"""Spherical centroid distance for pairs of CRS84 degree coordinates."""

from math import atan2, cos, fsum, hypot, pi, radians, sin, sqrt
from sys import float_info

from ...errors import require

type Position = tuple[float, float]


def validate_radius(radius_m: float) -> None:
    require(
        type(radius_m) in (int, float) and 0 < radius_m <= float_info.max / pi,
        "INVALID_SPHERICAL_RADIUS",
        "Radius must be positive and permit a finite half circumference in metres.",
    )


def haversine_distance_m(first: Position, second: Position, *, earth_radius_m: float) -> float:
    """Return the minor great-circle arc in metres for (longitude, latitude)."""
    validate_radius(earth_radius_m)
    for position in (first, second):
        require(
            isinstance(position, (list, tuple))
            and len(position) == 2
            and all(type(value) in (int, float) for value in position)
            and -180 <= position[0] <= 180
            and -90 <= position[1] <= 90,
            "INVALID_CRS84_POSITION",
            "Expected finite longitude and latitude in degrees within CRS84 bounds.",
        )
    return _distance_m(first, second, earth_radius_m)


def _distance_m(first: Position, second: Position, radius_m: float) -> float:
    """Evaluate the arc after position and radius validation by the caller."""
    lon1, lat1 = first
    lon2, lat2 = second
    low, high = min(lon1, lon2), max(lon1, lon2)
    gap = high - low
    if gap > 180:
        gap = fsum((360, low, -high))
    complement = abs(fsum((180, low, -high)))

    # The longitude term vanishes exactly at either pole.
    cos1 = cos(radians(lat1)) if abs(lat1) < 90 else 0.0
    cos2 = cos(radians(lat2)) if abs(lat2) < 90 else 0.0
    weight = sqrt(cos1 * cos2)
    short_chord = hypot(sin(radians(lat2 - lat1) / 2), weight * sin(radians(gap) / 2))
    # Haversine to the antipode gives the complementary half chord without 1-a.
    opposite_chord = hypot(sin(radians(lat2 + lat1) / 2), weight * sin(radians(complement) / 2))
    return (2 * atan2(short_chord, opposite_chord)) * radius_m
