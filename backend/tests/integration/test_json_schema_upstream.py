"""Exercise selected official JSON Schema suite cases under Draft 2020-12."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[3]
GROUPS = json.loads((ROOT / "validation/contracts/upstream/draft2020-12-subset.json").read_text())


@pytest.mark.integration
@pytest.mark.contract
@pytest.mark.parametrize(
    ("schema", "data", "valid"),
    [
        pytest.param(group["schema"], case["data"], case["valid"], id=case["description"])
        for group in GROUPS
        for case in group["tests"]
    ],
)
def test_selected_upstream_examples(schema, data, valid):
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    if valid:
        validator.validate(data)
    else:
        with pytest.raises(ValidationError):
            validator.validate(data)
