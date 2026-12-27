"""Deterministic evaluation and publication reservations under ALG04-WORK-2."""

from collections.abc import Iterable
from dataclasses import dataclass
from hashlib import sha256

INPUT_MAX = 262144
EVIDENCE_MAX = 4194304
WIDTH = 2048
CHUNK = 65536


def blocks(length: int) -> int:
    return (length + 63) // 64


@dataclass(frozen=True, slots=True)
class Budget:
    """Finite caps for one offline attempt."""

    work_units: int = 2 * 69952 + 4 * blocks(EVIDENCE_MAX)
    arithmetic_bits: int = WIDTH
    input_bytes: int = INPUT_MAX
    evidence_bytes: int = EVIDENCE_MAX

    def __post_init__(self):
        for value, cap in (
            (self.work_units, 2**63 - 1),
            (self.arithmetic_bits, 2**63 - 1),
            (self.input_bytes, INPUT_MAX),
            (self.evidence_bytes, EVIDENCE_MAX),
        ):
            if type(value) is not int or not 0 <= value <= cap:
                raise ValueError("Invalid finite ALG-04 budget")


class Incomplete(RuntimeError):
    """The attempt stopped before releasing a completed ledger."""

    code = "ALG04_INCOMPLETE_BUDGET"

    def __init__(self, phase, operation, allowed, required, spent, released):
        super().__init__(f"{self.code} during {phase} {operation}")
        self.phase = phase
        self.operation = operation
        self.allowed = allowed
        self.required = required
        self.spent = spent
        self.released = released


@dataclass(frozen=True, slots=True)
class Charge:
    phase: str
    operation: str
    units: int
    bytes: int


@dataclass(frozen=True, slots=True)
class Execution:
    budget: Budget
    spent: int
    charges: tuple[Charge, ...]
    policy: str = "ALG04-WORK-2"


class Meter:
    def __init__(self, budget: Budget):
        self.budget = budget
        self.phase = "evaluation"
        self.spent = 0
        self.held = 0
        self.charges = []

    def check(self, operation: str, required: int, allowed: int):
        if required > allowed:
            released = self.held
            self.held = 0
            raise Incomplete(self.phase, operation, allowed, required, self.spent, released)

    def reserve(self, operation: str, units: int):
        assert self.held == 0
        self.check(operation, self.spent + units, self.budget.work_units)
        self.held = units

    def consume(self, units: int):
        assert 0 <= units <= self.held
        self.held -= units
        self.spent += units

    def charge(self, operation: str, units: int, length: int = 0):
        self.reserve(operation, units)
        self.consume(units)
        self.charges.append(Charge(self.phase, operation, units, length))

    def stream(self, operation: str, length: int, chunks: Iterable, *, collect=False, compare=None):
        units = blocks(length)
        self.reserve(operation, units)
        offset = 0
        hasher = sha256()
        output = bytearray() if collect else None
        equal = compare is None or len(compare) == length
        try:
            for chunk in chunks:
                end = offset + len(chunk)
                if end > length:
                    raise ValueError("Stream exceeds its reserved extent")
                self.consume(blocks(end) - blocks(offset))
                hasher.update(chunk)
                if output is not None:
                    output.extend(chunk)
                if compare is not None and chunk != compare[offset:end]:
                    equal = False
                offset = end
            if offset != length:
                raise ValueError("Stream ended before its reserved extent")
        finally:
            self.held = 0
        self.charges.append(Charge(self.phase, operation, units, length))
        return hasher.hexdigest(), bytes(output) if output is not None else None, equal

    def execution(self) -> Execution:
        return Execution(self.budget, self.spent, tuple(self.charges))


def slices(data: bytes):
    view = memoryview(data)
    for offset in range(0, len(view), CHUNK):
        yield view[offset : offset + CHUNK]
