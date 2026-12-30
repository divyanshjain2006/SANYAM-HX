"""Deterministic reservations, bounded byte streams, and attempt diagnostics."""

from dataclasses import dataclass
from hashlib import sha256
from threading import Event

from ..common_grid._work import blocks, wire, wire_length

MAX_WORK = 20_000_000
MAX_ARTIFACT = 1_048_576
MAX_CHUNK = 4096


class Stopped(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise Stopped(reason)


@dataclass(frozen=True, slots=True)
class WorkRecord:
    phase: str
    operation: str
    reserved: int
    consumed: int
    released: int


@dataclass(frozen=True, slots=True)
class Work:
    spent: int
    released: int
    records: tuple[WorkRecord, ...]


@dataclass(frozen=True, slots=True)
class IncompleteHistory:
    outcome: str
    phase: str
    operation: str
    limit: int
    required: int | None
    work: Work


class Meter:
    def __init__(self, limit, cancel):
        if type(limit) is not int or not 0 <= limit <= MAX_WORK:
            raise ValueError("Invalid historical work limit")
        if cancel is not None and type(cancel) is not Event:
            raise TypeError("Expected a threading.Event")
        self.limit = limit
        self.cancel = cancel
        self.phase = "evaluation"
        self.operation = "options"
        self.spent = 0
        self.released = 0
        self.held = None
        self.required = None
        self.records = []

    def active(self, operation):
        self.operation = operation
        if self.cancel is not None and self.cancel.is_set():
            raise Stopped("INTERRUPTED")

    def hold(self, operation, units):
        self.active(operation)
        assert self.held is None and type(units) is int and units >= 0
        self.required = self.spent + units
        require(self.required <= self.limit, "INCOMPLETE_BUDGET")
        self.required = None
        self.held = (operation, units, self.spent)

    def consume(self, units):
        assert self.held is not None and 0 <= units <= self.remaining()
        self.spent += units

    def remaining(self):
        _, reserved, start = self.held
        return reserved - (self.spent - start)

    def settle(self):
        operation, reserved, _ = self.held
        release = self.remaining()
        self.records.append(
            WorkRecord(self.phase, operation, reserved, reserved - release, release)
        )
        self.released += release
        self.held = None

    def charge(self, operation, units):
        self.hold(operation, units)
        self.consume(units)
        self.settle()

    def report(self):
        assert self.held is None
        return Work(self.spent, self.released, tuple(self.records))

    def diagnostic(self, error):
        if self.held is not None:
            self.settle()
        return IncompleteHistory(
            str(error), self.phase, self.operation, self.limit, self.required, self.report()
        )


def bounded_artifact(raw):
    return type(raw) is bytes and len(raw) <= MAX_ARTIFACT


def emit(meter, name, value, planning):
    meter.charge(name + "-length-plan", planning)
    length = wire_length(value)
    require(length <= MAX_ARTIFACT, "OUTPUT_EXTENT")
    meter.charge(name + "-encode-hash", 2 * blocks(length))
    content = wire(value)
    require(len(content) == length, "ENCODING_EXTENT_MISMATCH")
    return content, sha256(content).hexdigest()


def verify_stream(meter, operation, supplied, expected, digest, chunk, error, *, compare=True):
    """One reserved pass for each submitted stream, including comparison."""
    meter.active(operation)
    require(bounded_artifact(supplied) and len(supplied) == len(expected), error)
    hashed = digest is not None
    units = 1 + 2 * compare + hashed
    meter.hold(operation, units * blocks(len(supplied)) + 1)
    hasher = sha256() if hashed else None
    matches = True
    for offset in range(0, len(supplied), chunk):
        meter.active(operation)
        end = min(len(supplied), offset + chunk)
        meter.consume(units * (blocks(end) - blocks(offset)))
        piece = supplied[offset:end]
        if compare:
            matches = (piece == expected[offset:end]) and matches
        if hasher is not None:
            hasher.update(piece)
    meter.active(operation)  # Includes the handoff after the final byte.
    meter.consume(1)
    meter.settle()
    require(matches and (hasher is None or hasher.hexdigest() == digest), error)
