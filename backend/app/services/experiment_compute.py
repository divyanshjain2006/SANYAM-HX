"""Closed, bounded envelopes for one accepted ALG-01 compute invocation."""

from base64 import b64decode, b64encode
from dataclasses import asdict

from backend.app.persistence.attempt_inputs import AttemptInputs
from backend.app.persistence.grouped_budget import MAX_INPUT_BYTES, MAX_MEMBER_BYTES
from backend.app.persistence.results import AssociationOutput
from backend.scientific_core import Record, ScientificBundle, parse_json
from backend.scientific_core.identity import canonical_bytes
from backend.scientific_core.matching.baseline import prepare_input_fingerprint, run_baseline

from .execution import ScientificCoreAdapter

# Base64 is confined to this transport. The selected input accounting is bound
# independently on its canonical SQLite fields before an attempt is launched.
MAX_WIRE_INPUT = 2 * MAX_INPUT_BYTES


def _closed(payload: bytes, keys: set[str], maximum: int) -> dict:
    if not payload or len(payload) > maximum:
        raise ValueError("Grouped compute envelope exceeds its budget.")
    value = parse_json(payload)
    if type(value) is not dict or value.keys() != keys or canonical_bytes(value) != payload:
        raise ValueError("Grouped compute envelope is not canonical or complete.")
    return value


def encode_inputs(run_id: str, configuration: Record, inputs: AttemptInputs) -> bytes:
    if inputs.pin is None:
        raise ValueError("Grouped compute requires an immutable input pin.")
    encoded = canonical_bytes(
        {
            "run_id": run_id,
            "configuration": configuration.to_dict(),
            "bundle": inputs.bundle.to_dict(),
            "artifacts": {
                ref: b64encode(data).decode("ascii")
                for ref, data in inputs.bundle.artifacts.items()
            },
            "qc_ids": list(inputs.pin.qc_ids),
        }
    )
    if len(encoded) > MAX_WIRE_INPUT:
        raise ValueError("Grouped compute inputs exceed the local transport bound.")
    return encoded


def compute(payload: bytes) -> bytes:
    value = _closed(
        payload, {"run_id", "configuration", "bundle", "artifacts", "qc_ids"}, MAX_WIRE_INPUT
    )
    bundle = ScientificBundle(
        value["bundle"],
        {ref: b64decode(data, validate=True) for ref, data in value["artifacts"].items()},
    )
    config = Record("AssociationConfig", value["configuration"])
    if bundle.data["data_origin"] != "SYNTHETIC":
        raise ValueError("Grouped compute requires synthetic inputs.")
    adapter = ScientificCoreAdapter(run_baseline, prepare_input_fingerprint)
    output = adapter.execute_pinned(bundle, config, value["run_id"], tuple(value["qc_ids"]))
    encoded = canonical_bytes(asdict(output))
    if len(encoded) > MAX_MEMBER_BYTES:
        raise ValueError("Grouped compute output exceeds its transport bound.")
    return encoded


def decode_output(payload: bytes) -> AssociationOutput:
    value = _closed(payload, {"associations", "dispositions", "provenance"}, MAX_MEMBER_BYTES)
    if (
        type(value["associations"]) is not list
        or type(value["dispositions"]) is not list
        or (type(value["provenance"]) is not dict)
    ):
        raise ValueError("Grouped compute returned invalid publication records.")
    return AssociationOutput(**value)
