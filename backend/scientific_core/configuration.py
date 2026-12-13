"""Scientific configuration validation independent of execution availability."""

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from .identity import IDENTITY_VERSION, config_id
from .models import Record
from .parsing import snapshot_json
from .schema import SCHEMA_VERSION, validate_structure


def validate_configuration(payload: dict[str, Any]) -> Record:
    """Validate a supplied configuration or identify an unsigned configuration."""
    payload = snapshot_json(payload)
    if isinstance(payload, dict) and "config_id" not in payload:
        # Validate the exact method branch before interpreting set-valued fields.
        candidate = dict(payload, config_id="config:" + "0" * 64)
        validate_structure("AssociationConfig", candidate)
        payload = dict(payload, config_id=config_id(payload))
    return Record("AssociationConfig", payload)


def haversine_configuration(
    *,
    earth_radius_m: float,
    algorithm_version: str,
    max_centroid_distance_m: float = 2000,
    max_acquisition_delta_s: float = 1800,
    product_descriptor_ids: Sequence[str] | None = None,
) -> Record:
    """Materialize inclusive gates and optionally restrict to exact descriptor revisions."""
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "identity_version": IDENTITY_VERSION,
        "algorithm": "HAVERSINE_BASELINE",
        "algorithm_version": algorithm_version,
        "maturity": "EXPERIMENTAL",
        "max_acquisition_delta_s": max_acquisition_delta_s,
        "time_policy": "REPORTED_UTC_MINUTE_OR_FINER",
        "parameters": {
            "earth_radius_m": earth_radius_m,
            "max_centroid_distance_m": max_centroid_distance_m,
        },
    }
    if product_descriptor_ids is not None:
        payload["product_descriptor_ids"] = list(product_descriptor_ids)
    return validate_configuration(payload)


def has_modis_viirs_pair(instruments: Iterable[str]) -> bool:
    """Check that a descriptor selection can supply both instruments."""
    return set(instruments) == {"MODIS", "VIIRS"}


def footprint_meets_config(geometry: Mapping[str, Any], config: Mapping[str, Any]) -> bool:
    """Check configured quality and uncertainty for a structurally validated footprint."""
    return geometry["quality"] in config["parameters"]["allowed_geometry_qualities"] and (
        config.get("uncertainty_policy") != "REQUIRE_GEOMETRY_UNCERTAINTY"
        or geometry.get("position_uncertainty_m") is not None
    )
