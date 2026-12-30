"""Exact common-grid summaries from verified opportunity and FRP records."""

from fractions import Fraction

from ._work import WIDTH, require


def frac(raw):
    require(
        type(raw) is str and 1 <= len(raw) <= 64 and all(c in "0123456789/" for c in raw),
        "INVALID_UPSTREAM_RATIONAL",
    )
    value = Fraction(raw)
    require(str(value) == raw, "INVALID_UPSTREAM_RATIONAL")
    return value


def cell_box(grid, row, col):
    ox, oy = grid["origin_m"]
    side = grid["cell_size_m"]
    x, y = ox + side * col, oy + side * row
    return [x, y, x + side, y + side]


def inside(inner, outer):
    return (
        outer[0] <= inner[0] <= inner[2] <= outer[2]
        and outer[1] <= inner[1] <= inner[3] <= outer[3]
    )


def clip(a, b):
    return [max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])]


TIME_MAX = 2**50
GROUP_FIELDS = ("platform", "instrument", "collection", "processing_build", "processing_mode")


def valid_ticks(interval, *, window=False):
    return (
        type(interval) is list
        and len(interval) == 2
        and all(type(tick) is int and 0 <= tick <= TIME_MAX for tick in interval)
        and (interval[0] < interval[1] if window else interval[0] <= interval[1])
    )


def admit_scope(meter, scope, joined):
    grid = scope["grid"]
    auth, frp = joined["frp"]
    cells = grid["rows"] * grid["columns"]
    owner_count = len(auth["owners"])
    meter.charge("alignment-and-rational-width", 128 + WIDTH // 64)
    meter.charge("registered-time-grid-and-links", 96 + 24 * cells + 16 * owner_count)
    meter.charge("expected-snapshot-validation", 16)
    expected = scope.get("expected_frp_snapshot_id")
    require(
        type(expected) is str
        and 1 <= len(expected) <= 96
        and bool(expected.strip())
        and expected != "UNKNOWN"
        and all(32 <= ord(c) < 127 for c in expected),
        "INVALID_EXPECTED_FRP_SNAPSHOT",
    )
    window, closed = scope["window_us"], scope["closed_retrieval_us"]
    require(valid_ticks(window, window=True) and valid_ticks(closed), "INVALID_TEMPORAL_SCOPE")
    require(window[0] <= closed[0] <= closed[1] < window[1], "RETRIEVAL_SCOPE_OUTSIDE_WINDOW")
    require(
        auth["chart"] == scope["chart"]["id"]
        and auth["grid"] == grid
        and auth["utc_epoch"] == scope["visit"][9],
        "GRID_OR_VISIT_MISMATCH",
    )
    require(
        1 <= grid["rows"] <= 4 and 1 <= grid["columns"] <= 4 and owner_count <= 8,
        "GRID_OR_OWNER_LIMIT",
    )
    owner_defs = {owner["id"]: owner for owner in auth["owners"]}
    owners = {owner["id"]: owner for owner in frp["owners"]}
    require(owner_defs.keys() == owners.keys(), "OWNER_IDENTITY_MISMATCH")
    for owner in owner_defs.values():
        interval = owner.get("interval_us")
        # Missing or partial normalized intervals carry upstream unknown compatibility.
        require(
            interval is None
            or interval == "UNKNOWN"
            or (
                type(interval) is list
                and len(interval) == 2
                and all(
                    tick is None
                    or tick == "UNKNOWN"
                    or (type(tick) is int and 0 <= tick <= TIME_MAX)
                    for tick in interval
                )
                and (None in interval or "UNKNOWN" in interval or valid_ticks(interval))
            ),
            "INVALID_RETRIEVAL_INTERVAL",
        )
    observations = {}
    for row in range(grid["rows"]):
        for col in range(grid["columns"]):
            target = cell_box(grid, row, col)
            obs_auth, obs = joined[f"obs:{row}:{col}"]
            require(valid_ticks(obs_auth["window_us"], window=True), "INVALID_TEMPORAL_SCOPE")
            require(
                obs_auth["target_m"] == target
                and obs_auth["chart"] == scope["chart"]
                and obs_auth["visit"] == scope["visit"]
                and obs_auth["window_us"] == window
                and obs_auth["inventory"] == scope["inventory"]
                and obs_auth["envelope_evidence_ref"] == scope["envelope_evidence_ref"],
                "GRID_OR_VISIT_MISMATCH",
            )
            observations[row, col] = (target, obs_auth, obs)
    # Pin each optional link to a registered locator in the full per-cell authoritative inventory.
    occurrence_count = sum(
        len(authority["occurrences"]) for _, authority, _ in observations.values()
    )
    meter.charge("registered-source-index", 32 + 4 * occurrence_count + 8 * owner_count)
    sources = {
        index: {record["locator"]: record for record in authority["occurrences"]}
        for index, (_, authority, _) in observations.items()
    }
    links = scope.get("owner_links", {})
    require(type(links) is dict and links.keys() <= owners.keys(), "INVALID_DENSITY_REFERENCE")
    require(
        all(
            type(locator) is str and all(locator in index for index in sources.values())
            for locator in links.values()
        ),
        "INVALID_DENSITY_REFERENCE",
    )
    return observations, owner_defs, owners, sources


def group_disposition(scope, auth, ledger, owner_defs, owners):
    require(len(auth["groups"]) == len(ledger["groups"]) == 1, "INVALID_GROUP_AUTHORITY")
    group = ledger["groups"][0]
    definition = auth["groups"][0]
    require(group["id"] == definition["id"], "INVALID_GROUP_AUTHORITY")
    members = sorted(definition["owner_ids"])
    require(set(members) == owners.keys(), "INVALID_GROUP_AUTHORITY")
    eligible = [key for key in members if owners[key]["status"] == "QUALIFIED"]
    expected_scope = [scope["visit"][i] for i in (1, 2, 4, 5, 6)]
    out_of_scope = [
        key
        for key in eligible
        if owner_defs[key].get("interval_us") != scope["closed_retrieval_us"]
        or [owner_defs[key].get(name) for name in GROUP_FIELDS] != expected_scope
    ]
    expected_snapshot = scope["expected_frp_snapshot_id"]
    missing_snapshot = []
    mismatched_snapshot = []
    for key in eligible:
        owner_snapshot = owner_defs[key].get("snapshot")
        if owner_snapshot in (None, "UNKNOWN"):
            missing_snapshot.append(key)
        elif owner_snapshot != expected_snapshot:
            mismatched_snapshot.append(key)
    available = (
        group["status"] == "ROLLUP_QUALIFIED"
        and not out_of_scope
        and not missing_snapshot
        and not mismatched_snapshot
    )
    if group["status"] == "ROLLUP_QUALIFIED":
        require(
            group["included"] == len(eligible) and group["total_mw"] is not None,
            "INCONSISTENT_UPSTREAM_ROLLUP",
        )
    status = (
        ("COMPATIBLE_SUBSET" if len(eligible) < len(members) else "COMPATIBLE")
        if available
        else "UNAVAILABLE"
    )
    if available:
        reason = "EXCLUDED_MEASUREMENTS" if status == "COMPATIBLE_SUBSET" else "ROLLUP_QUALIFIED"
    elif mismatched_snapshot:
        reason = "FRP_SNAPSHOT_MISMATCH"
    elif missing_snapshot:
        reason = "FRP_SNAPSHOT_UNAVAILABLE"
    else:
        reason = (
            "GROUP_SCOPE_MISMATCH" if group["status"] == "ROLLUP_QUALIFIED" else group["status"]
        )
    disposition = {
        "status": status,
        "reason": reason,
        "expected_frp_snapshot_id": expected_snapshot,
        "snapshot_unavailable_owner_ids": missing_snapshot,
        "snapshot_mismatched_owner_ids": mismatched_snapshot,
        "candidate_owner_ids": eligible,
        "included_owner_ids": eligible if available else [],
        "out_of_scope_owner_ids": out_of_scope,
        "upstream": group,
    }
    return disposition


def density_reason(
    available, power, n, exact, contributors, detection_ids, scope, defs, sources, cell
):
    if not available:
        return "GROUP_UNAVAILABLE"
    if power is None:
        return "MEASUREMENT_UNAVAILABLE"
    if not exact:
        return "COVERAGE_UNRESOLVED"
    if n == 0:
        return "ZERO_QUALIFIED_AREA"
    links = scope.get("owner_links", {})
    if any(key not in links for key, _ in contributors):
        return "OPTIONAL_DENSITY_LINK_ABSENT"
    for key, _ in contributors:
        linked = links[key]
        if linked not in detection_ids:
            return "LINK_NOT_QUALIFIED_IN_CELL"
        owner, sample = defs[key], sources[linked]
        lo, hi = owner["interval_us"]
        a, b = sample["interval_us"]
        if not (inside(clip(owner["support_m"], cell), sample["support_m"]) and a <= lo <= hi <= b):
            return "DENSITY_SUPPORT_MISMATCH"
    return "AVAILABLE"


def scientific_join(meter, scope, joined, identity, admitted):
    observations, owner_defs, owners, sources = admitted
    auth, frp = joined["frp"]
    cell_count = len(observations)
    meter.charge("group-and-uncertainty-disposition", 96 + 24 * len(owners))
    meter.charge("owner-snapshot-binding", 16 + 8 * len(owners))
    disposition = group_disposition(scope, auth, frp, owner_defs, owners)
    included = disposition["included_owner_ids"]
    available = disposition["status"] != "UNAVAILABLE"
    meter.charge(
        "cell-join-and-support-proof", 192 + 48 * cell_count + 32 * len(owners) * cell_count
    )
    meter.charge("cell-density-disposition", 32 + 16 * cell_count + 8 * len(owners) * cell_count)
    cells = []
    grid_detections = set()
    scoped_frp = Fraction(0)
    for index, (box, _, obs) in sorted(observations.items()):
        d, q = obs["denominator_m2"], obs["qualified_m2"]
        areas = obs["areas"]
        require(
            d == scope["grid"]["cell_size_m"] ** 2
            and sum(areas.values()) == d
            and q == areas.get("FIRE_DETECTED", 0) + areas.get("VALID_NON_DETECTION", 0),
            "OPPORTUNITY_INCONSISTENT",
        )
        detection_keys = sorted(
            {
                entry["locator"]
                for entry in obs["occurrences"]
                if entry["occurrence"] == entry["representative"]
                and entry["support_overlap_m2"]
                and entry["disposition"] == {"class": "FIRE", "support": "SUPPORTED", "time": "IN"}
            }
        )
        grid_detections.update(detection_keys)
        terms = [
            (key, part)
            for key, owner in sorted(owners.items())
            for part in owner["cells"]
            if part["cell"] == list(index)
        ]
        contributions = [(key, part) for key, part in terms if key in included]
        power = (
            sum((frac(part["mw"]) for _, part in contributions), Fraction(0))
            if contributions
            else None
        )
        if power is not None:
            scoped_frp += power
        reason = density_reason(
            available,
            power,
            q,
            obs["exact"],
            contributions,
            detection_keys,
            scope,
            owner_defs,
            sources[index],
            box,
        )
        if not available:
            cell_uncertainty = "GROUP_UNAVAILABLE"
        elif len(contributions) == 1:
            cell_uncertainty = contributions[0][1]["uncertainty_status"]
        else:
            cell_uncertainty = (
                "CROSS_OWNER_COVARIANCE_UNAVAILABLE" if contributions else "MEASUREMENT_UNAVAILABLE"
            )
        cells.append(
            {
                "cell": list(index),
                "bounds_m": box,
                "areas_m2": areas,
                "target_area_m2": d,
                "qualified_area_m2": q,
                "qualified_fraction_lower": obs["coverage"],
                "qualified_fraction_upper": obs["upper"],
                "coverage_exact": obs["exact"],
                "qualified_native_detection_ids": detection_keys,
                "qualified_native_detection_count": len(detection_keys),
                "allocated_frp_mw": None if power is None else str(power),
                "allocated_frp_variance_mw2": contributions[0][1]["variance_mw2"]
                if len(contributions) == 1
                else None,
                "allocated_frp_uncertainty_status": cell_uncertainty,
                "frp_owner_terms": [
                    {
                        "owner": key,
                        "weight": part["weight"],
                        "mw": part["mw"],
                        "variance_mw2": part["variance_mw2"],
                        "uncertainty_status": part["uncertainty_status"],
                    }
                    for key, part in terms
                ],
                "qualified_area_density_mw_per_m2": str(power / q)
                if reason == "AVAILABLE"
                else None,
                "density_status": "AVAILABLE" if reason == "AVAILABLE" else "UNAVAILABLE",
                "density_reason": reason,
            }
        )
    meter.charge("conservation-and-ledger-plan", 224 + 96 * cell_count + 48 * len(owners))
    meter.charge("disposition-ledger-plan", 64 + 24 * cell_count + 32 * len(owners))
    meter.charge("snapshot-ledger-plan", 16 + 8 * len(owners))
    aggregate = {
        "source_mw": None,
        "allocated_mw": None,
        "outside_mw": None,
        "unusable_mw": None,
        "closure_error_mw": None,
        "total_variance_mw2": None,
        "uncertainty_status": "GROUP_UNAVAILABLE",
    }
    if available:
        outside = sum(frac(owners[key]["outside"]["mw"]) for key in included)
        unusable = sum(frac(owners[key]["unusable"]["mw"]) for key in included)
        total = frac(disposition["upstream"]["total_mw"])
        require(total == scoped_frp + outside + unusable, "CONSERVATION_MISMATCH")
        if len(included) == 1:
            variance = owners[included[0]]["variance_mw2"]
            uncertainty = owners[included[0]]["uncertainty_status"]
        else:
            variance, uncertainty = None, "CROSS_OWNER_COVARIANCE_UNAVAILABLE"
        aggregate.update(
            source_mw=str(total),
            allocated_mw=str(scoped_frp),
            outside_mw=str(outside),
            unusable_mw=str(unusable),
            closure_error_mw="0",
            total_variance_mw2=variance,
            uncertainty_status=uncertainty,
        )
    return {
        "format": "SANYAM-HX/AGG002/ledger-v1",
        "recipe_sha256": identity,
        "cells": cells,
        "grid_qualified_detection_ids": sorted(grid_detections),
        "grid_native_detection_count": len(grid_detections),
        "owners": [
            {
                "frp_snapshot_id": (
                    None
                    if owner_defs[owner_id].get("snapshot") == "UNKNOWN"
                    else owner_defs[owner_id].get("snapshot")
                ),
                **{
                    key: owner[key]
                    for key in (
                        "id",
                        "status",
                        "power_mw",
                        "variance_mw2",
                        "uncertainty_status",
                        "outside",
                        "unusable",
                        "attribution_gap_mw",
                    )
                },
            }
            for owner_id, owner in sorted(owners.items())
        ],
        "group": disposition,
        "frp": aggregate,
    }
