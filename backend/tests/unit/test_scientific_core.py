"""Tests for the production parsing, record and identity foundation."""

import hashlib
from dataclasses import FrozenInstanceError
from datetime import UTC
from uuid import UUID

import pytest
from hypothesis import given
from hypothesis import strategies as st

from scientific_core import (
    Record,
    ScientificError,
    haversine_configuration,
    parse_json,
    reconcile_observation,
    sha256_file,
    validate_configuration,
    validate_structure,
)
from scientific_core import identity
from scientific_core.fixtures import DEFAULT_BUNDLE, DEFAULT_ARTIFACTS
from scientific_core.parsing import read_json
from scientific_core.provenance import verify_bytes
from scientific_core.timestamps import has_reported_time, parse_utc

pytestmark = pytest.mark.unit


@pytest.fixture(scope="module")
def fixture_data():
    return read_json(DEFAULT_BUNDLE)


@pytest.mark.parametrize(
    ("source", "code"),
    [
        ('{"bad"', "MALFORMED_JSON"),
        (b'"\xff"', "INVALID_UNICODE"),
        (None, "INVALID_JSON_TYPE"),
        (r'"\ud800"', "INVALID_UNICODE"),
        ('{"literal": 0, "litera\\u006c": 1}', "DUPLICATE_KEY"),
        ("NaN", "NONFINITE_NUMBER"),
        ("1e400", "NONFINITE_NUMBER"),
        ("-9007199254740992", "UNSAFE_INTEGER"),
        ("9" * 4500, "UNSAFE_INTEGER"),
        pytest.param("[" * 3000 + "0" + "]" * 3000, "INVALID_JSON_DEPTH", id="deep-json"),
    ],
)
def test_strict_json_diagnostics(source, code):
    with pytest.raises(ScientificError) as raised:
        parse_json(source)
    assert raised.value.diagnostic.code == code
    assert raised.value.diagnostic.category == "input"


@pytest.mark.parametrize(
    ("value", "code"),
    [
        ({False: 0}, "INVALID_JSON_TYPE"),
        (float("inf"), "NONFINITE_NUMBER"),
        (2**53, "UNSAFE_INTEGER"),
        (("a",), "INVALID_JSON_TYPE"),
    ],
)
def test_in_memory_input_is_strict(value, code):
    with pytest.raises(ScientificError) as caught:
        identity.canonical_bytes(value)
    assert caught.value.diagnostic.code == code


def test_independent_expected_recipe_ids(fixture_data):
    b = fixture_data
    artifacts = read_json(DEFAULT_ARTIFACTS)["artifacts"]
    for asset in b["raw_assets"]:
        assert identity.asset_id(artifacts[asset["locator"]].encode()) == asset["asset_id"]
    for product in b["products"]:
        assert identity.product_version_id(product) == product["product_version_id"]
        assert identity.descriptor_id(product) == product["descriptor_id"]
    for source in b["source_records"]:
        assert (
            identity.record_id(source["asset_id"], source["locator"], source["member_key"])
            == source["record_id"]
        )
    cases = [
        ("geometries", "geometry_id", identity.geometry_id),
        ("qc_results", "qc_id", identity.qc_id),
        ("configs", "config_id", identity.config_id),
        ("runs", "recipe_id", identity.recipe_id),
        ("candidate_associations", "edge_id", identity.edge_id),
    ]
    for group, field, builder in cases:
        for record in b[group]:
            assert builder(record) == record[field]
    for d in b["dispositions"]:
        assert identity.disposition_id(d["run_id"], d["observation_id"]) == d["disposition_id"]


def test_recipe_preserves_input_order_and_optional_execution_parameters(fixture_data):
    run = fixture_data["runs"][0]
    expected = run["recipe_id"]
    assert identity.recipe_id(dict(run, inputs=list(reversed(run["inputs"])))) != expected
    assert identity.recipe_id(dict(run, execution_parameters={"revision": 1})) != expected
    assert identity.recipe_id(dict(run, random_seeds={"experiment": 9})) != expected
    assert identity.recipe_id(dict(run, run_id=identity.new_run_id())) == expected
    generated = [identity.new_run_id(), identity.new_run_id()]
    assert generated[0] != generated[1]
    assert all(i.startswith("run:") and UUID(i[4:]).version == 4 for i in generated)


def test_checksum_is_over_exact_file_bytes(tmp_path):
    content = b"\x00first\r\nsecond\n"
    path = tmp_path / "source"
    path.write_bytes(content)
    expected = hashlib.sha256(content).hexdigest()
    assert sha256_file(path) == expected
    assert identity.asset_id(content) == "asset:" + expected
    verify_bytes(content, expected, size_bytes=len(content))
    with pytest.raises(ScientificError, match="byte count"):
        verify_bytes(content, expected, size_bytes=len(content) - 1)
    with pytest.raises(ScientificError, match="SHA-256"):
        verify_bytes(content, "0" * 64)


@pytest.mark.parametrize(
    "label",
    [
        "2001-02-29T00:00:00Z",
        "2000-02-30T00:00:00Z",
        "2000-01-01T24:00:00Z",
        "2000-01-01T00:00:60Z",
        "2000-01-01T00:00:00+00:00",
        "2000-01-01T00:00:00.0000001Z",
    ],
)
def test_reject_invalid_utc(label):
    with pytest.raises(ScientificError, match="Gregorian UTC Z"):
        parse_utc(label)


def test_utc_midnight_and_fractional_precision():
    start = parse_utc("2000-02-29T23:59:59.999999Z")
    end = parse_utc("2000-03-01T00:00:00Z")
    assert start.tzinfo is UTC
    assert (end - start).total_seconds() == 0.000001


def test_deeply_immutable_observation_and_conflict(fixture_data):
    source = fixture_data["observations"][0]
    published = Record("Observation", source)
    detached = published.to_dict()
    detached["acquisition"]["native_time"] = "1234"
    assert published.data["acquisition"]["native_time"] == "0000"
    with pytest.raises(TypeError):
        published.data["native_measurements"][0]["value"] = 10
    with pytest.raises(TypeError):
        published.data["position"][0] = 2
    with pytest.raises(FrozenInstanceError):
        published.data = {}
    assert reconcile_observation(published, Record("Observation", source)) is published
    with pytest.raises(ScientificError, match="conflicting projections"):
        reconcile_observation(published, Record("Observation", detached))
    altered = dict(source, position=source["position"].copy())
    independent = Record("Observation", altered)
    altered["position"][0] = 12
    assert independent.data["position"][0] == 0


def test_confidence_and_native_raw_measurements(fixture_data):
    first, second = fixture_data["observations"][:2]
    numeric = Record("NativeConfidence", first["native_confidence"])
    categorical = Record("NativeConfidence", fixture_data["observations"][3]["native_confidence"])
    assert numeric.data["numeric_value"] == 25
    assert categorical.data["raw_value"] == "n" and "numeric_value" not in categorical.data
    zero = Record("NativeMeasurement", first["native_measurements"][0])
    missing = Record("NativeMeasurement", second["native_measurements"][0])
    assert zero.data["value"] == 0 and zero.data["raw_value"] == "0"
    assert missing.data["value"] is None and missing.data["raw_value"] == ""
    assert missing.data["missing_reasons"]["/value"] == "NOT_PROVIDED"
    with pytest.raises(ScientificError, match="lineage"):
        Record("NativeMeasurement", dict(zero.to_dict(), retrieval_support_key="shared"))


def test_missing_and_granule_times_do_not_gain_precision(fixture_data):
    original = fixture_data["observations"][0]
    acquisition = dict(original["acquisition"], utc=None, precision="UNKNOWN")
    acquisition.pop("interval")
    obs = dict(
        original,
        acquisition=acquisition,
        missing_reasons={**original["missing_reasons"], "/acquisition/utc": "NOT_PROVIDED"},
    )
    assert Record("Observation", obs).data["acquisition"]["native_time"] == "0000"
    assert not has_reported_time(acquisition)
    acquisition = dict(original["acquisition"])
    acquisition["interval"] = dict(acquisition["interval"], basis="GRANULE_SUPPORT")
    assert not has_reported_time(acquisition)


@pytest.mark.parametrize(
    ("precision", "label"),
    [
        ("DAY", "2000-01-01T00:01:00Z"),
        ("MINUTE", "2000-01-01T00:00:30Z"),
        ("SECOND", "2000-01-01T00:00:00.000001Z"),
        ("MILLISECOND", "2000-01-01T00:00:00.000001Z"),
    ],
)
def test_precision_mismatch(fixture_data, precision, label):
    row = fixture_data["observations"][0]
    with pytest.raises(ScientificError) as failure:
        Record(
            "Observation",
            dict(row, acquisition=dict(row["acquisition"], precision=precision, utc=label)),
        )
    assert failure.value.diagnostic.code == "TIME_PRECISION_MISMATCH"
    assert failure.value.diagnostic.pointer == "/acquisition/utc"


def test_structure_errors_report_category_without_value(fixture_data):
    row = fixture_data["observations"][0]
    value = "2001-02-29T01:00:00Z"
    with pytest.raises(ScientificError) as caught:
        validate_structure("Observation", dict(row, ingested_at=value))
    diagnostic = caught.value.diagnostic.to_dict()
    assert diagnostic["category"] == "structural"
    assert diagnostic["pointer"] == "/ingested_at"
    assert value not in str(diagnostic)


def test_experimental_configuration_and_irrelevant_parameters(fixture_data):
    preset = haversine_configuration(earth_radius_m=6371000, algorithm_version="draft-1")
    assert preset.to_dict() == fixture_data["configs"][0]
    for patch in (
        {"uncertainty_policy": "REQUIRE_GEOMETRY_UNCERTAINTY"},
        {"parameters": {"earth_radius_m": -1, "max_centroid_distance_m": 2000}},
        {"map_zoom": 4},
    ):
        with pytest.raises(ScientificError) as raised:
            validate_configuration(dict(preset.to_dict(), **patch))
        assert raised.value.diagnostic.category == "structural"
    foot = fixture_data["configs"][1]
    assert validate_configuration(foot).identifier == foot["config_id"]
    with pytest.raises(ScientificError):
        validate_configuration(
            dict(foot, parameters=dict(foot["parameters"], max_centroid_distance_m=2000))
        )


def test_config_set_order_and_duplicate_filters(fixture_data):
    descriptors = [product["descriptor_id"] for product in fixture_data["products"]]
    raw = dict(fixture_data["configs"][1], product_descriptor_ids=descriptors)
    raw.pop("config_id")
    rule = {
        "descriptor_id": descriptors[1],
        "scheme": "fixture-viirs",
        "operator": "IN_SET",
        "value": ["n", "h"],
    }
    numeric = {
        "descriptor_id": descriptors[0],
        "scheme": "fixture-modis",
        "operator": "AT_LEAST",
        "value": 20,
    }
    raw["native_confidence_filters"] = [rule, numeric]
    revised = dict(
        raw,
        product_descriptor_ids=descriptors[::-1],
        native_confidence_filters=[numeric, dict(rule, value=["h", "n"])],
        parameters=dict(
            raw["parameters"],
            allowed_geometry_qualities=raw["parameters"]["allowed_geometry_qualities"][::-1],
        ),
    )
    first = validate_configuration(raw)
    assert first.identifier == validate_configuration(revised).identifier
    assert first.to_dict()["native_confidence_filters"][0]["value"] == ["n", "h"]
    with pytest.raises(ScientificError, match="one confidence filter"):
        validate_configuration(dict(raw, native_confidence_filters=[rule, dict(rule, value=["n"])]))


@pytest.mark.property
@given(
    st.dictionaries(
        st.text(alphabet=st.characters(codec="utf-8"), min_size=1),
        st.integers(min_value=-(2**53 - 1), max_value=2**53 - 1),
    )
)
def test_property_canonical_order_and_round_trip(value):
    expected = identity.canonical_bytes(value)
    assert identity.canonical_bytes(dict(reversed(list(value.items())))) == expected
    assert identity.canonical_bytes(parse_json(expected)) == expected


@pytest.mark.property
@given(st.integers(min_value=0, max_value=100_000), st.integers(min_value=0, max_value=10_000))
def test_property_reproducible_config(distance, seconds):
    config = haversine_configuration(
        earth_radius_m=6371000,
        algorithm_version="draft-1",
        max_centroid_distance_m=distance,
        max_acquisition_delta_s=seconds,
    )
    payload = config.to_dict()
    recovered = validate_configuration(parse_json(identity.canonical_bytes(payload)))
    assert recovered.identifier == config.identifier
    assert recovered.to_dict() == payload
    payload["parameters"]["max_centroid_distance_m"] += 1
    assert recovered.data["parameters"]["max_centroid_distance_m"] == distance
