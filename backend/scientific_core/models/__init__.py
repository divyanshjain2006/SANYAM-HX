"""Immutable snapshots of contract-defined models."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Literal

from ..errors import require
from ..identity import IDENTITY_FIELDS, canonical_bytes
from ..parsing import snapshot_json
from ..schema import validate_structure
from ..semantics import validate_local

type RecordType = Literal[
    "RawAsset",
    "ProductDescriptor",
    "SourceRecordReference",
    "Observation",
    "NativeMeasurement",
    "NativeConfidence",
    "GeometryRecord",
    "QCResult",
    "AssociationConfig",
    "ProcessingRun",
    "CandidateAssociation",
    "AssociationDisposition",
    "IdentityAssessment",
]


def freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: freeze(child) for key, child in value.items()})
    if isinstance(value, list):
        return tuple(map(freeze, value))
    return value


def thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: thaw(child) for key, child in value.items()}
    if isinstance(value, tuple):
        return list(map(thaw, value))
    return value


@dataclass(frozen=True, slots=True, init=False)
class Record:
    """A validated record snapshot. Use to_dict() for detached exchange data."""

    record_type: RecordType
    data: Mapping[str, Any]

    def __init__(self, record_type: RecordType, data: dict[str, Any]) -> None:
        require(not hasattr(self, "data"), "ALREADY_PUBLISHED", "A published record is immutable.")
        require(
            record_type in IDENTITY_FIELDS
            or record_type in {"NativeConfidence", "IdentityAssessment"},
            "UNKNOWN_MODEL",
            "Unknown scientific record model.",
        )
        snapshot = snapshot_json(data)
        validate_structure(record_type, snapshot)
        validate_local(record_type, snapshot)
        published = freeze(snapshot)
        object.__setattr__(self, "record_type", record_type)
        object.__setattr__(self, "data", published)

    @property
    def identifier(self) -> str | None:
        field = IDENTITY_FIELDS.get(self.record_type)
        return self.data[field] if field else None

    def to_dict(self) -> dict[str, Any]:
        return thaw(self.data)


def reconcile_observation(published: Record, proposed: Record) -> Record:
    """Return the existing projection on exact replay or report an identity conflict."""
    require(
        published.record_type == proposed.record_type == "Observation"
        and published.identifier == proposed.identifier,
        "DIFFERENT_OBSERVATION_ID",
        "Replay must reference the same observation identity.",
    )
    require(
        canonical_bytes(published.to_dict()) == canonical_bytes(proposed.to_dict()),
        "IMMUTABLE_OBSERVATION_CONFLICT",
        "An observation identity has conflicting projections.",
    )
    return published
