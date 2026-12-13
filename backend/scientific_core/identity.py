"""Version 1 scientific identity recipes from the Common Observation specification."""

import hashlib
from collections.abc import Mapping
from copy import deepcopy
from typing import Any
from uuid import uuid4

import rfc8785

from .errors import require
from .parsing import snapshot_json, validate_json_value
from .schema import validate_structure

IDENTITY_VERSION = "1"
PRODUCT_FIELDS = (
    "data_origin",
    "source_namespace",
    "instrument",
    "platform",
    "product_code",
    "processing_level",
    "collection",
    "processing_version",
    "processing_mode",
)
RECIPE_FIELDS = (
    "schema_version",
    "data_origin",
    "purpose",
    "config_id",
    "manifest",
    "inputs",
    "algorithm_versions",
    "source_commit",
    "dependency_versions",
)
IDENTITY_FIELDS = {
    "RawAsset": "asset_id",
    "ProductDescriptor": "descriptor_id",
    "SourceRecordReference": "record_id",
    "Observation": "observation_id",
    "NativeMeasurement": "measurement_id",
    "GeometryRecord": "geometry_id",
    "QCResult": "qc_id",
    "AssociationConfig": "config_id",
    "ProcessingRun": "run_id",
    "CandidateAssociation": "edge_id",
    "AssociationDisposition": "disposition_id",
}


def canonical_bytes(value: Any) -> bytes:
    """Encode a plain JSON value under RFC 8785 and the contract input policy."""
    validate_json_value(value)
    return rfc8785.dumps(value)


def _hash(prefix: str, *arguments: Any) -> str:
    preimage = canonical_bytes([prefix, IDENTITY_VERSION, *arguments])
    return prefix + ":" + hashlib.sha256(preimage).hexdigest()


def asset_id(content: bytes) -> str:
    return "asset:" + hashlib.sha256(content).hexdigest()


def product_version_id(descriptor: Mapping[str, Any]) -> str:
    return _hash("product", *(descriptor[k] for k in PRODUCT_FIELDS))


def _without(row: Mapping[str, Any], field: str) -> dict[str, Any]:
    return {k: v for k, v in row.items() if k != field}


def descriptor_id(descriptor: Mapping[str, Any]) -> str:
    return _hash("descriptor", _without(descriptor, "descriptor_id"))


def record_id(asset: str, locator: dict[str, Any], member: str) -> str:
    locator = snapshot_json(locator)
    kind = locator.get("kind") if isinstance(locator, dict) else None
    definition = (
        {"CSV": "CsvLocator", "PIXEL": "PixelLocator"}.get(kind) if isinstance(kind, str) else None
    )
    require(definition is not None, "INVALID_SOURCE_LOCATOR", "Expected a CSV or pixel locator.")
    validate_structure(definition, locator)
    require(
        isinstance(member, str) and member, "INVALID_SOURCE_MEMBER", "Expected a source member key."
    )
    return _hash("record", asset, locator, member)


def observation_id(product_version: str, source_record: str) -> str:
    return _hash("obs", product_version, source_record)


def measurement_id(observation: str, source_key: str) -> str:
    return _hash("measurement", observation, source_key)


def geometry_id(geometry: Mapping[str, Any]) -> str:
    return _hash("geometry", _without(geometry, "geometry_id"))


def qc_id(qc: Mapping[str, Any]) -> str:
    return _hash(
        "qc",
        qc["run_id"],
        qc["observation_id"],
        qc["rule_id"],
        qc["rule_version"],
        qc.get("purpose"),
    )


def _ordered_set(values: list[str]) -> list[str]:
    require(
        len(values) == len(set(values)),
        "DUPLICATE_CONFIG_VALUE",
        "A configuration set contains duplicate values.",
    )
    return sorted(values)


def config_identity_payload(config: Mapping[str, Any]) -> dict[str, Any]:
    """Return the identity-v1 configuration projection with declared sets ordered."""
    payload = deepcopy(_without(config, "config_id"))
    if "product_descriptor_ids" in payload:
        payload["product_descriptor_ids"] = _ordered_set(payload["product_descriptor_ids"])
    parameters = payload["parameters"]
    if "allowed_geometry_qualities" in parameters:
        parameters["allowed_geometry_qualities"] = _ordered_set(
            parameters["allowed_geometry_qualities"]
        )
    filters = payload.get("native_confidence_filters")
    if filters is not None:
        scope = {(f["descriptor_id"], f["scheme"]) for f in filters}
        require(
            len(scope) == len(filters),
            "CONFLICTING_CONFIDENCE_FILTERS",
            "A descriptor and scheme can have only one confidence filter.",
            "native_confidence_filters",
        )
        for rule in filters:
            if rule["operator"] == "IN_SET":
                # Python str compares successive Unicode code points, shorter prefix first.
                # The independent JS verifier implements this v1 category order explicitly.
                rule["value"] = _ordered_set(rule["value"])
        payload["native_confidence_filters"] = sorted(filters, key=canonical_bytes)
    return payload


def config_id(config: Mapping[str, Any]) -> str:
    """Hash a structurally valid configuration, normalizing only declared sets."""
    return _hash("config", config_identity_payload(config))


def recipe_id(run: Mapping[str, Any]) -> str:
    keys = RECIPE_FIELDS + tuple(k for k in ("random_seeds", "execution_parameters") if k in run)
    return _hash("recipe", {k: run[k] for k in keys})


def new_run_id() -> str:
    return f"run:{uuid4()}"


def edge_id(edge: Mapping[str, Any]) -> str:
    return _hash(
        "edge",
        edge["run_id"],
        edge["config_id"],
        edge["modis_observation_id"],
        edge["viirs_observation_id"],
    )


def disposition_id(run: str, observation: str) -> str:
    return _hash("disposition", run, observation)
