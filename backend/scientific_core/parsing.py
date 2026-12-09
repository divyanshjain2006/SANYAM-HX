"""Strict UTF-8 JSON admission for the approved canonicalization domain."""

import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from .errors import Diagnostic, ScientificError

_MAX_SAFE_INTEGER = 2**53 - 1


class RoundedFraction(float):
    """Binary64 value whose source token was fractional before rounding."""

    __slots__ = ()


def _invalid(code: str, message: str) -> ScientificError:
    return ScientificError(Diagnostic("input", code, message))


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise _invalid("DUPLICATE_KEY", "JSON objects must have unique property names.")
    return result


def _integer(token: str) -> int:
    # Reject oversized tokens before invoking the interpreter's integer parser.
    if len(token.lstrip("-")) > 16 or abs(int(token)) > _MAX_SAFE_INTEGER:
        raise _invalid("UNSAFE_INTEGER", "Integer exceeds the interoperable range.")
    return int(token)


def _finite(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise _invalid("NONFINITE_NUMBER", "JSON numbers must be finite.")
    return value


def _decimal_number(token: str) -> float:
    # Integer fields need evidence of exact integrality before binary64 rounding.
    # Other scientific numbers retain the approved binary64 canonicalization.
    try:
        exact = Decimal(token)
    except InvalidOperation:
        raise _invalid("UNSUPPORTED_NUMBER", "Unsupported JSON number representation.") from None
    fractional = exact != exact.to_integral_value()
    value = _finite(token)
    if fractional and value.is_integer():
        return RoundedFraction(value)
    return value


def _admit_value(value: Any, *, detach: bool) -> Any:
    if type(value) is str:
        value.encode("utf-8")
    elif type(value) is dict:
        checked = {} if detach else value
        for key, child in value.items():
            if type(key) is not str:
                raise _invalid("INVALID_JSON_TYPE", "JSON object keys must be strings.")
            key.encode("utf-8")
            item = _admit_value(child, detach=detach)
            if detach:
                checked[key] = item
        return checked
    elif type(value) is list:
        if detach:
            return [_admit_value(child, detach=True) for child in value]
        for child in value:
            _admit_value(child, detach=False)
    elif type(value) is int and abs(value) > _MAX_SAFE_INTEGER:
        raise _invalid("UNSAFE_INTEGER", "Integer exceeds the interoperable range.")
    elif type(value) in (float, RoundedFraction):
        if not math.isfinite(value):
            raise _invalid("NONFINITE_NUMBER", "JSON numbers must be finite.")
    elif value is not None and type(value) not in (int, float, bool):
        raise _invalid("INVALID_JSON_TYPE", "Expected a plain JSON value.")
    return value


def _admit_json(value: Any, *, detach: bool) -> Any:
    try:
        return _admit_value(value, detach=detach)
    except UnicodeError:
        raise _invalid("INVALID_UNICODE", "JSON strings must contain valid Unicode.") from None
    except RecursionError:
        raise _invalid("INVALID_JSON_DEPTH", "JSON nesting exceeds the supported depth.") from None
    except RuntimeError:
        raise _invalid(
            "INPUT_CHANGED_DURING_COPY", "JSON input changed during validation."
        ) from None


def validate_json_value(value: Any) -> None:
    """Validate an in-memory JSON tree before schema validation or hashing."""
    _admit_json(value, detach=False)


def snapshot_json(value: Any) -> Any:
    """Copy admitted containers without calling methods on unknown input objects."""
    return _admit_json(value, detach=True)


def parse_json(source: str | bytes) -> Any:
    """Decode strict JSON, keeping decoded native strings and binary64 values."""
    if not isinstance(source, (str, bytes)):
        raise _invalid("INVALID_JSON_TYPE", "Expected JSON text or UTF-8 bytes.")
    try:
        if isinstance(source, bytes):
            source = source.decode("utf-8")
        value = json.loads(
            source,
            object_pairs_hook=_pairs,
            parse_int=_integer,
            parse_float=_decimal_number,
            parse_constant=_finite,
        )
    except UnicodeError:
        raise _invalid("INVALID_UNICODE", "JSON input must be valid UTF-8.") from None
    except json.JSONDecodeError:
        raise _invalid("MALFORMED_JSON", "Input is not a complete JSON document.") from None
    except RecursionError:
        raise _invalid("INVALID_JSON_DEPTH", "JSON nesting exceeds the supported depth.") from None
    validate_json_value(value)
    return value


def read_json(path: Path) -> Any:
    """Read an explicitly selected local JSON document."""
    return parse_json(path.read_bytes())
