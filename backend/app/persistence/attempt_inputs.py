"""Internal, content-addressed scientific admission evidence for an attempt."""

from dataclasses import dataclass
from hashlib import sha256

from backend.scientific_core import Record, ScientificBundle, parse_json
from backend.scientific_core.identity import canonical_bytes, config_identity_payload

ALG01_METHOD = ("HAVERSINE_BASELINE", "alg-01-v1")
INPUT_PIN_PREFIX = "int01-inputs:"


def effective_configuration(config: Record) -> Record:
    """Use the accepted identity projection and retain the accepted configuration ID."""
    payload = config_identity_payload(config.to_dict())
    return Record("AssociationConfig", dict(payload, config_id=config.identifier))


def checked_qc_ids(bundle: ScientificBundle, candidates: tuple[str, ...]) -> tuple[str, ...]:
    """Order unique, admitted failing QC identifiers for the configured selection."""
    if any(not isinstance(item, str) for item in candidates) or len(set(candidates)) != len(
        candidates
    ):
        raise ValueError("Selected QC identifiers must be unique strings.")
    for item in candidates:
        record = bundle.records.get(item)
        if record is None or record.record_type != "QCResult" or record.data["outcome"] != "FAIL":
            raise ValueError("Selected QC identifiers must name admitted FAIL records.")
    return tuple(sorted(candidates))


@dataclass(frozen=True, slots=True)
class AttemptPin:
    dataset_id: str
    revision_ref: str
    revision_sha256: str
    qc_ids: tuple[str, ...]
    fingerprint: tuple[str, str]

    def to_bytes(self) -> bytes:
        encoding, fingerprint = self.fingerprint
        return canonical_bytes(
            {
                "version": "int01-inputs-v1",
                "dataset_id": self.dataset_id,
                "dataset_revision": self.revision,
                "selected_qc_exclusion_ids": list(self.qc_ids),
                "input_records_encoding": encoding,
                "input_records_sha256": fingerprint,
            }
        )

    @property
    def revision(self) -> dict[str, str]:
        return {"ref": self.revision_ref, "sha256": self.revision_sha256}

    @property
    def artifact(self) -> dict[str, str]:
        digest = sha256(self.to_bytes()).hexdigest()
        return {"ref": INPUT_PIN_PREFIX + digest, "sha256": digest}

    @classmethod
    def from_bytes(cls, contents: bytes) -> "AttemptPin":
        data = parse_json(contents)
        revision = data["dataset_revision"]
        pin = cls(
            data["dataset_id"],
            revision["ref"],
            revision["sha256"],
            tuple(data["selected_qc_exclusion_ids"]),
            (data["input_records_encoding"], data["input_records_sha256"]),
        )
        if pin.to_bytes() != contents:
            raise ValueError("The input evidence is not an exact canonical INT-01 pin.")
        return pin


@dataclass(frozen=True, slots=True)
class AttemptInputs:
    bundle: ScientificBundle
    pin: AttemptPin | None

    def evidence(self) -> dict[str, bytes]:
        return {self.pin.artifact["ref"]: self.pin.to_bytes()} if self.pin else {}
