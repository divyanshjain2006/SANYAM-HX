"""Validate one association result and derive all durable publication records."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from hashlib import sha256

from backend.scientific_core import Record, ScientificBundle, parse_json
from backend.scientific_core.identity import canonical_bytes

type FingerprintVerifier = Callable[[ScientificBundle, Record], tuple[str, str]]


@dataclass(frozen=True, slots=True)
class AssociationOutput:
    associations: Sequence[dict]
    dispositions: Sequence[dict]
    provenance: dict | None = None


def _effective_config(record: Record) -> dict:
    """Order supported configuration sets as declared by scientific identity v1."""
    config = record.to_dict()
    if "product_descriptor_ids" in config:
        config["product_descriptor_ids"].sort()
    if "allowed_geometry_qualities" in config["parameters"]:
        config["parameters"]["allowed_geometry_qualities"].sort()
    # Application admission gates native confidence filters for this deployment.
    if config.get("native_confidence_filters"):
        raise ValueError("Native confidence filters are unavailable for durable execution.")
    return config


def _verify_provenance(
    provenance: dict | None,
    inputs: ScientificBundle,
    run: dict,
    configuration: dict,
    verify_fingerprint: FingerprintVerifier | None,
) -> None:
    if provenance is None and verify_fingerprint is None and run["data_origin"] == "SYNTHETIC":
        return  # The fixture adapter path exercises publication without method provenance.
    if not isinstance(provenance, dict) or verify_fingerprint is None:
        raise ValueError("Method provenance requires a trusted fingerprint verifier.")
    configuration_record = Record("AssociationConfig", configuration)
    effective = _effective_config(configuration_record)
    claimed = _effective_config(Record("AssociationConfig", provenance["configuration"]))
    if (
        claimed != effective
        or provenance["run_id"] != run["run_id"]
        or provenance["data_origin"] != run["data_origin"]
        or provenance["selected_qc_exclusion_ids"] != []
    ):
        raise ValueError("Method provenance does not match the pinned attempt.")

    asset_ids = {
        inputs.records[row["source_record_id"]].data["asset_id"]
        for row in inputs.data["observations"]
    }
    assets = [
        {"asset_id": key, "sha256": inputs.records[key].data["sha256"]} for key in sorted(asset_ids)
    ]
    supplied = provenance["source_assets"]
    if (
        not isinstance(supplied, list)
        or sorted(supplied, key=lambda row: row["asset_id"]) != assets
    ):
        raise ValueError("Method source assets do not match the admitted observation sources.")
    encoding, digest = verify_fingerprint(inputs, Record("AssociationConfig", effective))
    expected = {
        "run_id": run["run_id"],
        "data_origin": run["data_origin"],
        "configuration": effective,
        "source_assets": assets,
        "selected_qc_exclusion_ids": [],
        "input_records_encoding": encoding,
        "input_records_sha256": digest,
    }
    if (
        not isinstance(encoding, str)
        or not encoding
        or not re.fullmatch(r"[0-9a-f]{64}", digest)
        or dict(provenance, configuration=effective, source_assets=assets) != expected
    ):
        raise ValueError("Method input fingerprint or result provenance failed verification.")
    provenance.update(expected)


def prepare_publication(
    view: dict,
    inputs: ScientificBundle,
    output: AssociationOutput,
    verify_fingerprint: FingerprintVerifier | None,
) -> tuple[dict[str, list[dict]], dict[str, bytes]]:
    """Validate the scientific graph and bind each projection to the same detached result."""
    run = view["run"]
    run_id = run["run_id"]
    envelope = parse_json(
        canonical_bytes(
            {
                "candidate_associations": list(output.associations),
                "dispositions": list(output.dispositions),
                "provenance": output.provenance,
            }
        )
    )
    edges = envelope["candidate_associations"]
    dispositions = envelope["dispositions"]
    provenance = envelope["provenance"]
    edges.sort(key=lambda row: (row["modis_observation_id"], row["viirs_observation_id"]))
    dispositions.sort(key=lambda row: row["observation_id"])
    source = inputs.to_dict()
    expected = {row["observation_id"] for row in source["observations"]}
    if (
        len(dispositions) != len(expected)
        or {row["observation_id"] for row in dispositions} != expected
        or any(row["run_id"] != run_id for row in (*edges, *dispositions))
    ):
        raise ValueError("Publication does not assess the admitted dataset and run.")
    _verify_provenance(provenance, inputs, run, view["configuration"], verify_fingerprint)

    documents = {
        "associations": edges,
        "dispositions": dispositions,
        "scientific-result": envelope,
    }
    if provenance is not None:
        documents["method-provenance"] = provenance
    artifacts = {f"{run_id}:{kind}": canonical_bytes(value) for kind, value in documents.items()}
    entries = [{"ref": ref, "sha256": sha256(data).hexdigest()} for ref, data in artifacts.items()]
    ref = f"{run_id}:output-manifest"
    artifacts[ref] = canonical_bytes(entries)
    manifest = {"ref": ref, "sha256": sha256(artifacts[ref]).hexdigest()}
    if artifacts.keys() & inputs.artifacts.keys():
        raise ValueError("Publication artifacts cannot replace registered inputs.")
    run["outputs"] = [*entries, manifest]
    if not any(row["config_id"] == run["config_id"] for row in source["configs"]):
        source["configs"].append(view["configuration"])
    source["runs"].append(run)
    source["candidate_associations"].extend(edges)
    source["dispositions"].extend(dispositions)
    ScientificBundle(source, dict(inputs.artifacts) | artifacts)
    return {
        "listAssociations": edges,
        "listDispositions": dispositions,
        "listEvidence": [
            {
                "id": "output-manifest",
                "run_id": run_id,
                "data_origin": run["data_origin"],
                "kind": "OUTPUT_MANIFEST",
                "artifact": manifest,
                "description": "Checksums of the atomically published scientific records.",
            }
        ],
    }, artifacts
