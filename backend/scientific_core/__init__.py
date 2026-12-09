"""SANYAM-HX offline scientific record and provenance foundation."""

from .configuration import haversine_configuration, validate_configuration
from .errors import Diagnostic, ScientificError
from .fixtures import load_synthetic_bundle
from .graph import ScientificBundle
from .models import Record, RecordType, reconcile_observation
from .parsing import parse_json, read_json
from .provenance import sha256_file
from .schema import SCHEMA_VERSION, validate_structure

__all__ = [
    "SCHEMA_VERSION",
    "Diagnostic",
    "Record",
    "RecordType",
    "ScientificBundle",
    "ScientificError",
    "haversine_configuration",
    "load_synthetic_bundle",
    "parse_json",
    "read_json",
    "reconcile_observation",
    "sha256_file",
    "validate_configuration",
    "validate_structure",
]
