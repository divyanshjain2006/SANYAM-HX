"""Regressions for the Task 009R integrity findings using approved synthetic inputs."""

import json
import subprocess
import sys
from collections.abc import Iterator, Mapping
from importlib.machinery import ModuleSpec
from pathlib import Path

import pytest

import install_scientific_core as installer
from scientific_core import (
    Record,
    ScientificBundle,
    ScientificError,
    parse_json,
    validate_structure,
)
from scientific_core.fixtures import DEFAULT_ARTIFACTS, DEFAULT_BUNDLE, load_synthetic_bundle
from scientific_core.identity import measurement_id, observation_id, recipe_id, record_id
from scientific_core.parsing import read_json

pytestmark = pytest.mark.regression
ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def bundle_data():
    return read_json(DEFAULT_BUNDLE)


@pytest.fixture
def artifact_bytes():
    return {k: v.encode() for k, v in read_json(DEFAULT_ARTIFACTS)["artifacts"].items()}


def test_cli_accepts_integral_ordinal_spelled_as_decimal_from_outside_checkout(tmp_path):
    bundle = tmp_path / "integral-ordinal.json"
    original = DEFAULT_BUNDLE.read_text()
    changed = original.replace('"ordinal": 1,', '"ordinal": 1.0,', 1)
    assert changed != original
    bundle.write_text(changed, encoding="utf-8")
    cli = [
        sys.executable,
        "-I",
        "-B",
        "-m",
        "scientific_core",
        "validate-synthetic",
        "--bundle",
        str(bundle),
    ]
    result = subprocess.run(cli, cwd=tmp_path, capture_output=True, text=True, check=True)
    assert parse_json(result.stdout)["observations"] == 6
    assert not result.stderr
    bundle.write_text(
        changed.replace('"ordinal": 1.0,', '"ordinal": 1.00000000000000001,', 1), encoding="utf-8"
    )
    result = subprocess.run(cli, cwd=tmp_path, capture_output=True, text=True, check=False)
    assert result.returncode == 1
    assert not result.stdout
    assert parse_json(result.stderr)["error"]["category"] == "structural"


@pytest.mark.parametrize("token", ["1", "1.0", "1e0", "100e-2"])
def test_valid_ordinal_preserves_the_approved_source_id(bundle_data, token):
    original = bundle_data["source_records"][0]
    source = json.dumps(original).replace('"ordinal": 1', f'"ordinal": {token}', 1)
    assert Record("SourceRecordReference", parse_json(source)).identifier == original["record_id"]


@pytest.mark.parametrize(
    "token",
    [
        "null",
        "0",
        "-1",
        "1.5",
        "0.99999999999999999",
        "1.00000000000000001",
        "true",
        "9007199254740992.0",
        "9007199254740992",
        "1e999",
        "NaN",
    ],
)
def test_invalid_locator_ordinals_fail_before_record_identity_generation(bundle_data, token):
    original = bundle_data["source_records"][0]
    source = json.dumps(original).replace('"ordinal": 1', f'"ordinal": {token}', 1)
    with pytest.raises(ScientificError) as caught:
        record = parse_json(source)
        record_id(record["asset_id"], record["locator"], record["member_key"])
    assert caught.value.diagnostic.category in {"input", "structural"}


@pytest.mark.parametrize(
    "locator",
    [
        {"kind": "CSV", "dialect_id": "test"},
        {"kind": "CSV", "ordinal": 1, "dialect_id": ""},
        {"kind": "UNKNOWN", "ordinal": 1, "dialect_id": "test"},
    ],
)
def test_invalid_locator_structure_rejected(bundle_data, locator):
    source = bundle_data["source_records"][0]
    with pytest.raises(ScientificError):
        record_id(source["asset_id"], locator, source["member_key"])


def test_safe_integer_limits_and_underflowing_pixel_index():
    validate_structure(
        "CsvLocator", parse_json('{"kind":"CSV","ordinal":9007199254740991.0,"dialect_id":"test"}')
    )
    locator = (
        '{"kind":"PIXEL","row":0.0,"column":0,"granule_id":"test","dataset_path":"/observations"}'
    )
    validate_structure("PixelLocator", parse_json(locator))
    with pytest.raises(ScientificError) as caught:
        validate_structure("PixelLocator", parse_json(locator.replace("0.0", "1e-400", 1)))
    assert caught.value.diagnostic.pointer == "/row"


@pytest.mark.parametrize(
    ("locator_update", "member", "code"),
    [
        ({"ordinal": 4}, "record", "FIXTURE_SOURCE_MISMATCH"),
        ({}, "unsupported-child", "UNSUPPORTED_FIXTURE_MEMBER"),
        ({"dialect_id": "other"}, "record", "UNSUPPORTED_FIXTURE_LOCATOR"),
    ],
)
def test_source_evidence_rejects_unresolvable_csv_reference(
    tmp_path, bundle_data, locator_update, member, code
):
    source = bundle_data["source_records"][0]
    observation = bundle_data["observations"][0]
    source["locator"].update(locator_update)
    source["member_key"] = member
    source["record_id"] = record_id(source["asset_id"], source["locator"], member)
    observation["source_record_id"] = source["record_id"]
    observation["observation_id"] = observation_id(
        bundle_data["products"][0]["product_version_id"], source["record_id"]
    )
    for measurement in observation["native_measurements"]:
        measurement["measurement_id"] = measurement_id(
            observation["observation_id"], measurement["source_key"]
        )
    # Keep the evidence for this ingestion and omit unrelated downstream records.
    bundle_data.update(
        source_records=[source], observations=[observation], runs=bundle_data["runs"][:1]
    )
    for group in (
        "geometries",
        "qc_results",
        "configs",
        "candidate_associations",
        "dispositions",
        "identity_assessments",
    ):
        bundle_data[group] = []
    path = tmp_path / "source-reference.json"
    path.write_text(json.dumps(bundle_data), encoding="utf-8")
    with pytest.raises(ScientificError) as caught:
        load_synthetic_bundle(path)
    assert caught.value.diagnostic.code == code


def test_bundle_publishes_the_validated_snapshot(bundle_data, artifact_bytes):
    approved = read_json(DEFAULT_BUNDLE)

    class MutatingArtifacts(Mapping):
        def __iter__(self) -> Iterator[str]:
            bundle_data["schema_version"] = "unchecked"
            bundle_data["observations"][0]["source_detection"] = False
            return iter(artifact_bytes)

        def __len__(self) -> int:
            return len(artifact_bytes)

        def __getitem__(self, key: str) -> bytes:
            return artifact_bytes[key]

    bundle = ScientificBundle(bundle_data, MutatingArtifacts())
    assert bundle_data["schema_version"] == "unchecked"
    assert bundle.to_dict() == approved
    obs = approved["observations"][0]
    assert bundle.records[obs["observation_id"]].to_dict() == obs
    bundle_data["source_records"][0]["locator"]["ordinal"] = 100
    bundle.to_dict()["observations"][0]["acquisition"]["utc"] = None
    assert bundle.to_dict() == approved
    name = approved["raw_assets"][0]["locator"]
    expected_bytes = artifact_bytes[name]
    artifact_bytes[name] = b"caller mutation"
    assert bundle.artifacts[name] == expected_bytes


def test_record_uses_one_snapshot_across_validation(monkeypatch, bundle_data):
    import scientific_core.models as models

    source = bundle_data["observations"][0]
    approved = read_json(DEFAULT_BUNDLE)["observations"][0]
    original_validator = models.validate_structure

    def mutate_caller_after_validation(kind, snapshot):
        original_validator(kind, snapshot)
        source["position"][0] = 180
        source["acquisition"]["utc"] = "unchecked"

    monkeypatch.setattr(models, "validate_structure", mutate_caller_after_validation)
    assert Record("Observation", source).to_dict() == approved
    assert source["position"][0] == 180


def test_failed_validation_never_partially_publishes_and_records_cannot_be_reinitialized(
    bundle_data, artifact_bytes
):
    pending = object.__new__(ScientificBundle)
    with pytest.raises(ScientificError) as caught:
        pending.__init__(bundle_data, {})
    assert caught.value.diagnostic.code == "MISSING_ARTIFACT"
    for field in ("data", "records", "artifacts"):
        assert not hasattr(pending, field)

    pending.__init__(bundle_data, artifact_bytes)
    approved = bundle_data["observations"][0]
    record = pending.records[approved["observation_id"]]
    for existing, args in (
        (pending, (bundle_data, artifact_bytes)),
        (record, ("Observation", dict(approved, source_detection=False))),
    ):
        with pytest.raises(ScientificError) as caught:
            existing.__init__(*args)
        assert caught.value.diagnostic.code == "ALREADY_PUBLISHED"
    assert pending.to_dict() == bundle_data
    assert record.to_dict() == approved


@pytest.mark.parametrize(
    "pointer",
    [
        "/acquistion",
        "/acquisition/native_tiem",
        "/native_position/longtude_raw",
        "/native_qa/a",
        "/native_measurements/0/value",
    ],
)
def test_missing_reason_must_name_an_available_contract_location(bundle_data, pointer):
    observation = bundle_data["observations"][0]
    observation["missing_reasons"][pointer] = "NOT_PROVIDED"
    with pytest.raises(ScientificError) as caught:
        Record("Observation", observation)
    assert caught.value.diagnostic.code == "CONFLICTING_MISSING_REASON"


def test_omitted_declared_fields_can_have_a_missing_reason(bundle_data):
    observation = bundle_data["observations"][0]
    observation["native_position"].pop("unit")
    observation["missing_reasons"].update(
        {
            "/available_at": "NOT_PROVIDED",
            "/native_position/unit": "UNKNOWN",
        }
    )
    assert Record("Observation", observation).to_dict() == observation


def test_free_form_execution_parameter_is_not_a_missing_reason_map(bundle_data):
    run = bundle_data["runs"][0]
    run["execution_parameters"] = {"missing_reasons": "opaque value"}
    run["recipe_id"] = recipe_id(run)
    assert Record("ProcessingRun", run).to_dict() == run


@pytest.mark.parametrize(
    "origin", [None, "/tmp/other-checkout/backend/scientific_core/__init__.py"]
)
def test_preflight_rejects_missing_or_wrong_checkout_origin(monkeypatch, origin):
    spec = ModuleSpec("scientific_core", None, origin=origin) if origin else None
    monkeypatch.setattr(installer, "find_spec", lambda name: spec)
    with pytest.raises(SystemExit, match="does not resolve to this checkout"):
        installer.check_import_origin(ROOT / "backend")


def test_preflight_rejects_schema_from_another_checkout(monkeypatch, tmp_path):
    import scientific_core.schema as schema

    monkeypatch.setattr(schema, "SCHEMA_PATH", tmp_path / schema.SCHEMA_PATH.name)
    with pytest.raises(SystemExit, match="schema must resolve to this checkout"):
        installer.check_import_origin(ROOT / "backend")


def test_preflight_checks_local_package_and_schema_in_isolated_process(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(ROOT / "backend/scripts/install_scientific_core.py"),
            "--check",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "resolve to this checkout" in result.stdout
    assert not result.stderr
