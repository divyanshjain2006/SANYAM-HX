"""Analytical, exhaustive and contract-level verification of ALG-01."""

from collections import Counter
from copy import deepcopy
from hashlib import sha256
from math import degrees, inf, nan, nextafter, pi, radians
from random import Random
from typing import Any

import pytest
from alg01_fixtures import (
    RADIUS_M,
    SyntheticPoint,
    artifact,
    benchmark_points,
    run_id,
    sensitivity_points,
    synthetic_bundle,
    synthetic_payload,
)
from alg01_reference import exhaustive, vector_distance
from scientific_core import (
    Record,
    ScientificBundle,
    ScientificError,
    haversine_configuration,
    identity,
    load_synthetic_bundle,
    validate_configuration,
)
from scientific_core.matching.baseline import ALGORITHM_VERSION, run_baseline, sensitivity_grid
from scientific_core.matching.baseline.distance import haversine_distance_m

pytestmark = pytest.mark.scientific

# At terrestrial scale, several binary64/libm ulps are well below this
# absolute oracle tolerance. The separate tiny-arc case uses a relative bound.
GEOMETRY_ATOL_M = 2e-8


def config(distance: float = 2000, time: float = 1800, **options: Any) -> Record:
    draft = haversine_configuration(
        earth_radius_m=RADIUS_M,
        algorithm_version=ALGORITHM_VERSION,
        max_centroid_distance_m=distance,
        max_acquisition_delta_s=time,
    ).to_dict()
    del draft["config_id"]
    return validate_configuration({**draft, **options})


def pair_metrics(result):
    return {
        (edge["modis_observation_id"], edge["viirs_observation_id"]): (
            edge["centroid_distance_m"],
            edge["acquisition_delta_s"],
        )
        for edge in result.candidate_associations
    }


@pytest.mark.parametrize(
    ("left", "right", "angle"),
    [
        ((12, 34), (12, 34), 0),
        ((0, 0), (90, 0), pi / 2),
        ((32, -20), (32, 30), radians(50)),
        ((179.75, 0), (-179.75, 0), radians(0.5)),
        ((180, 35), (-180, 35), 0),
        ((155, 90), (-22, 90), 0),
        ((155, -90), (-22, 90), pi),
        ((10, 89.999), (-170, 89.999), radians(2 * (90 - 89.999))),
        ((0, 0), (180 - 1e-8, 0), radians(180 - 1e-8)),
        ((0, 0), (180, 0), pi),
    ],
)
def test_distance_analytical(left, right, angle):
    actual = haversine_distance_m(left, right, earth_radius_m=RADIUS_M)
    assert actual == pytest.approx(RADIUS_M * angle, abs=GEOMETRY_ATOL_M, rel=0)
    assert actual == pytest.approx(
        vector_distance(left, right, RADIUS_M), abs=GEOMETRY_ATOL_M, rel=0
    )
    assert actual == haversine_distance_m(right, left, earth_radius_m=RADIUS_M)
    if right == (180 - 1e-8, 0):
        assert RADIUS_M * pi - actual > 0.001


def test_small_angles_and_date_line_precision():
    left, right = (135, 30), (135, 30 + 1e-11)
    actual = haversine_distance_m(left, right, earth_radius_m=RADIUS_M)
    assert actual == pytest.approx(RADIUS_M * radians(right[1] - left[1]), rel=3e-15, abs=0)
    left, right = (nextafter(180.0, 0), 0), (-180, 0)
    assert haversine_distance_m(left, right, earth_radius_m=RADIUS_M) == pytest.approx(
        RADIUS_M * radians(180 - left[0]), rel=3e-15, abs=0
    )


@pytest.mark.parametrize("bad", [(181, 0), (0, -91), (nan, 0), (0, inf), None, (True, 0), (0,)])
def test_invalid_point(bad):
    with pytest.raises(ScientificError) as failure:
        haversine_distance_m(bad, (0, 0), earth_radius_m=RADIUS_M)
    assert failure.value.diagnostic.code == "INVALID_CRS84_POSITION"


@pytest.mark.parametrize("bad", [0, -1, nan, inf, True, 1e308])
def test_invalid_radius(bad):
    with pytest.raises(ScientificError) as failure:
        haversine_distance_m((0, 0), (0, 0), earth_radius_m=bad)
    assert failure.value.diagnostic.code == "INVALID_SPHERICAL_RADIUS"


@pytest.mark.parametrize(
    "day", ["2001-02-29T00:00:00Z", "2000-01-01T00:00:00+00:00", "2000-01-01T00:00:60Z"]
)
def test_bad_timestamps_are_rejected_at_admission(day):
    payload, artifacts = synthetic_payload([SyntheticPoint("MODIS", (0, 0), 0)])
    payload["observations"][0]["acquisition"]["utc"] = day
    with pytest.raises(ScientificError):
        ScientificBundle(payload, artifacts)


@pytest.mark.parametrize("position", [[180, 0], [0, 91], [inf, 0], [0, nan]])
def test_bad_positions_are_rejected_at_admission(position):
    payload, artifacts = synthetic_payload([SyntheticPoint("MODIS", (0, 0), 0)])
    payload["observations"][0]["position"] = position
    with pytest.raises(ScientificError):
        ScientificBundle(payload, artifacts)


@pytest.mark.parametrize("conflict", [False, True])
def test_duplicate_identity_is_rejected_at_admission(conflict):
    payload, artifacts = synthetic_payload([SyntheticPoint("VIIRS", (0, 0), 0)])
    replay = deepcopy(payload["observations"][0])
    if conflict:
        replay["position"] = [1, 0]
    payload["observations"].append(replay)
    with pytest.raises(ScientificError) as failure:
        ScientificBundle(payload, artifacts)
    assert failure.value.diagnostic.code == (
        "IMMUTABLE_OBSERVATION_CONFLICT" if conflict else "DUPLICATE_ID"
    )


def test_thresholds_are_inclusive_without_fuzzy_expansion():
    longitude = degrees(2000 / RADIUS_M)
    bundle = synthetic_bundle(
        [SyntheticPoint("MODIS", (0, 0), 0), SyntheticPoint("VIIRS", (longitude, 0), 1800)]
    )
    observed = haversine_distance_m((0, 0), (longitude, 0), earth_radius_m=RADIUS_M)
    assert observed == pytest.approx(2000, rel=2e-15, abs=0)
    assert len(pair_metrics(run_baseline(bundle, config(observed), run_id=run_id(20)))) == 1
    assert not pair_metrics(run_baseline(bundle, config(nextafter(observed, 0)), run_id=run_id(20)))
    assert not pair_metrics(
        run_baseline(bundle, config(observed, nextafter(1800.0, 0)), run_id=run_id(20))
    )


def test_utc_index_preserves_fractional_boundaries_and_zero():
    bundle = synthetic_bundle(
        [
            SyntheticPoint("MODIS", (0, 0), 0),
            SyntheticPoint("VIIRS", (0, 0), -0.000001),
            SyntheticPoint("VIIRS", (0, 0), 0),
            SyntheticPoint("VIIRS", (0, 0), 0.000001),
            SyntheticPoint("VIIRS", (0, 0), 0.000002),
        ]
    )
    for time, count in ((0, 1), (nextafter(0.000001, 0), 1), (0.000001, 3), (1e20, 4)):
        result = run_baseline(bundle, config(0, time), run_id=run_id(20))
        assert len(pair_metrics(result)) == count


def test_empty_and_one_sided_search():
    for points, states in (([], []), ([SyntheticPoint("VIIRS", (0, 0), 0)], ["UNMATCHED"])):
        result = run_baseline(synthetic_bundle(points), config(), run_id=run_id(20))
        assert not result.candidate_associations
        assert [row["state"] for row in result.dispositions] == states


def test_eligibility_many_to_many_and_input_order_invariance():
    payload, artifacts = synthetic_payload(
        [
            SyntheticPoint("MODIS", (0, 0), 0, "MINUTE"),
            SyntheticPoint("MODIS", (0, 0), 0, "MINUTE"),
            SyntheticPoint("VIIRS", (0, 0), 30),
            SyntheticPoint("VIIRS", (0, 0), 30),
            SyntheticPoint("VIIRS", (12, 1), 30),
            SyntheticPoint("VIIRS", None, 0),
            SyntheticPoint("VIIRS", (0, 0), None, "UNKNOWN"),
            SyntheticPoint("VIIRS", (0, 0), 0, "DAY"),
            SyntheticPoint("VIIRS", (0, 0), 0, detection=False),
            SyntheticPoint("VIIRS", (0, 0), 0, "MINUTE"),
        ]
    )
    payload["observations"][-1]["acquisition"]["interval"] = {
        "start_utc": "2000-01-01T00:00:00Z",
        "end_utc": "2000-01-01T00:01:00Z",
        "basis": "GRANULE_SUPPORT",
    }
    original = ScientificBundle(payload, artifacts)
    first = run_baseline(original, config(), run_id=run_id(20))
    assert len(pair_metrics(first)) == 4
    states = Counter(row["state"] for row in first.dispositions)
    assert states == {"AMBIGUOUS": 4, "UNMATCHED": 1, "NOT_EVALUATED": 5}
    assert Counter(
        row["reason_codes"][0] for row in first.dispositions if row["state"] == "NOT_EVALUATED"
    ) == {"MISSING_STANDARD_POSITION": 1, "UNUSABLE_ACQUISITION_TIME": 3, "SOURCE_NON_DETECTION": 1}
    assert first == run_baseline(original, config(), run_id=run_id(20))
    permutation = deepcopy(payload)
    for rows in permutation.values():
        if isinstance(rows, list):
            rows.reverse()
    assert first == run_baseline(
        ScientificBundle(permutation, artifacts), config(), run_id=run_id(20)
    )
    assert original.to_dict() == payload
    detached = first.to_dict()
    detached["candidate_associations"][0]["centroid_distance_m"] = 6000
    assert first.candidate_associations[0]["centroid_distance_m"] == 0
    with pytest.raises(TypeError):
        first.candidate_associations[0]["centroid_distance_m"] = 6000


def test_declared_descriptor_and_native_confidence_scope():
    bundle = load_synthetic_bundle()
    modis, viirs = bundle.data["products"]
    filter_ = {
        "descriptor_id": modis["descriptor_id"],
        "scheme": bundle.data["observations"][0]["native_confidence"]["scheme"],
        "operator": "AT_LEAST",
        "value": 30,
    }
    gated = config(
        product_descriptor_ids=[modis["descriptor_id"], viirs["descriptor_id"]],
        native_confidence_filters=[filter_],
    )
    result = run_baseline(bundle, gated, run_id=run_id(20))
    assert len(pair_metrics(result)) < len(
        pair_metrics(run_baseline(bundle, config(), run_id=run_id(20)))
    )
    assert any("NATIVE_CONFIDENCE_GATE" in row["reason_codes"] for row in result.dispositions)
    with pytest.raises(ScientificError, match="both instruments"):
        run_baseline(
            bundle, config(product_descriptor_ids=[modis["descriptor_id"]]), run_id=run_id(20)
        )
    with pytest.raises(ScientificError, match="encoding"):
        filter_["operator"], filter_["value"] = "IN_SET", ["25"]
        run_baseline(bundle, config(native_confidence_filters=[filter_]), run_id=run_id(20))


def test_selected_qc_and_source_checksums():
    original = load_synthetic_bundle()
    payload, artifacts = original.to_dict(), dict(original.artifacts)
    qc = payload["qc_results"][0]
    with pytest.raises(ScientificError, match="selected FAIL"):
        run_baseline(original, config(), run_id=run_id(20), qc_exclusion_ids=[qc["qc_id"]])
    qc["outcome"] = "FAIL"
    bundle = ScientificBundle(payload, artifacts)
    result = run_baseline(bundle, config(), run_id=run_id(20), qc_exclusion_ids=[qc["qc_id"]])
    baseline = run_baseline(original, config(), run_id=run_id(20))
    assert baseline.provenance["input_records_sha256"] != result.provenance["input_records_sha256"]
    assert result.provenance["selected_qc_exclusion_ids"] == (qc["qc_id"],)
    assert any(
        "SELECTED_QC_FAILURE" in row["reason_codes"]
        and row["observation_id"] == qc["observation_id"]
        for row in result.dispositions
    )
    raw_assets = {row["asset_id"]: row for row in bundle.data["raw_assets"]}
    for record in result.provenance["source_assets"]:
        assert (
            record["sha256"]
            == sha256(artifacts[raw_assets[record["asset_id"]]["locator"]]).hexdigest()
        )


def test_result_reassembles_under_approved_schema_and_identities():
    bundle = load_synthetic_bundle()
    effective = config()
    result = run_baseline(bundle, effective, run_id=run_id(20)).to_dict()
    data, artifacts = bundle.to_dict(), dict(bundle.artifacts)
    run = deepcopy(data["runs"][-1])
    run.update(
        run_id=run_id(20),
        config_id=effective.identifier,
        algorithm_versions={"HAVERSINE_BASELINE": ALGORITHM_VERSION},
        outputs=[
            artifact(artifacts, f"alg01:test-{key}", result[key])
            for key in ("candidate_associations", "dispositions")
        ],
    )
    run["recipe_id"] = identity.recipe_id(run)
    data["configs"].append(effective.to_dict())
    data["runs"].append(run)
    data["candidate_associations"].extend(result["candidate_associations"])
    data["dispositions"].extend(result["dispositions"])
    assert ScientificBundle(data, artifacts).data["runs"][-1]["run_id"] == run_id(20)
    second = run_baseline(bundle, effective, run_id=run_id(21))
    assert {edge["edge_id"] for edge in second.candidate_associations}.isdisjoint(
        {edge["edge_id"] for edge in result["candidate_associations"]}
    )


def test_method_and_run_validation():
    bundle = load_synthetic_bundle()
    for index in (0, 1):
        with pytest.raises(ScientificError, match="implemented method version"):
            run_baseline(
                bundle,
                Record("AssociationConfig", bundle.to_dict()["configs"][index]),
                run_id=run_id(20),
            )
    with pytest.raises(ScientificError, match="UUIDv4"):
        run_baseline(bundle, config(), run_id="run:unusable")
    with pytest.raises(ScientificError, match="unused attempt"):
        run_baseline(bundle, config(), run_id=bundle.data["runs"][-1]["run_id"])
    with pytest.raises(ScientificError, match="positive"):
        run_baseline(
            bundle,
            haversine_configuration(earth_radius_m=1e308, algorithm_version=ALGORITHM_VERSION),
            run_id=run_id(20),
        )
    with pytest.raises(ScientificError, match="16 attempt"):
        list(sensitivity_grid(bundle, config(), run_ids=[]))
    with pytest.raises(ScientificError, match="unused attempt"):
        list(sensitivity_grid(bundle, config(), run_ids=[run_id(20)] * 16))


@pytest.mark.property
def test_index_and_trigonometry_against_exhaustive_oracle():
    rng = Random(9694)
    points = benchmark_points(22, 3, dense_time=False)
    points += [
        SyntheticPoint(
            sensor,
            position,
            rng.randrange(-1800, 1801) + 0.000001 * rng.randrange(0, 3),
        )
        for sensor in ("MODIS", "VIIRS")
        for position in [(179.999, 51), (-179.999, 51), (71, 89.999), (-95, 89.999)] * 3
    ]
    bundle = synthetic_bundle(points)
    for distance, limit in ((500, 300.000001), (2000, 1800), (5000, 3600), (21e6, 1e12)):
        expected = exhaustive(bundle.data, RADIUS_M, distance, limit)
        actual = pair_metrics(run_baseline(bundle, config(distance, limit), run_id=run_id(20)))
        assert actual.keys() == expected.keys()
        for key, (metres, seconds) in expected.items():
            assert actual[key][0] == pytest.approx(metres, abs=GEOMETRY_ATOL_M, rel=0)
            assert actual[key][1] == seconds


def test_full_sensitivity_grid_matches_oracle_and_standalone_runs():
    bundle = synthetic_bundle(sensitivity_points())
    run_ids = [run_id(100 + index) for index in range(16)]
    results = {}
    for index, result in enumerate(sensitivity_grid(bundle, config(), run_ids=run_ids)):
        effective = validate_configuration(result.to_dict()["provenance"]["configuration"])
        distance = effective.data["parameters"]["max_centroid_distance_m"]
        time = effective.data["max_acquisition_delta_s"]
        pairs = pair_metrics(result)
        assert pairs.keys() == exhaustive(bundle.data, RADIUS_M, distance, time).keys()
        assert result == run_baseline(bundle, effective, run_id=run_ids[index])
        results[distance, time] = set(pairs)
    assert len(results) == 16
    assert [len(pairs) for pairs in results.values()] == [
        row * col for row in range(1, 5) for col in range(1, 5)
    ]
    for (distance, time), included in results.items():
        for (larger_distance, larger_time), larger in results.items():
            if distance <= larger_distance and time <= larger_time:
                assert included <= larger
