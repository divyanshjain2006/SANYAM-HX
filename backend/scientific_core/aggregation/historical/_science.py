"""Exact visit area projection and conditional sampled-detection frequencies."""

from collections import Counter
from fractions import Fraction
import json

from ._authority import plain
from ._work import blocks, require

QUALIFIED = ("FIRE_DETECTED", "VALID_NON_DETECTION")
AREAS = frozenset(
    (
        *QUALIFIED,
        "CLOUD_OBSCURED",
        "UNQUALIFIED",
        "INVALID_OBSERVATION",
        "MISSING_OBSERVATION",
        "OUTSIDE_SWATH",
        "UNKNOWN",
    )
)


def opportunity(cell, area_m2):
    """Keep the accepted distinction between opportunity and detected evidence."""
    areas = cell["areas_m2"]
    require(
        type(areas) is dict
        and areas.keys() <= AREAS
        and all(type(n) is int and 0 < n <= area_m2 for n in areas.values())
        and sum(areas.values()) == area_m2,
        "UPSTREAM_AREA_MISMATCH",
    )
    q = sum(areas.get(field, 0) for field in QUALIFIED)
    unresolved = areas.get("MISSING_OBSERVATION", 0) + areas.get("UNKNOWN", 0)
    outside = areas.get("OUTSIDE_SWATH", 0)
    ids = cell["qualified_native_detection_ids"]
    fire = bool(ids)
    exact = cell["coverage_exact"]
    lower = str(Fraction(q, area_m2))
    upper = lower if exact else str(Fraction(area_m2 - outside, area_m2))
    require(
        type(exact) is bool
        and (not exact or not unresolved)
        and (exact or q + outside < area_m2)
        and cell["qualified_area_m2"] == q
        and cell["target_area_m2"] == area_m2
        and fire == bool(areas.get("FIRE_DETECTED"))
        and cell["qualified_fraction_lower"] == lower
        and cell["qualified_fraction_upper"] == upper,
        "UPSTREAM_OPPORTUNITY_MISMATCH",
    )
    if exact and q == area_m2:
        state = "USABLE_DETECTED" if fire else "USABLE_NON_DETECTION"
    elif not exact:
        state = "OPPORTUNITY_UNRESOLVED"
    else:
        state = "PARTIAL_OPPORTUNITY" if q else "ZERO_QUALIFIED_AREA"
    return {
        "disposition": state,
        "areas_m2": areas,
        "lower": lower,
        "upper": upper,
        "detections": ids,
        "detected": fire,
        "reasons": [],
    }


def project(meter, answer, frame, slot, provenance):
    meter.charge(
        "verified-common-grid-projection", 160 + 5 * blocks(len(answer.recipe) + len(answer.ledger))
    )
    recipe, ledger = json.loads(answer.recipe), json.loads(answer.ledger)
    scope = recipe["scope"]
    visit = scope["visit"]
    stratum = frame["strata"][slot["stratum"]]
    require(
        len(visit) == 10
        and tuple(visit[i] for i in (0, 1, 2, 7, 8, 9)) == slot["acquisition"]
        and [visit[i] for i in range(3, 7)]
        == [stratum[field] for field in ("product", "collection", "processing_build", "mode")]
        and tuple(scope["window_us"]) == slot["window"],
        "UPSTREAM_ACQUISITION_MISMATCH",
    )
    require(
        scope["grid"] == plain(frame["grid"])
        and scope["chart"] == plain(frame["chart"])
        and len(ledger["cells"]) == frame["grid"]["rows"] * frame["grid"]["columns"],
        "UPSTREAM_GRID_MISMATCH",
    )
    cells = [cell for cell in ledger["cells"] if cell["cell"] == [0, 0]]
    require(len(cells) == 1, "UPSTREAM_GRID_MISMATCH")
    cell = cells[0]
    require(
        cell["cell"] == [0, 0]
        and cell["bounds_m"] == plain(frame["target_m"])
        and ledger["recipe_sha256"] == provenance["recipe"]["sha256"],
        "UPSTREAM_GRID_MISMATCH",
    )
    return opportunity(cell, 4)


def summarize(meter, frame, periods, visits):
    # Each row is visited once per allowed window, with bounded integer ratios.
    meter.charge(
        "period-assignment-and-counts", 128 + 32 * len(visits) + 24 * len(periods) * len(visits)
    )
    summaries, unassigned = [], []
    bins = {(p["id"], s): [] for p in periods for s in frame["strata"]}
    boundary = Counter()
    for visit in visits:
        a, b = visit["window"]
        overlaps = [p for p in periods if p["window"][0] < b and a < p["window"][1]]
        matches = [p for p in overlaps if p["window"][0] <= a and b <= p["window"][1]]
        if matches:
            bins[matches[0]["id"], visit["stratum"]].append(visit)
        else:
            names = sorted(p["id"] for p in overlaps)
            boundary.update((name, visit["stratum"]) for name in names)
            unassigned.append(
                {
                    **visit,
                    "candidate_periods": names,
                    "assignment": "BOUNDARY_UNRESOLVED" if names else "OUTSIDE_SELECTION",
                }
            )
    for (period, stratum), rows in sorted(bins.items()):
        counts = Counter(row["disposition"] for row in rows)
        k = counts["USABLE_DETECTED"]
        n = k + counts["USABLE_NON_DETECTION"]
        complete = frame["complete"][stratum]
        unresolved = boundary[period, stratum]
        summaries.append(
            {
                "period": period,
                "stratum": stratum,
                "detected_usable": k,
                "usable": n,
                "sampled_frequency": str(Fraction(k, n)) if n else None,
                "frequency_disposition": "CONDITIONAL_ON_RETAINED_VISITS"
                if n
                else "UNKNOWN_NO_USABLE_VISIT",
                "sampling_uncertainty": "NOT_ESTIMATED",
                "listed_visits": len(rows),
                "frame_complete": complete,
                "boundary_unassigned": unresolved,
                "admitted_visits": sum(row["detected"] is not None for row in rows),
                "rejected_visits": counts["EVIDENCE_REJECTED"],
                "known_detected_nonusable": sum(
                    row["detected"] is True and row["disposition"] != "USABLE_DETECTED"
                    for row in rows
                ),
                "usable_share_of_frame": str(Fraction(n, len(rows)))
                if rows and complete and not unresolved and not counts["EVIDENCE_REJECTED"]
                else None,
                "disposition_counts": dict(counts),
                "visits": rows,
            }
        )
    return {"summaries": summaries, "unassigned": unassigned}
