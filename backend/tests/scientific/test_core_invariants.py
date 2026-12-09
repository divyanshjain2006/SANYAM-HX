"""Scientific record invariants exercised through production bundle admission."""

from collections import Counter

import pytest

from scientific_core import Record, ScientificBundle, ScientificError, load_synthetic_bundle
from scientific_core.fixtures import DEFAULT_ARTIFACTS, DEFAULT_BUNDLE
from scientific_core.identity import config_id, edge_id, geometry_id, recipe_id
from scientific_core.parsing import read_json

pytestmark = pytest.mark.scientific


@pytest.fixture
def graph():
    return read_json(DEFAULT_BUNDLE)


@pytest.fixture
def artifacts():
    return {name: text.encode() for name, text in read_json(DEFAULT_ARTIFACTS)["artifacts"].items()}


def test_polarized_many_to_many_and_unmatched_states():
    bundle = load_synthetic_bundle()
    first, second = bundle.data["observations"][:2]
    assert first["observation_id"] != second["observation_id"]
    assert first["acquisition"] == second["acquisition"] and first["position"] == second["position"]
    assert bundle.data["identity_assessments"][0]["status"] == "UNCERTAIN"
    eligible = [e for e in bundle.data["candidate_associations"] if e["outcome"] == "ELIGIBLE"]
    degree = Counter(
        e[key] for e in eligible for key in ("modis_observation_id", "viirs_observation_id")
    )
    assert sorted(degree.values()) == [2, 2, 2, 2]
    assert all(
        edge["association_probability"] is None for edge in bundle.data["candidate_associations"]
    )
    rejected = next(e for e in bundle.data["candidate_associations"] if e["outcome"] == "REJECTED")
    dispositions = {row["observation_id"]: row["state"] for row in bundle.data["dispositions"]}
    assert dispositions[rejected["modis_observation_id"]] == "UNMATCHED"
    insufficient = next(
        e for e in bundle.data["candidate_associations"] if e["outcome"] == "INSUFFICIENT_EVIDENCE"
    )
    assert dispositions[insufficient["viirs_observation_id"]] == "NOT_EVALUATED"


@pytest.mark.parametrize(
    ("group", "index", "patch", "code"),
    [
        ("products", 0, {"platform": "NOAA_20"}, "INSTRUMENT_PLATFORM_MISMATCH"),
        ("observations", 0, {"descriptor_id": "descriptor:" + "0" * 64}, "MISSING_REFERENCE"),
        ("observations", 0, {"position": [180, 0]}, "POINT_LONGITUDE"),
        ("observations", 0, {"missing_reasons": {}}, "MISSING_REASON_REQUIRED"),
        (
            "observations",
            0,
            {"missing_reasons": {"/position": "UNKNOWN"}},
            "CONFLICTING_MISSING_REASON",
        ),
        ("candidate_associations", 0, {"acquisition_delta_s": 1800}, "TIME_DELTA_MISMATCH"),
        ("candidate_associations", 0, {"evidence_refs": ["fixture:missing"]}, "MISSING_EVIDENCE"),
        (
            "candidate_associations",
            0,
            {"centroid_distance_m": 2000.01},
            "ASSOCIATION_DISTANCE_GATE",
        ),
        ("candidate_associations", 0, {"algorithm_version": "different"}, "EDGE_CONFIG_MISMATCH"),
        ("dispositions", -1, {"state": "UNMATCHED"}, "UNEVALUABLE_UNMATCHED"),
        ("dispositions", 0, {"state": "NOT_EVALUATED"}, "DISPOSITION_EDGE_MISMATCH"),
    ],
)
def test_graph_rejects_corruption(graph, artifacts, group, index, patch, code):
    graph[group][index].update(patch)
    with pytest.raises(ScientificError) as error:
        ScientificBundle(graph, artifacts)
    assert error.value.diagnostic.code == code


def test_conflicting_projection_and_exact_duplicate(graph, artifacts):
    published = graph["observations"][0]
    graph["observations"].append(dict(published, source_detection=False))
    with pytest.raises(ScientificError, match="conflicting projections"):
        ScientificBundle(graph, artifacts)
    graph["observations"][-1] = dict(published)
    with pytest.raises(ScientificError, match="only once"):
        ScientificBundle(graph, artifacts)


def test_invalid_native_retrieval_lineage(graph, artifacts):
    value = graph["observations"][0]["native_measurements"][0]
    value["retrieval_support_key"] = "fixture:group-1"
    value["retrieval_lineage"] = ["fixture:unavailable-token"]
    with pytest.raises(ScientificError) as error:
        ScientificBundle(graph, artifacts)
    assert error.value.diagnostic.code == "MISSING_EVIDENCE"


def test_edge_with_swapped_endpoints_and_recomputed_identity(graph, artifacts):
    edge = graph["candidate_associations"][0]
    edge["modis_observation_id"], edge["viirs_observation_id"] = (
        edge["viirs_observation_id"],
        edge["modis_observation_id"],
    )
    edge["edge_id"] = edge_id(edge)
    with pytest.raises(ScientificError) as error:
        ScientificBundle(graph, artifacts)
    assert error.value.diagnostic.code == "ENDPOINT_POLARITY"


def test_uncalibrated_probability_is_rejected_structurally(graph):
    edge = graph["candidate_associations"][0]
    with pytest.raises(ScientificError) as error:
        Record("CandidateAssociation", dict(edge, association_probability=0.95))
    assert error.value.diagnostic.category == "structural"


def test_run_association_version_conflict_after_recipe_rehash(graph, artifacts):
    run = graph["runs"][-1]
    run["algorithm_versions"]["HAVERSINE_BASELINE"] = "unapproved"
    run["recipe_id"] = recipe_id(run)
    with pytest.raises(ScientificError) as error:
        ScientificBundle(graph, artifacts)
    assert error.value.diagnostic.code == "RUN_ALGORITHM_MISMATCH"


def test_inclusive_centroid_and_time_threshold_at_midnight(graph, artifacts):
    modis = graph["observations"][0]
    modis["acquisition"] = dict(
        modis["acquisition"],
        utc="1999-12-31T23:30:00Z",
        interval={
            "basis": "TIMESTAMP_PRECISION",
            "start_utc": "1999-12-31T23:30:00Z",
            "end_utc": "1999-12-31T23:31:00Z",
        },
    )
    for edge in graph["candidate_associations"]:
        if edge["modis_observation_id"] == modis["observation_id"]:
            edge["acquisition_delta_s"] = 1800
        if (
            edge["modis_observation_id"] == modis["observation_id"]
            and edge["outcome"] == "ELIGIBLE"
        ):
            edge.update(acquisition_delta_s=1800, centroid_distance_m=2000)
    ScientificBundle(graph, artifacts)


@pytest.fixture
def footprint_graph(graph):
    config = graph["configs"][1]
    config["config_id"] = config_id(config)
    run = graph["runs"][-1]
    run.update(
        config_id=config["config_id"], algorithm_versions={"DETERMINISTIC_FOOTPRINT": "draft-1"}
    )
    run["recipe_id"] = recipe_id(run)
    graph["candidate_associations"] = [graph["candidate_associations"][0]]
    edge = graph["candidate_associations"][0]
    edge.update(
        config_id=config["config_id"],
        algorithm="DETERMINISTIC_FOOTPRINT",
        centroid_distance_m=3000,
        intersection_area_m2=10,
        smaller_footprint_overlap=0.1,
        area_distance_basis="fixture illustration",
    )
    graph["dispositions"] = [
        d
        for d in graph["dispositions"]
        if d["observation_id"] in (edge["modis_observation_id"], edge["viirs_observation_id"])
    ]
    for sensor in ("modis", "viirs"):
        geometry = dict(
            graph["geometries"][1],
            observation_id=edge[sensor + "_observation_id"],
            method="synthetic footprint threshold test",
        )
        geometry["geometry_id"] = geometry_id(geometry)
        graph["geometries"].append(geometry)
        edge[sensor + "_geometry_id"] = geometry["geometry_id"]
    edge["edge_id"] = edge_id(edge)
    return graph, edge


def test_footprint_gate_is_independent_of_centroid_cutoff(footprint_graph, artifacts):
    graph, edge = footprint_graph
    ScientificBundle(graph, artifacts)
    edge["smaller_footprint_overlap"] = 0.099
    with pytest.raises(ScientificError) as error:
        ScientificBundle(graph, artifacts)
    assert error.value.diagnostic.code == "FOOTPRINT_GATE"


def test_positive_footprint_area_requires_zero_recorded_separation(footprint_graph, artifacts):
    graph, edge = footprint_graph
    edge["polygon_separation_m"] = 500
    with pytest.raises(ScientificError) as error:
        ScientificBundle(graph, artifacts)
    assert error.value.diagnostic.code == "CONTRADICTORY_FOOTPRINT_METRICS"
    assert error.value.diagnostic.pointer.endswith("/polygon_separation_m")
    edge["polygon_separation_m"] = 0
    assert ScientificBundle(graph, artifacts).records[edge["edge_id"]].data["outcome"] == "ELIGIBLE"
