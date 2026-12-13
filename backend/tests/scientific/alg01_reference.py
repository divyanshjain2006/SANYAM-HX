"""Independent standard-library oracle for valid, qualified synthetic centroids.

Uses the vector central angle atan2(|u × v|, u · v), exhaustive Cartesian
enumeration, and native Python UTC parsing. Imports no production science.
"""

from datetime import datetime
from math import atan2, cos, fsum, hypot, radians, sin
from typing import Any


def _vector(position: tuple[float, float]) -> tuple[float, float, float]:
    longitude, latitude = map(radians, position)
    if abs(position[1]) == 90:
        return 0.0, 0.0, sin(latitude)
    return cos(latitude) * cos(longitude), cos(latitude) * sin(longitude), sin(latitude)


def _vector_distance(left: tuple[float, ...], right: tuple[float, ...], radius: float) -> float:
    ax, ay, az = left
    bx, by, bz = right
    sine = hypot(ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx)
    cosine = fsum((ax * bx, ay * by, az * bz))
    return radius * atan2(sine, cosine)


def vector_distance(
    first: tuple[float, float], second: tuple[float, float], radius: float
) -> float:
    return _vector_distance(_vector(first), _vector(second), radius)


def exhaustive(
    payload: dict[str, Any], radius: float, distance_limit: float, time_limit: float
) -> dict[tuple[str, str], tuple[float, float]]:
    products = {row["descriptor_id"]: row["instrument"] for row in payload["products"]}
    sides: dict[str, list] = {"MODIS": [], "VIIRS": []}
    for row in payload["observations"]:
        stamp = row["acquisition"]
        if (
            row["position"] is None
            or row.get("source_detection") is False
            or stamp["utc"] is None
            or stamp["precision"] in ("DAY", "UNKNOWN")
            or stamp.get("interval", {}).get("basis") == "GRANULE_SUPPORT"
        ):
            continue
        sides[products[row["descriptor_id"]]].append(
            (row["observation_id"], _vector(row["position"]), datetime.fromisoformat(stamp["utc"]))
        )
    matches = {}
    for mid, mpos, mt in sides["MODIS"]:
        for vid, vpos, vt in sides["VIIRS"]:
            # Evaluate both metrics for every pair to serve as an exhaustive timing comparator.
            separation = _vector_distance(mpos, vpos, radius)
            seconds = abs((mt - vt).total_seconds())
            if separation <= distance_limit and seconds <= time_limit:
                matches[mid, vid] = separation, seconds
    return matches
