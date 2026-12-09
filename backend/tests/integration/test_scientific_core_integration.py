"""Production checks against separately maintained verification assets."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scientific_core import (
    Record,
    ScientificBundle,
    ScientificError,
    load_synthetic_bundle,
    parse_json,
    validate_structure,
)
from scientific_core.fixtures import DEFAULT_ARTIFACTS, DEFAULT_BUNDLE
from scientific_core.identity import canonical_bytes, observation_id, record_id
from scientific_core.parsing import read_json

ROOT = Path(__file__).resolve().parents[3]
VECTORS = read_json(ROOT / "validation/contracts/identity_vectors.json")
pytestmark = [pytest.mark.integration, pytest.mark.contract]


@pytest.mark.parametrize("case", VECTORS, ids=[case["name"] for case in VECTORS])
def test_independent_canonicalization_vectors(case):
    source = case["input_json"]
    if case.get("expected_failure"):
        with pytest.raises(ScientificError):
            canonical_bytes(parse_json(source))
    else:
        encoded = canonical_bytes(parse_json(source))
        assert encoded == case["canonical"].encode()
        digest = hashlib.sha256(encoded).hexdigest()
        assert digest == case["sha256"]
        assert "test:" + digest == case["identity"]


def test_complete_bundle_and_round_trip():
    bundle = load_synthetic_bundle()
    expected = read_json(DEFAULT_BUNDLE)
    assert bundle.to_dict() == expected
    artifacts = {k: v.encode() for k, v in read_json(DEFAULT_ARTIFACTS)["artifacts"].items()}
    restored = ScientificBundle(parse_json(canonical_bytes(bundle.to_dict())), artifacts)
    assert restored.to_dict() == expected
    assert dict(restored.artifacts) == artifacts
    first_locator = expected["raw_assets"][0]["locator"]
    artifacts[first_locator] = b"changed caller copy"
    assert restored.artifacts[first_locator] == bundle.artifacts[first_locator]
    with pytest.raises(TypeError):
        restored.artifacts[first_locator] = b"mutation"
    for indexed in restored.records.values():
        assert Record(indexed.record_type, indexed.to_dict()) == indexed
    first = expected["observations"][0]
    provenance = read_json(DEFAULT_ARTIFACTS)["repeated_ingestion"]
    assert (
        record_id(provenance["asset_id"], provenance["locator"], provenance["member_key"])
        == first["source_record_id"]
    )
    assert (
        observation_id(expected["products"][0]["product_version_id"], first["source_record_id"])
        == first["observation_id"]
    )


def test_bundle_rejects_artifact_locator_without_bytes():
    with pytest.raises(ScientificError) as caught:
        ScientificBundle(read_json(DEFAULT_BUNDLE), {"fixture:modis.csv": "local file path"})
    assert caught.value.diagnostic.code == "INVALID_ARTIFACT_MAPPING"


def test_schema_resolution_uses_checked_in_contract_without_http(monkeypatch):
    def deny_connection(*args, **kwargs):
        pytest.fail("Scientific validation attempted a network connection")

    monkeypatch.setattr("socket.create_connection", deny_connection)
    monkeypatch.setattr("urllib.request.urlopen", deny_connection)
    import scientific_core.schema as schema

    schema._validator.cache_clear()
    validate_structure("ObservationBundle", read_json(DEFAULT_BUNDLE))
    registry = schema._validator()._registry
    from referencing.exceptions import Unresolvable

    with pytest.raises(Unresolvable):
        registry.resolver().lookup("https://invalid.example/foreign-schema")


def _cli(cwd, *args):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    return subprocess.run(
        [sys.executable, "-B", "-I", "-m", "scientific_core", *map(str, args)],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_cli_from_outside_checkout(tmp_path):
    source = tmp_path / "observation.json"
    source.write_bytes(canonical_bytes(read_json(DEFAULT_BUNDLE)["observations"][0]))
    config = tmp_path / "config.json"
    config.write_bytes(canonical_bytes(read_json(DEFAULT_BUNDLE)["configs"][0]))
    cases = [
        (("schema-version",), "schema_version", "0.1.0"),
        (("validate-observation", source), "observation_id", read_json(source)["observation_id"]),
        (("validate-config", config), "config_id", read_json(config)["config_id"]),
        (("validate-synthetic",), "data_origin", "SYNTHETIC"),
        (("sha256", source), "sha256", hashlib.sha256(source.read_bytes()).hexdigest()),
    ]
    for args, key, expected in cases:
        proc = _cli(tmp_path, *args)
        assert proc.returncode == 0 and not proc.stderr, proc.stderr
        assert parse_json(proc.stdout)[key] == expected


@pytest.mark.parametrize(
    ("command", "status", "code"),
    [
        ("invalid-command", 2, "INVALID_COMMAND"),
        ("sha256", 3, "LOCAL_FILE_IO"),
        ("validate-observation", 1, "MALFORMED_JSON"),
    ],
)
def test_cli_safe_failure_codes(tmp_path, command, status, code):
    path = tmp_path / "private-filename.json"
    if command == "validate-observation":
        path.write_text('{"private-token"', encoding="utf-8")
    proc = _cli(tmp_path, command, path)
    assert proc.returncode == status and not proc.stdout, proc.stderr
    assert parse_json(proc.stderr)["error"]["code"] == code
    assert "private-" not in proc.stderr


def test_synthetic_sidecar_detects_corrupted_bytes(tmp_path):
    sidecar = read_json(DEFAULT_ARTIFACTS)
    sidecar["artifacts"]["fixture:modis.csv"] = sidecar["artifacts"]["fixture:modis.csv"].replace(
        "25", "24"
    )
    path = tmp_path / "sidecar.json"
    path.write_bytes(canonical_bytes(sidecar))
    with pytest.raises(ScientificError, match="SHA-256"):
        load_synthetic_bundle(DEFAULT_BUNDLE, path)


def test_cli_rejects_synthetic_output_inconsistent_with_graph(tmp_path, capsys):
    from scientific_core.__main__ import main

    bundle = read_json(DEFAULT_BUNDLE)
    bundle["observations"][0]["source_detection"] = False
    path = tmp_path / "inconsistent-graph.json"
    path.write_bytes(canonical_bytes(bundle))
    assert (
        main(["validate-synthetic", "--bundle", str(path), "--artifacts", str(DEFAULT_ARTIFACTS)])
        == 1
    )
    output = capsys.readouterr()
    assert not output.out
    assert parse_json(output.err)["error"]["code"] == "FIXTURE_OUTPUT_MISMATCH"
