"""Check identity v1 categorical ordering against independent fixed vectors."""

import hashlib
import json
from pathlib import Path

import pytest
import rfc8785

from scientific_core import ScientificError, validate_configuration
from scientific_core.identity import config_id

ROOT = Path(__file__).resolve().parents[3]
VECTORS = json.loads(
    (ROOT / "validation/contracts/categorical_order_vectors.json").read_text(encoding="utf-8")
)
pytestmark = [pytest.mark.regression, pytest.mark.contract]


def _independent_preimage(config):
    filters = []
    for rule in config["native_confidence_filters"]:
        if rule["operator"] == "IN_SET":
            values = rule["value"]
            if any(any(0xD800 <= ord(char) <= 0xDFFF for char in value) for value in values):
                raise ValueError("invalid-unicode")
            if len(values) != len(set(values)):
                raise ValueError("duplicate-category")
            ordered = sorted(values, key=lambda value: tuple(map(ord, value)))
            rule = dict(rule, value=ordered)
        filters.append(rule)
    return rfc8785.dumps(
        ["config", "1", dict(config, native_confidence_filters=sorted(filters, key=rfc8785.dumps))]
    )


@pytest.mark.parametrize("case", VECTORS["cases"], ids=[case["name"] for case in VECTORS["cases"]])
def test_v1_categorical_order_with_fixed_canonical_bytes_and_digests(case):
    rules = [VECTORS["numeric_filter"], dict(VECTORS["categorical_filter"], value=case["values"])]
    if case.get("reverse_filters"):
        rules.reverse()
    config = dict(VECTORS["base"], native_confidence_filters=rules)
    if failure := case.get("expected_failure"):
        with pytest.raises(ValueError, match=failure):
            _independent_preimage(config)
        with pytest.raises(ScientificError) as error:
            config_id(config)
        assert (
            error.value.diagnostic.code
            == {
                "duplicate-category": "DUPLICATE_CONFIG_VALUE",
                "invalid-unicode": "INVALID_UNICODE",
            }[failure]
        )
        with pytest.raises(ScientificError):
            validate_configuration(config)
        return
    encoded = _independent_preimage(config)
    assert encoded == case["canonical"].encode("utf-8")
    assert hashlib.sha256(encoded).hexdigest() == case["sha256"]
    # Check the production configuration ID against the fixed digest in the vector.
    expected_id = "config:" + case["sha256"]
    assert config_id(config) == expected_id
    assert validate_configuration(config).identifier == expected_id
