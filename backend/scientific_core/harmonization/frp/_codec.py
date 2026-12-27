"""Bounded ASCII JSON for the controlled ALG-04 profile."""

from collections.abc import Iterator
import json

MAX_DEPTH = 12


class IntegerToken(str):
    """A checked decimal spelling awaiting the scientific work reservation."""


def _integer(text: str) -> IntegerToken:
    magnitude = text.removeprefix("-")
    if text == "-0" or (len(magnitude), magnitude) > (19, "9223372036854775807"):
        raise ValueError("Invalid or out-of-range decimal integer")
    return IntegerToken(text)


def _unsupported(_: str):
    raise ValueError("Only exact integer JSON numbers are supported")


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def _guard_structure(data: bytes) -> None:
    depth = 0
    quoted = escaped = False
    for byte in data:
        if not 32 <= byte <= 126:
            raise ValueError("Authority must contain printable ASCII only")
        if quoted:
            if escaped:
                if byte not in (34, 92):
                    raise ValueError("Noncanonical string escape")
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                quoted = False
        elif byte == 34:
            quoted = True
        elif byte in (91, 123):
            depth += 1
            if depth > MAX_DEPTH:
                raise ValueError("Authority nesting exceeds the profile limit")
        elif byte in (93, 125):
            depth -= 1
            if depth < 0:
                raise ValueError("Invalid authority nesting")
        elif byte == 32:
            raise ValueError("Insignificant whitespace is outside the authority codec")


def parse(data: bytes) -> dict:
    _guard_structure(data)
    value = json.loads(
        data,
        parse_int=_integer,
        parse_float=_unsupported,
        parse_constant=_unsupported,
        object_pairs_hook=_object,
    )
    if type(value) is not dict:
        raise ValueError("Expected an authority object")
    return value


def materialize(value):
    if type(value) is IntegerToken:
        return int(value)
    if type(value) is list:
        return [materialize(child) for child in value]
    if type(value) is dict:
        return {key: materialize(child) for key, child in value.items()}
    return value


def tokens(value) -> Iterator[bytes]:
    if type(value) is dict:
        yield b"{"
        for index, key in enumerate(sorted(value)):
            if index:
                yield b","
            yield from tokens(key)
            yield b":"
            yield from tokens(value[key])
        yield b"}"
    elif type(value) is list:
        yield b"["
        for index, child in enumerate(value):
            if index:
                yield b","
            yield from tokens(child)
        yield b"]"
    else:
        yield json.dumps(value, ensure_ascii=True, allow_nan=False).encode("ascii")


def size(value) -> int:
    """Count canonical bytes before any output stream is encoded."""
    if type(value) is dict:
        return (
            2
            + max(0, len(value) - 1)
            + sum(size(key) + 1 + size(child) for key, child in value.items())
        )
    if type(value) is list:
        return 2 + max(0, len(value) - 1) + sum(map(size, value))
    if type(value) is str:
        return 2 + len(value) + value.count('"') + value.count(chr(92))
    if type(value) is int:
        return len(str(value))
    return 5 if value is False else 4
