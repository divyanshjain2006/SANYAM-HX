"""Load and verify the checked-in synthetic fixture and its byte evidence."""

import csv
import io
from pathlib import Path

from .errors import Diagnostic, ScientificError, require
from .graph import ScientificBundle
from .identity import canonical_bytes, observation_id, record_id
from .parsing import parse_json, read_json
from .provenance import artifact_bytes
from .schema import ROOT

EXAMPLES = ROOT / "contracts/examples"
DEFAULT_BUNDLE = EXAMPLES / "synthetic_observation_bundle.json"
DEFAULT_ARTIFACTS = EXAMPLES / "synthetic_observation_artifacts.json"

_OUTPUT_GROUPS = {
    "INGESTION": "observations",
    "GEOMETRY": "geometries",
    "QC": "qc_results",
    "ASSOCIATION": "candidate_associations",
}


def _check_fixture_sources(bundle: ScientificBundle, artifacts: dict[str, bytes]) -> None:
    # This dialect and these columns belong to the approved fixture only.
    try:
        tables = {
            asset["asset_id"]: list(
                csv.DictReader(
                    io.StringIO(artifact_bytes(artifacts, asset["locator"]).decode()),
                    strict=True,
                )
            )
            for asset in bundle.data["raw_assets"]
        }
    except (csv.Error, UnicodeError):
        raise ScientificError(
            Diagnostic(
                "semantic",
                "INVALID_FIXTURE_SOURCE",
                "Expected a valid UTF-8 synthetic CSV artifact.",
            )
        ) from None
    for observation in bundle.data["observations"]:
        source = bundle.records[observation["source_record_id"]].data
        locator = source["locator"]
        require(
            locator.get("dialect_id") == "fixture-comma-utf8-header-v1",
            "UNSUPPORTED_FIXTURE_LOCATOR",
            "Expected the approved synthetic CSV dialect.",
        )
        require(
            source["member_key"] == "record",
            "UNSUPPORTED_FIXTURE_MEMBER",
            "Each synthetic CSV row has one source member named record.",
        )
        rows = tables[source["asset_id"]]
        # Bundle admission already checked exact integrality and safe bounds.
        ordinal = int(locator["ordinal"])
        require(
            1 <= ordinal <= len(rows),
            "FIXTURE_SOURCE_MISMATCH",
            "Synthetic record ordinal falls outside the source artifact.",
        )
        native = rows[ordinal - 1]
        measurements = {m["source_key"]: m for m in observation["native_measurements"]}
        confidence = observation["native_confidence"]
        require(
            source.get("native_fields") == native
            and confidence is not None
            and confidence["raw_value"] == native.get("confidence")
            and measurements.get("frp", {}).get("raw_value") == native.get("frp")
            and observation["acquisition"].get("native_time") == native.get("time"),
            "FIXTURE_SOURCE_MISMATCH",
            "Synthetic projection disagrees with native tokens.",
        )


def _check_fixture_outputs(bundle: ScientificBundle, artifacts: dict[str, bytes]) -> None:
    payload = bundle.to_dict()
    for run in payload["runs"]:
        manifest = parse_json(artifact_bytes(artifacts, run["manifest"]["ref"]))
        require(
            manifest == run["inputs"],
            "FIXTURE_MANIFEST_MISMATCH",
            "The synthetic manifest disagrees with the ordered run inputs.",
        )
        group = _OUTPUT_GROUPS.get(run["purpose"])
        require(
            group is not None and len(run["outputs"]) == 1,
            "FIXTURE_OUTPUT_MISMATCH",
            "Expected one typed synthetic artifact per fixture run.",
        )
        rows = parse_json(artifact_bytes(artifacts, run["outputs"][0]["ref"]))
        # Compare the approved fixture serialization's scientific payload.
        require(
            canonical_bytes(rows) == canonical_bytes(payload[group]),
            "FIXTURE_OUTPUT_MISMATCH",
            "Synthetic result artifact disagrees with its records.",
        )


def _check_replay(bundle: ScientificBundle, probe: object) -> None:
    require(
        isinstance(probe, dict)
        and {"asset_id", "locator", "member_key", "expected_observation_id"} <= probe.keys(),
        "INVALID_FIXTURE_REPLAY",
        "Expected a complete synthetic replay probe.",
    )
    require(
        isinstance(probe["expected_observation_id"], str),
        "INVALID_FIXTURE_REPLAY",
        "Expected an observation identifier for the replay probe.",
    )
    observation = bundle.records.get(probe["expected_observation_id"])
    require(
        observation is not None and observation.record_type == "Observation",
        "INVALID_FIXTURE_REPLAY",
        "The synthetic replay must name a known observation.",
    )
    source = bundle.records[observation.data["source_record_id"]].data
    require(
        all(probe[key] == source[key] for key in ("asset_id", "locator", "member_key")),
        "INVALID_FIXTURE_REPLAY",
        "Replay locator disagrees with the original source record.",
    )
    source_id = record_id(probe["asset_id"], probe["locator"], probe["member_key"])
    product = bundle.records[observation.data["descriptor_id"]].data
    require(
        observation_id(product["product_version_id"], source_id) == observation.identifier,
        "INVALID_FIXTURE_REPLAY",
        "Replay changed the published observation identity.",
    )


def load_synthetic_bundle(
    bundle_path: Path = DEFAULT_BUNDLE, artifacts_path: Path = DEFAULT_ARTIFACTS
) -> ScientificBundle:
    """Admit only the synthetic fixture format, verifying its source and result bytes."""
    sidecar = read_json(artifacts_path)
    require(
        isinstance(sidecar, dict) and isinstance(sidecar.get("artifacts"), dict),
        "INVALID_FIXTURE_SIDECAR",
        "Expected a synthetic artifact sidecar object.",
    )
    require(
        isinstance(sidecar.get("fixture_note"), str)
        and sidecar["fixture_note"].startswith("SYNTHETIC"),
        "INVALID_FIXTURE_SIDECAR",
        "Sidecar must identify its synthetic origin.",
    )
    require(
        all(isinstance(value, str) for value in sidecar["artifacts"].values()),
        "INVALID_FIXTURE_SIDECAR",
        "Synthetic artifact payloads must be UTF-8 text.",
    )
    artifacts = {key: value.encode("utf-8") for key, value in sidecar["artifacts"].items()}
    payload = read_json(bundle_path)
    require(
        isinstance(payload, dict) and payload.get("data_origin") == "SYNTHETIC",
        "FIXTURE_ORIGIN_MISMATCH",
        "The synthetic loader requires an explicitly synthetic bundle.",
    )
    bundle = ScientificBundle(payload, artifacts)
    _check_fixture_sources(bundle, artifacts)
    _check_fixture_outputs(bundle, artifacts)
    _check_replay(bundle, sidecar.get("repeated_ingestion"))
    return bundle
