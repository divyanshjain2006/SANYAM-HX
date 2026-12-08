"""Offline structural verification of the published draft, independent of semantic tests."""

import copy
import json
import re
from datetime import datetime
from pathlib import Path

from identity_vectors import parse_input
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = parse_input((ROOT / "contracts/schemas/common_observation_0.1.0.schema.json").read_text())
BUNDLE = parse_input((ROOT / "contracts/examples/synthetic_observation_bundle.json").read_text())
FORMATS = FormatChecker(formats=[])


@FORMATS.checks("date-time")
def utc_timestamp(value):
    # The contract permits only UTC, Gregorian dates and up to microseconds.
    if not isinstance(value, str):
        return True
    if not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?Z",
        value,
    ):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


def verify():
    if not __debug__:
        raise RuntimeError("Run verification without -O")
    assert SCHEMA["$schema"] == Draft202012Validator.META_SCHEMA["$id"]
    Draft202012Validator.check_schema(SCHEMA)
    refs = re.findall(r'"\$ref":\s*"([^"]+)"', json.dumps(SCHEMA))
    for ref in refs:
        assert ref.startswith("#/$defs/") and ref[8:] in SCHEMA["$defs"], ref
    validator = Draft202012Validator(SCHEMA, format_checker=FORMATS)
    validator.validate(BUNDLE)
    count = [1, 0]

    def case(group, index, updates, expect=True, remove=()):
        sample = copy.deepcopy(BUNDLE)
        row = sample[group][index]
        row.update(updates)
        for key in remove:
            del row[key]
        errors = list(validator.iter_errors(sample))
        assert (not errors) == expect, (
            group,
            updates,
            remove,
            [e.json_path for e in errors],
        )
        count[not expect] += 1

    observation = BUNDLE["observations"][0]
    case("observations", 0, {}, remove=["native_confidence"], expect=False)
    case("observations", 0, {}, remove=["source_detection"])
    for invalid in (
        "2000-02-30T00:00:00Z",
        "2000-01-01T24:00:00Z",
        "2000-01-01T00:00:00+01:00",
        "not-a-date",
    ):
        case("observations", 0, {"ingested_at": invalid}, False)
    case("observations", 0, {"ingested_at": "2000-02-29T00:00:00Z"})
    case(
        "observations",
        0,
        {"acquisition": dict(observation["acquisition"], utc=None, precision="UNKNOWN")},
    )
    case(
        "observations",
        0,
        {"acquisition": dict(observation["acquisition"], precision="EXACTISH")},
        False,
    )
    case("observations", 0, {"position": [0, 91]}, False)
    case("observations", 0, {"position": [-181, 0]}, False)
    case("observations", 0, {"invented_field": True}, False)
    for value in (-1, None):
        measurement = dict(observation["native_measurements"][0], value=value)
        case("observations", 0, {"native_measurements": [measurement]}, False)
    case("candidate_associations", 0, {"iou": 1.1}, False)
    case("candidate_associations", 0, {"association_probability": 0}, False)
    case("candidate_associations", 0, {"outcome": "REJECTED", "reason_codes": []}, False)
    case("configs", 0, {"uncertainty_policy": "REPORT_WHEN_SUPPORTED"}, False)
    case("configs", 0, {"parameters": BUNDLE["configs"][1]["parameters"]}, False)
    case(
        "configs",
        1,
        {"parameters": dict(BUNDLE["configs"][1]["parameters"], max_centroid_distance_m=2000)},
        False,
    )
    case("configs", 0, {"max_acquisition_delta_s": -1}, False)
    for quality in (
        "NATIVE_CORNERS",
        "SWATH_RECONSTRUCTED",
        "APPROX_ORIENTED_RECTANGLE",
        "APPROX_UNORIENTED_RECTANGLE",
    ):
        case("geometries", 1, {"quality": quality})
    for quality in ("MISSING", "INVALID"):
        case("geometries", 1, {"quality": quality, "geometry": None})
        case("geometries", 1, {"quality": quality}, False)
    case("geometries", 1, {"quality": "POINT_ONLY"}, False)
    case("geometries", 1, {"crs": "EPSG:3857"}, False)
    case("geometries", 1, {}, remove=["derivation_run_id"], expect=False)
    print(
        f"Draft 2020-12 meta-schema passed; {len(refs)} local references; {count[0]} positive and {count[1]} negative structural cases passed."
    )


if __name__ == "__main__":
    verify()
