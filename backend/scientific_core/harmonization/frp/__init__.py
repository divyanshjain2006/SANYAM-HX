"""Controlled offline ALG-04 measurement allocation and comparison."""

from dataclasses import dataclass
from hashlib import sha256
from threading import Lock

from . import _authority, _codec, _science
from ._work import Budget, Execution, Incomplete, Meter, WIDTH, blocks, slices

__all__ = ["Budget", "Evaluation", "Execution", "Incomplete", "Publication", "evaluate"]
_DEFAULT_BUDGET = Budget()
_TAGS = (
    "SANYAM-HX/ALG04/recipe",
    1,
    "ALG04-ASCII-JSON-1",
    "ALG04_SYNTHETIC_RECT_V1",
    "ALG04-RUNTIME-F1",
)


@dataclass(frozen=True, slots=True)
class Publication:
    ledger: bytes
    recipe_sha256: str
    execution: Execution


def _admit(raw: bytes, association: tuple[bytes, ...], meter: Meter):
    length = len(raw) + sum(map(len, association))
    meter.check("authority-extent", length, meter.budget.input_bytes)
    meter.check("arithmetic", WIDTH, meter.budget.arithmetic_bits)
    meter.charge("traversal", 64 + blocks(length), length)
    untyped = _codec.parse(raw)
    meter.charge("structure", _authority.structural_cost(untyped))
    _authority.check_shapes(untyped)
    authority = _codec.materialize(untyped)
    owners, components = _authority.normalize(authority)
    return authority, owners, components


def _ledger(admitted, association):
    authority, owners, components = admitted
    if len(association) != (0 if authority["association"] is None else 2):
        raise ValueError("Association bytes must match the declared roles")
    for role, artifact in zip(("input", "output")[: len(association)], association, strict=True):
        if sha256(artifact).hexdigest() != authority["association"][f"{role}_sha256"]:
            raise ValueError("Association artifact digest mismatch")
    preimage = [*_TAGS, authority]
    hasher = sha256()
    for chunk in _codec.tokens(preimage):
        hasher.update(chunk)
    recipe = hasher.hexdigest()
    return recipe, _science.ledger(authority, owners, components, recipe)


def _encode_ledger(ledger, meter):
    length = _codec.size(ledger)
    meter.check("expected-evidence", length, meter.budget.evidence_bytes)
    digest, data, _ = meter.stream("encoding", length, _codec.tokens(ledger), collect=True)
    return digest, data


def _extents(meter, staged, submitted, recorded_length):
    meter.check("submitted-evidence", len(submitted), meter.budget.evidence_bytes)
    meter.check("receipt-evidence", len(staged), meter.budget.evidence_bytes)
    if len(staged) != recorded_length:
        raise ValueError("RECEIPT_MISMATCH")


def _receipt(meter, staged, digest):
    observed, _, _ = meter.stream("receipt-read", len(staged), slices(staged))
    if observed != digest:
        raise ValueError("RECEIPT_MISMATCH")


def _compare(meter, submitted, expected, expected_digest):
    observed, _, equal = meter.stream(
        "submitted-read", len(submitted), slices(submitted), compare=memoryview(expected)
    )
    if not equal or observed != expected_digest:
        raise ValueError("SUBMISSION_MISMATCH")


class Evaluation:
    """An in-process single-use evaluator with an immutable input snapshot."""

    __slots__ = (
        "__raw",
        "__association",
        "__meter",
        "__candidate",
        "__digest",
        "__recipe",
        "__lock",
        "__used",
    )

    def __init__(self, authority: bytes, budget: Budget, association: tuple[bytes, ...]):
        if type(authority) is not bytes or type(budget) is not Budget:
            raise TypeError("Expected immutable authority bytes and an ALG-04 budget")
        if (
            type(association) is not tuple
            or len(association) not in (0, 2)
            or any(type(blob) is not bytes for blob in association)
        ):
            raise TypeError("Expected immutable association input and output bytes")
        self.__raw = authority
        self.__association = association
        self.__meter = Meter(budget)
        admitted = _admit(authority, association, self.__meter)
        self.__recipe, ledger = _ledger(admitted, association)
        self.__digest, self.__candidate = _encode_ledger(ledger, self.__meter)
        self.__lock = Lock()
        self.__used = False

    @property
    def candidate(self) -> bytes:
        """Evaluated transport bytes pending scientific publication."""
        return self.__candidate

    def publish(self, submitted: bytes, *, staged: bytes | None = None) -> Publication:
        """Use the receipt once and publish only after independent regeneration."""
        with self.__lock:
            if self.__used:
                raise ValueError("ALG-04 evaluation receipt already consumed")
            self.__used = True
        if type(submitted) is not bytes or (staged is not None and type(staged) is not bytes):
            raise TypeError("Submitted and staged evidence must be immutable bytes")
        if staged is None:
            staged = self.__candidate
        meter = self.__meter
        meter.phase = "publication"
        _extents(meter, staged, submitted, len(self.__candidate))

        # Reprice and rebuild from the immutable authority. Receipt read precedes
        # regenerated encoding, and submitted bytes have their own reservation.
        admitted = _admit(self.__raw, self.__association, meter)
        _receipt(meter, staged, self.__digest)
        recipe, ledger = _ledger(admitted, self.__association)
        regenerated, expected = _encode_ledger(ledger, meter)
        if regenerated != self.__digest or recipe != self.__recipe:
            raise ValueError("RECEIPT_MISMATCH")
        _compare(meter, submitted, expected, regenerated)
        return Publication(expected, recipe, meter.execution())

    def __reduce__(self):
        raise TypeError("ALG-04 evaluation receipts are in-process only")


def evaluate(
    authority: bytes, budget: Budget = _DEFAULT_BUDGET, *, association: tuple[bytes, ...] = ()
) -> Evaluation:
    """Evaluate a bounded synthetic authority without publishing its candidate."""
    return Evaluation(authority, budget, association)
