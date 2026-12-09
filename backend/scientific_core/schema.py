"""Access to the authoritative checkout-local Draft 2020-12 contract."""

from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.protocols import Validator
from jsonschema.validators import extend
from referencing import Registry

from .errors import Diagnostic, ScientificError
from .parsing import RoundedFraction, read_json, validate_json_value
from .timestamps import parse_utc

SCHEMA_VERSION = "0.1.0"
ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "contracts/schemas" / f"common_observation_{SCHEMA_VERSION}.schema.json"


def _is_integer(checker: Any, value: Any) -> bool:
    return not isinstance(value, RoundedFraction) and Draft202012Validator.TYPE_CHECKER.is_type(
        value, "integer"
    )


_ScientificValidator = extend(
    Draft202012Validator,
    type_checker=Draft202012Validator.TYPE_CHECKER.redefine("integer", _is_integer),
)


@cache
def _validator() -> Validator:
    # A Registry has no retrieval callback. References resolve in this document.
    document = read_json(SCHEMA_PATH)
    checker = FormatChecker(formats=())
    checker.checks("date-time", raises=ScientificError)(parse_utc)
    Draft202012Validator.check_schema(document)
    return _ScientificValidator(document, registry=Registry(), format_checker=checker)


def declares_field(record_type: str, row: dict[str, Any], path: tuple[str | int, ...]) -> bool:
    """Check a declared property of an existing object in the approved schema."""
    root = _validator()
    definitions = root.schema["$defs"]

    def visit(shape: dict[str, Any], value: Any, parts: tuple[str | int, ...]) -> bool:
        if "$ref" in shape:
            return visit(definitions[shape["$ref"].removeprefix("#/$defs/")], value, parts)
        variants = shape.get("anyOf", shape.get("oneOf"))
        if variants:
            return any(
                root.evolve(schema={"$defs": definitions, **branch}).is_valid(value)
                and visit(branch, value, parts)
                for branch in variants
            )
        head, *tail = parts
        if isinstance(head, str):
            child = shape.get("properties", {}).get(head)
            if not tail:
                return child is not None
            child = child if child is not None else shape.get("additionalProperties")
        else:
            prefix = shape.get("prefixItems", ())
            child = prefix[head] if head < len(prefix) else shape.get("items")
        return isinstance(child, dict) and visit(child, value[head], tuple(tail))

    return visit(definitions[record_type], row, path)


def validate_structure(record_type: str, value: Any) -> None:
    """Validate a named definition with safe error categories and JSON pointers."""
    validate_json_value(value)
    root = _validator()
    if record_type not in root.schema["$defs"]:
        raise ScientificError(
            Diagnostic("input", "UNKNOWN_RECORD_TYPE", "Unknown scientific schema definition.")
        )
    validator = root.evolve(
        schema={"$defs": root.schema["$defs"], "$ref": f"#/$defs/{record_type}"}
    )
    error = next(validator.iter_errors(value), None)
    if error is not None:
        # Union diagnostics often contain the exact failing field in a child.
        def deepest(issue):
            return max(
                map(deepest, issue.context),
                key=lambda child: len(child.absolute_path),
                default=issue,
            )

        error = deepest(error)
        keyword = str(error.validator)
        raise ScientificError(
            Diagnostic(
                "structural",
                "SCHEMA_" + keyword.upper(),
                f"Record violates the {keyword} constraint.",
                tuple(error.absolute_path),
            )
        )
