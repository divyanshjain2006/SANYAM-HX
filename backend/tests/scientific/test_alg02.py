"""Analytical and publication checks for the controlled synthetic ALG-02 lane."""

from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re

import pytest

from alg01_fixtures import SyntheticPoint, run_id, synthetic_payload
from scientific_core import ScientificBundle, identity
from scientific_core.configuration import validate_configuration
from scientific_core.errors import ScientificError
from scientific_core.matching import footprint
from scientific_core.matching.footprint import (
    ALGORITHM_VERSION,
    CHART,
    FootprintCandidate,
    evaluate_footprint,
    prepare_footprint,
    run_footprint,
    verify_publication,
)
from scientific_core.matching.footprint.metrics import (
    GRID_PER_METRE,
    IndeterminateGeometry,
    InvalidSupport,
    measure_pair,
    qualify,
)

FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "alg02_analytical.json").read_bytes())
STAMP = "2000-01-02T00:00:00Z"


def shape(wkt):
    rings = [
        [
            [int(Fraction(axis) * GRID_PER_METRE) for axis in point.split()]
            for point in text.split(",")
        ]
        for text in re.findall(r"\(([^()]+)\)", wkt)
    ]
    if wkt.startswith("MULTIPOLYGON"):
        # The frozen multipart fixture has one shell per part.
        return {"type": "MultiPolygon", "coordinates": [[ring] for ring in rings]}
    return {"type": "Polygon", "coordinates": rings}


SHAPES = {name: shape(wkt) for name, wkt in FIXTURES["shapes"].items()}


@pytest.mark.parametrize("case", FIXTURES["analytical"], ids=lambda row: row[0])
def test_frozen_exact_analytical(case):
    _, a, b, wanted = case
    metrics = measure_pair(qualify(SHAPES[a]), qualify(SHAPES[b]))
    area_a, area_b, common, distance2 = map(Fraction, wanted[:4])
    union = area_a + area_b - common
    assert (
        metrics.modis_area_m2,
        metrics.viirs_area_m2,
        metrics.intersection_area_m2,
        metrics.separation_squared_m2,
        metrics.union_area_m2,
        metrics.contact,
    ) == (area_a, area_b, common, distance2, union, wanted[4])
    assert (
        metrics.iou,
        metrics.modis_overlap,
        metrics.viirs_overlap,
        metrics.smaller_footprint_overlap,
    ) == (
        common / union,
        common / area_a,
        common / area_b,
        common / min(area_a, area_b),
    )


def test_non_grid_intersection_certifies_rational_area():
    # The line y=2x/3 meets x=1 at y=2/3. Triangle area is x*y/2.
    a = shape("POLYGON ((0 0, 3 0, 3 2, 0 0))")
    b = shape("POLYGON ((0 0, 1 0, 1 2, 0 2, 0 0))")
    assert measure_pair(qualify(a), qualify(b)).intersection_area_m2 == Fraction(1, 3)


@pytest.mark.parametrize(
    "wkt",
    [
        "POLYGON ((0 0, 1 1, 2 2, 0 0))",
        "POLYGON ((0 0, 3 0, 3 3, 0 3))",
        "POLYGON ((0 0, 3 0, 1 0, 3 3, 0 3, 0 0))",
        FIXTURES["shapes"]["bow-tie"],
        "POLYGON ((0 0, 4 0, 4 4, 0 4, 0 0), (3 3, 5 3, 5 5, 3 5, 3 3))",
        "POLYGON ((0 0, 4 0, 4 4, 0 4, 0 0), (2 0, 3 2, 2 4, 1 2, 2 0))",
        "POLYGON ((0 0, 8 0, 8 8, 0 8, 0 0), (1 1, 6 1, 6 6, 1 6, 1 1), (2 2, 3 2, 3 3, 2 3, 2 2))",
        "MULTIPOLYGON (((0 0, 2 0, 2 2, 0 2, 0 0)), ((2 0, 4 0, 4 2, 2 2, 2 0)))",
        "MULTIPOLYGON (((0 0, 2 0, 2 2, 0 2, 0 0)), ((1 0, 4 0, 4 2, 1 2, 1 0)))",
    ],
)
def test_invalid_topologies(wkt):
    with pytest.raises(InvalidSupport):
        qualify(shape(wkt))


def test_valid_point_touches_and_multipart_hole_parity():
    shell = shape("POLYGON ((0 0, 6 0, 6 6, 0 6, 0 0), (0 3, 2 2, 2 4, 0 3))")
    polygon = qualify(shell)
    assert polygon.area / GRID_PER_METRE**2 == 34
    island = shape("POLYGON ((3 3, 4 3, 4 4, 3 4, 3 3))")
    multipart = {
        "type": "MultiPolygon",
        "coordinates": [
            SHAPES["hole"]["coordinates"],
            [[[x + 200 * GRID_PER_METRE, y] for x, y in island["coordinates"][0]]],
        ],
    }
    assert qualify(multipart).area / GRID_PER_METRE**2 == 21
    touching = shape("MULTIPOLYGON (((0 0, 2 0, 2 2, 0 2, 0 0)), ((2 2, 4 2, 4 4, 2 4, 2 2)))")
    assert qualify(touching).area / GRID_PER_METRE**2 == 8


@pytest.mark.parametrize("bad", [True, 0.5, float("inf"), 10**12 + 1])
def test_grid_checks(bad):
    polygon = deepcopy(SHAPES["a"])
    polygon["coordinates"][0][1][0] = bad
    with pytest.raises(InvalidSupport):
        qualify(polygon)


def geometry_record(observation, method):
    geometry = {
        "observation_id": observation["observation_id"],
        "quality": "SWATH_RECONSTRUCTED",
        "crs": "OGC:CRS84",
        "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]},
        "method": method,
        "source_refs": [observation["source_record_id"]],
        "missing_reasons": {},
        "derivation_run_id": observation["ingestion_run_id"],
    }
    geometry["geometry_id"] = identity.geometry_id(geometry)
    return geometry


def build(rows):
    payload, artifacts = synthetic_payload(
        [SyntheticPoint(sensor, (0, 0), us / GRID_PER_METRE) for _, sensor, _, us in rows]
    )
    # Uses the existing fixture-generated source data. The synthetic fixture run
    # may own both ingestion and geometry derivation under the shared contract.
    ingest = payload["runs"][0]
    ingest["purpose"] = "SYNTHETIC_FIXTURE"
    ingest["recipe_id"] = identity.recipe_id(ingest)
    names, selected, geometries = {}, {}, {}
    for (name, _, support, _), obs in zip(rows, payload["observations"], strict=True):
        obs_id = obs["observation_id"]
        names[name] = obs_id
        if support is not None:
            geometry = geometry_record(obs, "alg02-synthetic")
            payload["geometries"].append(geometry)
            selected[obs_id] = geometry["geometry_id"]
            geometries[geometry["geometry_id"]] = support
    planar = {
        "kind": "ALG02_PLANAR_SUPPORTS_V1",
        "chart": CHART,
        "units": "m",
        "geometries": geometries,
    }
    return payload, artifacts, selected, planar, names


def config(**changes):
    base = {
        "schema_version": "0.1.0",
        "identity_version": "1",
        "algorithm": "DETERMINISTIC_FOOTPRINT",
        "algorithm_version": ALGORITHM_VERSION,
        "maturity": "EXPERIMENTAL",
        "max_acquisition_delta_s": 1800,
        "time_policy": "REPORTED_UTC_MINUTE_OR_FINER",
        "parameters": {
            "spatial_relation": "POSITIVE_AREA_INTERSECTION",
            "allowed_geometry_qualities": ["SWATH_RECONSTRUCTED"],
        },
    }
    return validate_configuration({**base, **changes})


def prepare(case, *, qc=(), attempt=43, settings=None):
    source, artifacts, selected, support, _ = case
    return prepare_footprint(
        ScientificBundle(source, artifacts),
        settings or config(),
        run_id=run_id(attempt),
        geometry_ids_by_observation=selected,
        planar_supports=support,
        qc_exclusion_ids=qc,
        started_at=STAMP,
    )


def replay(case, **kwargs):
    trusted = prepare(case, **kwargs)
    candidate = evaluate_footprint(trusted, finished_at=STAMP)
    return verify_publication(trusted, candidate)


def test_frozen_98_pair_graph_and_four_orderings():
    rows = [
        (name, sensor.upper(), SHAPES[support], time)
        for sensor in ("modis", "viirs")
        for name, support, time in FIXTURES["graph"][sensor]
    ]
    case = build(rows)
    labels = {obs: name for name, obs in case[-1].items()}
    dispositions = {
        name: state
        for state, names in FIXTURES["expected_positive_dispositions"].items()
        for name in names
    }
    expected = {
        ("m-long", "v-at-time"),
        ("m-long", "v-below-time"),
        ("m-long-duplicate-location", "v-at-time"),
        ("m-long-duplicate-location", "v-below-time"),
        ("m-square", "v-contained"),
        ("m-square", "v-sliver"),
        ("m-hole", "v-cross-hole"),
        ("m-multi", "v-multi"),
    }
    baseline = replay(case).result.to_dict()
    edges = baseline["candidate_associations"]
    assert len(edges) == 98
    assert {
        (labels[r["modis_observation_id"]], labels[r["viirs_observation_id"]])
        for r in edges
        if r["outcome"] == "ELIGIBLE"
    } == expected
    assert {
        labels[d["observation_id"]]: d["state"] for d in baseline["dispositions"]
    } == dispositions
    for left, right in ((True, False), (False, True), (True, True)):
        shuffled = deepcopy(case)
        observations = shuffled[0]["observations"]
        observations[:7] = observations[:7][::-1] if left else observations[:7]
        observations[7:] = observations[7:][::-1] if right else observations[7:]
        shuffled[0]["geometries"].reverse()
        assert replay(shuffled).result.to_dict() == baseline


@pytest.fixture
def control(monkeypatch):
    square = SHAPES["inside"]
    separate = shape("POLYGON ((12 1, 13 1, 13 2, 12 2, 12 1))")
    case = build(
        [
            ("m0", "MODIS", square, 0),
            ("m1", "MODIS", separate, 0),
            ("m2", "MODIS", None, 0),
            ("v0", "VIIRS", square, 0),
            ("v1", "VIIRS", shape("POLYGON ((1 1, 2 1, 2 3, 1 3, 1 1))"), 0),
            ("v2", "VIIRS", SHAPES["bow-tie"], 0),
        ]
    )
    data, _, selected, supports, names = case
    alt = geometry_record(data["observations"][0], "alg02-alternate")
    data["geometries"].append(alt)
    supports["geometries"][alt["geometry_id"]] = separate
    for row in data["observations"][:2]:
        qc = {
            "observation_id": row["observation_id"],
            "run_id": row["ingestion_run_id"],
            "rule_id": "test-alg02-qc",
            "rule_version": "1",
            "severity": "ERROR",
            "outcome": "FAIL",
            "reason_code": "SYNTHETIC_QC_EXCLUSION",
            "evidence_refs": [row["source_record_id"]],
        }
        qc["qc_id"] = identity.qc_id(qc)
        data["qc_results"].append(qc)

    # A narrowly injected certification failure recreates the frozen mixed F2
    # case without adding any execution-time failure injection to runtime.
    def fail_one(left, right, *, meter=None):
        if (
            left.area == GRID_PER_METRE**2
            and right.area == 2 * GRID_PER_METRE**2
            and left == qualify(square)
        ):
            raise IndeterminateGeometry("Injected scientific verification fault")
        return measure_pair(left, right, meter=meter)

    monkeypatch.setattr(footprint, "measure_pair", fail_one)
    return case, alt["geometry_id"], names, selected


def test_four_pairs_six_dispositions_and_public_entry(control):
    case, _, names, _ = control
    published = replay(case)
    labels = {obs: key for key, obs in names.items()}
    assert len(published.result.candidate_associations) == 4
    assert {labels[d["observation_id"]]: d["state"] for d in published.result.dispositions} == {
        "m0": "AMBIGUOUS",
        "m1": "UNMATCHED",
        "m2": "NOT_EVALUATED",
        "v0": "HAS_ELIGIBLE_EDGE",
        "v1": "AMBIGUOUS",
        "v2": "NOT_EVALUATED",
    }
    assert {r["outcome"] for r in published.result.candidate_associations} == {
        "ELIGIBLE",
        "AMBIGUOUS",
        "REJECTED",
    }
    payload, assets, selected, support, _ = case
    readback = run_footprint(
        ScientificBundle(payload, assets),
        config(),
        run_id=run_id(43),
        geometry_ids_by_observation=selected,
        planar_supports=support,
        started_at=STAMP,
        finished_at=STAMP,
    )
    assert published.result.to_dict() == readback.result.to_dict()
    assert published.bundle.artifacts == readback.bundle.artifacts


def with_mutated_outputs(trusted, mutation, *, rehash=True):
    candidate = evaluate_footprint(trusted, finished_at=STAMP)
    run = candidate.run
    fields = [row["ref"] for row in run["outputs"]]
    artifacts = dict(candidate.artifacts)
    ledger, result = (json.loads(artifacts[ref]) for ref in fields)
    mutation(ledger, result)
    artifacts.update(zip(fields, map(identity.canonical_bytes, (ledger, result)), strict=True))
    if rehash:
        run = {
            **run,
            "outputs": [
                {"ref": ref, "sha256": sha256(artifacts[ref]).hexdigest()} for ref in fields
            ],
        }
    return FootprintCandidate(run, artifacts)


@pytest.mark.parametrize(
    ("case_name", "diagnostic"),
    [
        ("omitted_stale", "ALG02_OUTPUT_CHECKSUM"),
        ("omitted_rehashed", "ALG02_MISSING_PAIR"),
        ("duplicate", "ALG02_DUPLICATE_PAIR"),
        ("unexpected", "ALG02_UNEXPECTED_PAIR"),
        ("missing_edge", "ALG02_MISSING_EDGE"),
        ("unmatched", "ALG02_UNSUPPORTED_UNMATCHED"),
        ("unselected", "ALG02_UNSELECTED_GEOMETRY"),
        ("wrong_owner", "ALG02_GEOMETRY_OWNER"),
        ("invalid_eligibility", "ALG02_EVIDENCE_MISMATCH"),
        ("altered_metrics", "ALG02_EVIDENCE_MISMATCH"),
        ("false_certificate", "ALG02_EVIDENCE_MISMATCH"),
        ("alternative_policy", "ALG02_EVIDENCE_MISMATCH"),
        ("ledger_support_hash", "ALG02_EVIDENCE_MISMATCH"),
    ],
)
def test_submitted_outputs_cannot_define_scientific_truth(control, case_name, diagnostic):
    case, alternate, ids, selected = control
    trusted = prepare(case)

    def change(ledger, results):
        unresolved = next(row for row in ledger if row["outcome"] == "AMBIGUOUS")
        eligible = next(edge for edge in results["edges"] if edge["outcome"] == "ELIGIBLE")
        if case_name.startswith("omitted"):
            ledger.remove(unresolved)
            results["edges"] = [row for row in results["edges"] if row["outcome"] != "AMBIGUOUS"]
        if case_name.startswith("omitted") or case_name == "unmatched":
            for row in results["dispositions"]:
                if row["observation_id"] == ids["v1"]:
                    row.update(state="UNMATCHED", reason_codes=["NO_ELIGIBLE_EDGE_IN_SEARCH_SCOPE"])
        if case_name == "duplicate":
            ledger.append(deepcopy(ledger[0]))
        if case_name == "unexpected":
            ledger.append({**ledger[0], "endpoints": [ids["m2"], ids["v0"]]})
        if case_name == "missing_edge":
            results["edges"].remove(eligible)
        if case_name == "unselected":
            eligible["modis_geometry_id"] = alternate
            next(row for row in ledger if row["outcome"] == "ELIGIBLE")["geometry_ids"][0] = (
                alternate
            )
        if case_name == "wrong_owner":
            eligible["modis_geometry_id"] = selected[ids["v0"]]
        if case_name == "invalid_eligibility":
            next(edge for edge in results["edges"] if edge["outcome"] == "REJECTED").update(
                outcome="ELIGIBLE",
                intersection_area_m2=1,
                polygon_separation_m=0,
            )
        if case_name == "altered_metrics":
            eligible["iou"] = 0.5
        if case_name == "false_certificate":
            unresolved["reason"] = "TIME_GATE_EXCEEDED"
        if case_name == "alternative_policy":
            ledger[0]["policy_sha256"] = "0" * 64
        if case_name == "ledger_support_hash":
            ledger[0]["support"]["sha256"] = "0" * 64

    candidate = with_mutated_outputs(trusted, change, rehash=case_name != "omitted_stale")
    with pytest.raises(ScientificError) as error:
        verify_publication(trusted, candidate)
    assert error.value.diagnostic.code == diagnostic


def test_support_selection_and_qc_authority(control):
    case, alternate, names, selected = control
    trusted = prepare(case)
    modified = deepcopy(case)
    modified[2][names["m0"]] = selected[names["v0"]]
    with pytest.raises(ScientificError) as error:
        prepare(modified)
    assert error.value.diagnostic.code == "ALG02_GEOMETRY_OWNER"

    changed = deepcopy(case)
    changed[3]["geometries"][selected[names["m0"]]] = changed[3]["geometries"][alternate]
    other_run = evaluate_footprint(prepare(changed), finished_at=STAMP)
    assert other_run.run["recipe_id"] != trusted.run_template["recipe_id"]
    with pytest.raises(ScientificError) as error:
        verify_publication(trusted, other_run)
    assert error.value.diagnostic.code == "ALG02_SUPPORT_ARTIFACT"

    data = case[0]
    fail_m0, fail_m1 = [qc["qc_id"] for qc in data["qc_results"]]
    base_qc, alt_qc = prepare(case, qc=[fail_m1]), prepare(case, qc=[fail_m0])
    base, alt = [evaluate_footprint(item, finished_at=STAMP) for item in (base_qc, alt_qc)]
    assert base.run["recipe_id"] != alt.run["recipe_id"]
    assert [
        edge["modis_observation_id"]
        for edge in verify_publication(base_qc, base).result.candidate_associations
        if edge["outcome"] == "ELIGIBLE"
    ] == [names["m0"]]
    assert not any(
        edge["outcome"] == "ELIGIBLE"
        for edge in verify_publication(alt_qc, alt).result.candidate_associations
    )
    with pytest.raises(ScientificError) as error:
        verify_publication(
            alt_qc,
            FootprintCandidate({**alt.run, "recipe_id": base.run["recipe_id"]}, alt.artifacts),
        )
    assert error.value.diagnostic.code == "ALG02_RUN_RECIPE"

    varied = deepcopy(case)
    varied[0]["qc_results"][0]["reason_code"] += "_CHANGED"
    assert prepare(varied, qc=[fail_m0]).run_template["recipe_id"] != alt.run["recipe_id"]
    varied[0]["qc_results"][0]["outcome"] = "NOT_EVALUATED"
    with pytest.raises(ScientificError) as error:
        prepare(varied, qc=[fail_m0])
    assert error.value.diagnostic.code == "ALG02_QC_SELECTION"

    varied = deepcopy(case)
    varied[0]["observations"][3]["acquisition"]["utc"] = "2000-01-01T00:31:00Z"
    assert prepare(varied).run_template["recipe_id"] != trusted.run_template["recipe_id"]
    assert not any(
        edge["outcome"] == "ELIGIBLE" for edge in replay(varied).result.candidate_associations
    )
    shuffled = deepcopy(case)
    for group in shuffled[0].values():
        if isinstance(group, list):
            group.reverse()
    assert (
        prepare(shuffled, qc=[fail_m1, fail_m0]).manifest
        == prepare(case, qc=[fail_m0, fail_m1]).manifest
    )
    assert prepare(case, attempt=44).run_template["recipe_id"] == trusted.run_template["recipe_id"]

    bad_chart = deepcopy(case)
    bad_chart[3]["units"] = "degrees"
    with pytest.raises(ScientificError) as error:
        prepare(bad_chart)
    assert error.value.diagnostic.code == "ALG02_CHART"


def test_two_operand_enclosure_controls_are_covered_without_an_index():
    for control in FIXTURES["enclosure_controls"]:
        a, b = (tuple(map(Fraction, bounds)) for bounds in control["raw"])
        ea, eb = map(Fraction, control["errors_m"])
        distance = Fraction(control["buffer_m"])
        gap = max(max(a[i] - b[i + 2], b[i] - a[i + 2]) for i in range(2))
        assert (gap <= distance + ea) == control["expected_old_hit"]
        assert gap <= distance + ea + eb
        left, right = (qualify(SHAPES[name]) for name in control["shapes"])
        measured = measure_pair(left, right)
        if distance:
            assert measured.separation_squared_m2 == distance**2
        else:
            assert measured.intersection_area_m2 > 0
    # Unequal inward errors at exact equality. Both positive and negative
    # origins exercise translation invariance of the analytical gap.
    d, ea, eb = Fraction(5), Fraction(1, 10), Fraction(3, 10)
    for offset in (-999990, 999990):
        assert (offset + d + eb) - (offset - ea) == d + ea + eb
        assert (offset + d + eb) - (offset - ea) > d + ea


def test_effective_qc_rejects_preexisting_nonfail_record(control):
    case, _, _, _ = control
    payload = case[0]
    nonfail = {
        **payload["qc_results"][0],
        "rule_id": "historical-not-evaluated",
        "outcome": "NOT_EVALUATED",
        "severity": "WARNING",
    }
    nonfail["qc_id"] = identity.qc_id(nonfail)
    payload["qc_results"].append(nonfail)
    with pytest.raises(ScientificError) as error:
        prepare(case, qc=[nonfail["qc_id"]])
    assert error.value.diagnostic.code == "ALG02_QC_SELECTION"


def test_exact_cutoff_excludes_one_microsecond_and_empty_opposite_search():
    a = SHAPES["a"]
    case = build(
        [
            ("m0", "MODIS", a, 0),
            ("v0", "VIIRS", a, 1_800_000_000),
            ("v1", "VIIRS", a, 1_800_000_001),
        ]
    )
    result = replay(case).result
    by_viirs = {row["viirs_observation_id"]: row for row in result.candidate_associations}
    assert by_viirs[case[-1]["v0"]]["outcome"] == "ELIGIBLE"
    assert by_viirs[case[-1]["v1"]]["reason_codes"] == ("TIME_GATE_EXCEEDED",)
    case[2].pop(case[-1]["v0"])
    case[2].pop(case[-1]["v1"])
    zero = replay(case).result
    assert not zero.candidate_associations
    assert {d["observation_id"]: d["state"] for d in zero.dispositions} == {
        case[-1]["m0"]: "UNMATCHED",
        case[-1]["v0"]: "NOT_EVALUATED",
        case[-1]["v1"]: "NOT_EVALUATED",
    }


def test_uncertified_support_cannot_get_completed_search_disposition(monkeypatch):
    case = build([("m0", "MODIS", SHAPES["a"], 0)])

    def unresolved_qualification(_geometry, *, meter=None):
        raise IndeterminateGeometry("Fixture cannot prove support topology")

    monkeypatch.setattr(footprint, "qualify", unresolved_qualification)
    result = replay(case).result
    assert not result.candidate_associations
    disposition = result.dispositions[0]
    assert disposition["state"] == "NOT_EVALUATED"
    assert disposition["reason_codes"] == ("NUMERICAL_CLASSIFICATION_INDETERMINATE",)


def test_explicit_source_non_detection_cannot_emit_fire_association():
    case = build([("m0", "MODIS", SHAPES["a"], 0), ("v0", "VIIRS", SHAPES["a"], 0)])
    case[0]["observations"][1]["source_detection"] = False
    result = replay(case).result
    assert not result.candidate_associations
    disposition = next(
        row for row in result.dispositions if row["observation_id"] == case[-1]["v0"]
    )
    assert disposition["state"] == "NOT_EVALUATED"
    assert disposition["reason_codes"] == ("SOURCE_NON_DETECTION",)
