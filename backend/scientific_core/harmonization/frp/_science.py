"""Exact synthetic measurement calculations for ALG-04."""

from fractions import Fraction
from hashlib import sha256

from ._authority import COORD, KEY_FIELDS, known
from ._codec import tokens

MAX_VARIANCE = 2**60


def compatibility_projection(owner, shared):
    chart, grid_scope, epoch = map(known, shared)
    start, end = owner["interval_us"]
    return {
        **{field: known(owner.get(field)) for field in KEY_FIELDS},
        "chart": chart,
        "grid_scope": grid_scope,
        "utc_epoch": epoch,
        "snapshot": known(owner.get("snapshot")),
        "interval_start_us": start,
        "interval_end_us": end,
        "day_night": qualified_day_night(owner),
    }


def qualified_day_night(owner):
    value = owner["day_night"]
    return value if value in ("DAY", "NIGHT") else None


def qualified_view_angle(owner):
    value = owner["view_angle_mdeg"]
    return value if type(value) is int and 0 <= value <= 90000 else None


def area(box):
    x0, y0, x1, y1 = box
    return max(0, x1 - x0) * max(0, y1 - y0)


def intersection(a, b):
    return max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])


def measurement_eligibility(owner):
    power = owner.get("power_w")
    if (
        owner.get("validity", "VALID") != "VALID"
        or type(power) is not int
        or not 0 <= power <= 999_999_999_999
    ):
        return "MEASUREMENT_UNAVAILABLE"
    if owner.get("quantity") != "FRP":
        return "MEASUREMENT_UNAVAILABLE"
    if owner.get("unit") != "W":
        return "UNSUPPORTED_UNIT"
    if owner.get("qa") != "PASS":
        return "QA_UNQUALIFIED"
    support = known(owner.get("support_m"))
    if support is None:
        return "SUPPORT_UNKNOWN"
    if (
        type(support) is not list
        or len(support) != 4
        or any(type(bound) is not int or not -COORD <= bound <= COORD for bound in support)
    ):
        return "SUPPORT_INVALID"
    x0, y0, x1, y1 = support
    if x0 >= x1 or y0 >= y1:
        return "SUPPORT_INVALID"
    return "QUALIFIED"


def rollup(qualified, shared):
    keys = [compatibility_projection(owner, shared) for owner in qualified]
    unresolved, conflicts = [], []
    for owner, key in zip(qualified, keys, strict=True):
        missing = [field for field, value in key.items() if value is None]
        if qualified_view_angle(owner) is None:
            missing.append("view_angle_mdeg")
        if missing:
            unresolved.append({"owner_id": owner["id"], "fields": sorted(missing)})

        if key["stratum"] is not None:
            stratum_day_night, _, band = key["stratum"].partition("-")
            if stratum_day_night not in ("DAY", "NIGHT") or not band:
                conflicts.append({"owner_id": owner["id"], "fields": ["stratum"]})
            elif key["day_night"] is not None and stratum_day_night != key["day_night"]:
                conflicts.append({"owner_id": owner["id"], "fields": ["day_night", "stratum"]})

    differing_fields = (
        sorted(
            field
            for field in keys[0]
            if len({key[field] for key in keys if key[field] is not None}) > 1
        )
        if keys
        else []
    )
    details = {}
    if unresolved:
        details["unresolved"] = unresolved
    if conflicts:
        details["conflicts"] = conflicts
    if differing_fields:
        details["differing_fields"] = differing_fields

    if unresolved:
        return "ROLLUP_COMPATIBILITY_UNKNOWN", None, details
    if conflicts or differing_fields:
        return "ROLLUP_INCOMPATIBLE", None, details
    if not qualified:
        return "ROLLUP_NO_QUALIFIED_OWNERS", None, details
    if any(
        area(intersection(a["support_m"], b["support_m"]))
        for i, a in enumerate(qualified)
        for b in qualified[i + 1 :]
    ):
        return "ROLLUP_OVERLAP", None, details
    total = str(Fraction(sum(row["power_w"] for row in qualified), 10**6))
    return "ROLLUP_QUALIFIED", total, details


def admit_variance(value):
    """Check signedness and width before conversion or covariance products."""
    value = known(value)
    if value is None:
        return "VARIANCE_UNAVAILABLE", None
    if type(value) is not int or not 0 <= value <= MAX_VARIANCE:
        return "VARIANCE_INADMISSIBLE", None
    return "AVAILABLE", value


def difference_uncertainty(first, second, covariance, justified):
    first_status, first = admit_variance(first)
    second_status, second = admit_variance(second)
    statuses = (first_status, second_status)
    for reason in ("VARIANCE_INADMISSIBLE", "VARIANCE_UNAVAILABLE"):
        if reason in statuses:
            return reason, None
    covariance = known(covariance)
    if covariance is None:
        return "COVARIANCE_UNAVAILABLE", None
    if not justified:
        return "COVARIANCE_UNJUSTIFIED", None
    if (
        type(covariance) is not int
        or abs(covariance) > MAX_VARIANCE
        or covariance * covariance > first * second
    ):
        return "COVARIANCE_INADMISSIBLE", None
    return "AVAILABLE", str(Fraction(first + second - 2 * covariance, 10**12))


def weights_and_cells(owner, grid):
    box = owner["support_m"]
    whole = area(box)
    step = grid["cell_size_m"]
    origin_x, origin_y = grid["origin_m"]
    mask = {tuple(cell) for cell in grid["unusable_cells"]}
    fractions = {"unusable": Fraction(0), "outside": Fraction(1)}
    cells = []
    power = Fraction(owner["power_w"], 10**6)
    uncertainty, admitted = admit_variance(owner.get("variance_w2"))
    variance = None if admitted is None else Fraction(admitted, 10**12)

    def term(weight):
        return {
            "weight": str(weight),
            "mw": str(weight * power),
            "variance_mw2": None if variance is None else str(weight**2 * variance),
            "uncertainty_status": uncertainty,
        }

    for row in range(grid["rows"]):
        for col in range(grid["columns"]):
            x, y = origin_x + step * col, origin_y + step * row
            part = Fraction(area(intersection(box, (x, y, x + step, y + step))), whole)
            fractions["outside"] -= part
            if (row, col) in mask:
                fractions["unusable"] += part
            elif part:
                cells.append({"cell": [row, col], **term(part)})
    residuals = {name: term(weight) for name, weight in fractions.items()}
    assert sum(Fraction(row["mw"]) for row in [*cells, *residuals.values()]) == power
    return {
        "cells": cells,
        **residuals,
        "power_mw": str(power),
        "variance_mw2": None if variance is None else str(variance),
        "uncertainty_status": uncertainty,
    }


def retrieval_time(first, second, gate):
    a, b = first
    c, d = second
    if None in (a, b, c, d):
        return "TIME_UNKNOWN", None, None
    low = max(0, c - b, a - d)
    high = max(abs(a - d), abs(b - c))
    status = "ELIGIBLE" if high <= gate else "TIME_EXCEEDED" if low > gate else "TIME_INDETERMINATE"
    return status, low, high


def pair_context(first, second, policies):
    """An unresolved compatibility field can also make an FRP comparison unavailable."""
    if first["support_m"] != second["support_m"]:
        return "SUPPORT_MISMATCH"
    if (
        first["calibration"] != policies["calibration"]
        or second["calibration"] != policies["calibration"]
    ):
        return "CALIBRATION_UNSUPPORTED"
    first_day, second_day = map(qualified_day_night, (first, second))
    if None in (first_day, second_day):
        return "DAY_NIGHT_UNKNOWN"
    if first_day != second_day:
        return "DAY_NIGHT_MISMATCH"
    angles = qualified_view_angle(first), qualified_view_angle(second)
    if None in angles:
        return "ANGLE_UNKNOWN"
    if abs(angles[0] - angles[1]) > policies["angle_gate_mdeg"]:
        return "ANGLE_EXCEEDED"
    return None


def ledger(normalized, owners, components, recipe_sha256):
    association = normalized["association"]
    eligibility = {key: measurement_eligibility(owner) for key, owner in owners.items()}
    occurrence_results = []
    for row in normalized["occurrences"]:
        key = row["owner_id"]
        status = eligibility[key]
        if status == "QUALIFIED":
            state = "ATTRIBUTION_ONLY" if row["role"] == "COMPONENT" else "OWNER_VALUE"
            result = {"status": state}
        else:
            result = {
                "status": status,
                "reported_w": row["reported_w"],
                "source_ref": row["source_ref"],
            }
        occurrence_results.append({"id": row["id"], "owner_id": key, **result})
    owner_results = []
    for key, owner in owners.items():
        if eligibility[key] != "QUALIFIED":
            owner_results.append(
                {
                    "id": key,
                    "status": eligibility[key],
                    "reported_w": owner.get("power_w"),
                    "reported_unit": owner.get("unit"),
                    "qa": owner.get("qa"),
                    "validity": owner.get("validity", "VALID"),
                    "power_mw": None,
                    "variance_mw2": None,
                    "uncertainty_status": "NOT_EVALUATED",
                    "cells": [],
                    "unusable": None,
                    "outside": None,
                    "attribution_gap_mw": None,
                    "absolute_error_mw": None,
                }
            )
            continue
        gap = None
        if owner["component_coverage"] != "NONE":
            gap = str(Fraction(owner["power_w"] - sum(components[key].values()), 10**6))
        owner_results.append(
            {
                "id": key,
                "status": "QUALIFIED",
                "attribution_gap_mw": gap,
                "absolute_error_mw": "0",
                **weights_and_cells(owner, normalized["grid"]),
            }
        )
    shared = (
        normalized["chart"],
        sha256(b"".join(tokens(normalized["grid"]))).hexdigest(),
        normalized["utc_epoch"],
    )
    groups = []
    for group in normalized["groups"]:
        members = [owners[key] for key in group["owner_ids"]]
        qualified = [owner for owner in members if eligibility[owner["id"]] == "QUALIFIED"]
        status, value, details = rollup(qualified, shared)
        result = {
            "id": group["id"],
            "status": status,
            "total_mw": value,
            "included": len(qualified) if status == "ROLLUP_QUALIFIED" else 0,
            "excluded": len(members) - len(qualified),
            **details,
        }
        excluded = [
            {"owner_id": member["id"], "reason": eligibility[member["id"]]}
            for member in members
            if eligibility[member["id"]] != "QUALIFIED"
        ]
        if excluded:
            result["excluded_measurements"] = excluded
        groups.append(result)
    covariances = {tuple(row["pair"]): row for row in normalized["covariances"]}
    comparisons = []
    for m in normalized["comparison"]["modis_owner_ids"]:
        for v in normalized["comparison"]["viirs_owner_ids"]:
            first, second = owners[m], owners[v]
            cov = covariances.get((m, v), {})
            policies = normalized["policies"]
            exclusions = [
                {"owner_id": key, "reason": eligibility[key]}
                for key in (m, v)
                if eligibility[key] != "QUALIFIED"
            ]
            if exclusions:
                status, low, high = exclusions[0]["reason"], None, None
            else:
                context = pair_context(first, second, policies)
                status, low, high = retrieval_time(
                    first["interval_us"], second["interval_us"], policies["frp_gate_us"]
                )
                status = context or status
            pair_difference, variance, uncertainty = None, None, "NOT_EVALUATED"
            if status == "ELIGIBLE":
                pair_difference = str(Fraction(second["power_w"] - first["power_w"], 10**6))
                uncertainty, variance = difference_uncertainty(
                    first["variance_w2"],
                    second["variance_w2"],
                    cov.get("covariance_w2"),
                    bool(known(cov.get("evidence_ref"))),
                )
            comparisons.append(
                {
                    "pair": [m, v],
                    "status": status,
                    "time_min_us": low,
                    "time_max_us": high,
                    "difference_mw": pair_difference,
                    "variance_mw2": variance,
                    "uncertainty_status": uncertainty,
                    **({"excluded_measurements": exclusions} if exclusions else {}),
                }
            )
    return {
        "format": "SANYAM-HX/ALG04/ledger-v1",
        "recipe_sha256": recipe_sha256,
        "association": association,
        "occurrences": occurrence_results,
        "owners": owner_results,
        "groups": groups,
        "comparisons": comparisons,
    }
