"""Check independent RFC 8785 canonical bytes and strict contract input admission."""

import hashlib
import json
import math
from pathlib import Path

import rfc8785


def parse_input(source):
    def pairs(items):
        if len(dict(items)) != len(items):
            raise ValueError("duplicate property")
        return dict(items)

    def finite(token):
        value = float(token)
        if not math.isfinite(value):
            raise ValueError("non-finite number")
        return value

    def integer(token):
        value = int(token)
        if abs(value) > 2**53 - 1:
            raise ValueError("unsafe integer token")
        return value

    return json.loads(
        source,
        object_pairs_hook=pairs,
        parse_int=integer,
        parse_float=finite,
        parse_constant=finite,
    )


def verify():
    if not __debug__:
        raise RuntimeError("Run without -O")
    cases = json.loads(Path(__file__).with_name("identity_vectors.json").read_text())
    for case in cases:
        try:
            encoded = rfc8785.dumps(parse_input(case["input_json"]))
        except (ValueError, UnicodeError):
            if case.get("expected_failure"):
                continue
            raise
        assert not case.get("expected_failure"), case["name"]
        assert encoded == case["canonical"].encode(), case["name"]
        digest = hashlib.sha256(encoded).hexdigest()
        assert digest == case["sha256"] and "test:" + digest == case["identity"]
    print(f"Python passed {len(cases)} identity vectors")


if __name__ == "__main__":
    verify()
