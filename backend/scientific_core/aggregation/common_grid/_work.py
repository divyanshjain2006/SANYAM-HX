"""Deterministic work reservations and canonical artifact encoding."""

from dataclasses import dataclass
from hashlib import sha256
import json
from threading import Event

MAX_ATTEMPT = 8_000_000
MAX_STREAM = 131_072
MAX_AUTHORITY = 65_536
MAX_INPUT = 524_288
WIDTH = 1024


def wire(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")


def blocks(length):
    return (length + 63) // 64


def digest(content):
    return sha256(content).hexdigest()


class Stop(Exception):
    pass


def require(ok, reason):
    if not ok:
        raise Stop(reason)


@dataclass(frozen=True)
class PublishedAggregation:
    recipe: bytes
    ledger: bytes
    work: int
    charges: tuple[tuple[str, str, int], ...]


@dataclass(frozen=True)
class AggregationFailure:
    outcome: str
    phase: str
    operation: str
    spent: int
    required: int | None
    limit: int
    charges: tuple[tuple[str, str, int], ...]
    released: int


class Meter:
    def __init__(self, limit: int, cancel: Event | None = None):
        if type(limit) is not int or not 0 <= limit <= MAX_ATTEMPT:
            raise ValueError("Invalid finite witness work limit")
        if cancel is not None and type(cancel) is not Event:
            raise TypeError("Expected a threading.Event cancellation token")
        self.cancel = cancel
        self.released = 0
        self.limit = limit
        self.spent = 0
        self.phase = "evaluation"
        self.op = "admission"
        self.required = None
        self.charges = []

    def require_active(self, op: str, *, release: int = 0) -> None:
        self.op = op
        if self.cancel is not None and self.cancel.is_set():
            self.interrupt(op, release=release)

    def interrupt(self, op: str, *, release: int) -> None:
        self.op = op
        self.spent -= release
        self.released += release
        raise Stop("INTERRUPTED")

    def charge(self, op: str, units: int) -> None:
        self.require_active(op)
        self.required = self.spent + units
        require(self.required <= self.limit, "INCOMPLETE_BUDGET")
        self.charges.append((self.phase, op, units))
        self.spent = self.required
        self.required = None

    def diagnostic(self, exc):
        return AggregationFailure(
            str(exc),
            self.phase,
            self.op,
            self.spent,
            self.required,
            self.limit,
            tuple(self.charges),
            self.released,
        )


def wire_length(value):
    if type(value) is dict:
        return (
            2
            + max(0, len(value) - 1)
            + sum(wire_length(k) + 1 + wire_length(v) for k, v in value.items())
        )
    if type(value) is list:
        return 2 + max(0, len(value) - 1) + sum(map(wire_length, value))
    if type(value) is str:
        require(all(32 <= ord(c) < 127 for c in value), "NON_CANONICAL_TEXT")
        return 2 + len(value) + value.count('"') + value.count(chr(92))
    if value is None:
        return 4
    if type(value) is bool:
        return 4 if value else 5
    if type(value) is int:
        return len(str(value))
    raise Stop("NON_CANONICAL_TYPE")


def emit(meter, which, value):
    # Plan work is charged by the caller before walking the bounded canonical object.
    n = wire_length(value)
    require(n <= MAX_STREAM, "OUTPUT_EXTENT_LIMIT")
    meter.charge(which + "-encode", blocks(n))
    raw = wire(value)
    require(len(raw) == n, "ENCODING_LENGTH_MISMATCH")
    meter.charge(which + "-hash", blocks(n))
    return raw, digest(raw)
