"""Bounded work reservation and atomic in-memory publication for OBS-001."""

from dataclasses import dataclass
from hashlib import sha256
from threading import Event

from . import _authority as science

MAX_AUTHORITY_BYTES = 65536
MAX_ARTIFACT_BYTES = 4194304
ARITHMETIC_BITS = 256
INCOMPLETE = "ALG05_INCOMPLETE_BUDGET"
FINISH_WORK = 4
# Fixed allowance for all supported schema slots, including empty ones.
REGISTRY_SNAPSHOT_WORK = 8 + 32 * (12 + 8 * 4) + 32 * 16 + 16 * (10 + 32 * 5)


def blocks(length):
    return (length + 63) // 64


@dataclass(frozen=True)
class Costs:
    traverse: int
    structure: int
    provenance: int
    normalization: int
    trusted_lookup: int
    trusted_comparison: int
    geometry: int
    recipe_plan: int
    ledger_plan: int


def phase_cost(length, rows, envelope):
    x, y = 2 * (rows + envelope) + 1, 2 * envelope + 1
    return Costs(
        64 + blocks(length),
        64 * rows + 32 * envelope + rows * y * y * (8 + 2 * envelope),
        2 + rows,
        blocks(length),
        2 * (1 + rows) + 2,
        18 + 27 * rows + 26,
        x * x * (12 + 2 * (rows + envelope)) + 8 * rows,
        64 + blocks(length) + 16 * rows + 4 * envelope,
        64 + 8 * x * x + 28 * rows,
    )


def wire_length(value):
    """Count canonical bytes without serializing the recipe or ledger."""
    if type(value) is str:
        length = 2
        for character in value:
            point = ord(character)
            if character in ('"', chr(92)) or point in (8, 9, 10, 12, 13):
                length += 2
            elif 32 <= point < 127:
                length += 1
            else:
                length += 6 if point <= 65535 else 12
        return length
    if value is None:
        return 4
    if type(value) is bool:
        return 4 if value else 5
    if type(value) is int:
        magnitude = abs(value)
        digits = 1
        while magnitude >= 10:
            digits += 1
            magnitude //= 10
        return digits + (value < 0)
    if type(value) in (tuple, list):
        return 2 + max(0, len(value) - 1) + sum(map(wire_length, value))
    if type(value) is dict:
        return (
            2
            + max(0, len(value) - 1)
            + sum(wire_length(key) + 1 + wire_length(item) for key, item in value.items())
        )
    raise TypeError("Unexpected canonical value")


class Stopped(Exception):
    def __init__(self, outcome, operation, allowed=None, required=None):
        super().__init__(outcome)
        self.outcome = outcome
        self.operation = operation
        self.allowed = allowed
        self.required = required


@dataclass(frozen=True, slots=True)
class WorkCharge:
    phase: str
    operation: str
    units: int
    reserved: bool


@dataclass(frozen=True, slots=True)
class OpportunityWork:
    spent: int
    released: int
    charges: tuple[WorkCharge, ...]


@dataclass(frozen=True, slots=True)
class OpportunityFailure:
    outcome: str
    phase: str
    operation: str
    work: OpportunityWork
    allowed: int | None = None
    required: int | None = None


@dataclass(frozen=True, slots=True)
class StagedOpportunity:
    """Provisional bytes for review or submission to a new publication attempt."""

    recipe: bytes
    ledger: bytes
    work: OpportunityWork


@dataclass(frozen=True, slots=True)
class PublishedOpportunity:
    """A single immutable result returned after independent publication replay."""

    recipe: bytes
    ledger: bytes
    registry_sha256: str
    recipe_sha256: str
    ledger_sha256: str
    work: OpportunityWork


class _Meter:
    def __init__(self, cap, chunk_size, cancel):
        self.cap = cap
        self.spent = 0
        self.phase = "evaluation"
        self.chunk_size = chunk_size
        self.events = []
        self.released = 0
        self.cancel = cancel

    def extent(self, name, allowed, required):
        if required > allowed:
            raise Stopped(INCOMPLETE, name, allowed, required)

    def reserve(self, operations):
        total = sum(units for _, units in operations)
        self.extent(operations[0][0], self.cap, self.spent + total)
        self.events.extend(WorkCharge(self.phase, name, cost, True) for name, cost in operations)
        return total

    def charge(self, name, units):
        self.consume(((name, units),))

    def consume(self, operations):
        self.spent += self.reserve(operations)
        self.events.extend(WorkCharge(self.phase, name, cost, False) for name, cost in operations)

    def emit(self, value, extent_name, operation, cap, *, separate_hash=False):
        length = wire_length(value)
        self.extent(extent_name, cap, length)
        units = blocks(length)
        charges = [(operation, units)]
        if separate_hash:
            charges.append(("recipe-hash", units))
        self.consume(charges)
        content = science.canonical(value)
        if len(content) != length:
            raise Stopped("SERIALIZATION_LENGTH_MISMATCH", operation)
        return content, sha256(content).digest()

    def stream(self, names, content, *, compare_to=None):
        blocks_required = blocks(len(content))
        operations = [(name, blocks_required) for name in names]
        reserved = self.reserve(operations)
        digest = sha256()
        matches = compare_to is None or len(compare_to) == len(content)
        offset = 0
        while offset < len(content) and not self.cancelled():
            end = min(len(content), offset + self.chunk_size)
            chunk = content[offset:end]
            digest.update(chunk)
            if compare_to is not None and matches:
                matches = chunk == compare_to[offset:end]
            offset = end
        consumed = blocks(offset)
        spent = consumed * len(names)
        self.spent += spent
        self.events.extend(WorkCharge(self.phase, name, consumed, False) for name in names)
        if offset < len(content):
            self.released += reserved - spent
            raise Stopped("INTERRUPTED", names[0])
        return digest.digest(), matches

    def cancelled(self):
        return self.cancel is not None and self.cancel.is_set()

    def require_active(self, operation):
        if self.cancelled():
            raise Stopped("INTERRUPTED", operation)

    def failure(self, stop):
        return OpportunityFailure(
            stop.outcome, self.phase, stop.operation, self.report(), stop.allowed, stop.required
        )

    def report(self):
        return OpportunityWork(self.spent, self.released, tuple(self.events))


def registry_read_charges(size):
    return (("registry-open", 2), ("registry-read", blocks(size + 1)))


def registry_decode_charges(size):
    return (("registry-parse", 64 + blocks(size)),)


def registry_canonical_charges(size):
    return (
        ("registry-canonicalization", 64 + 2 * blocks(size)),
        ("registry-canonical-compare", blocks(size)),
    )


def registry_work(size):
    return (
        2
        + sum(cost for _, cost in registry_read_charges(size))
        + blocks(size)
        + 1
        + sum(cost for _, cost in registry_decode_charges(size))
        + sum(cost for _, cost in registry_canonical_charges(size))
        + REGISTRY_SNAPSHOT_WORK
    )


def load_registry(witness, *, historical=False):
    operation = "registry-anchor"
    try:
        witness.charge(operation, 2)
        expected, size = (
            science.registry_anchor(historical=True) if historical else science.registry_anchor()
        )
        operation = "registry-read"
        witness.consume(registry_read_charges(size))
        raw = (
            science.read_registry(size, historical=True)
            if historical
            else science.read_registry(size)
        )
        witness.charge("registry-hash", blocks(size))
        actual = sha256(raw).hexdigest()
        operation = "registry-identity"
        witness.charge(operation, 1)
        if actual != expected:
            raise ValueError("REGISTRY_IDENTITY_MISMATCH")
        operation = "registry-parse"
        witness.consume(registry_decode_charges(size))
        contents = science.decode_registry(raw)
        operation = "registry-canonicalization"
        witness.consume(registry_canonical_charges(size))
        if science.canonical(contents) != raw:
            raise ValueError("REGISTRY_NONCANONICAL")
        operation = "registry-snapshot"
        witness.charge(operation, REGISTRY_SNAPSHOT_WORK)
        return science.registry_snapshot(contents, actual)
    except ValueError as error:
        raise Stopped(str(error), operation) from error


def _checked_bytes(meter, operation, value, limit):
    if type(value) is not bytes:
        raise Stopped("IMMUTABLE_BYTES_REQUIRED", operation)
    meter.extent(operation, limit, len(value))
    return value


def _meter(budget, chunk_size, cancel):
    meter = _Meter(budget, chunk_size, cancel)
    if (
        type(budget) is not int
        or budget < 0
        or type(chunk_size) is not int
        or not 1 <= chunk_size <= MAX_ARTIFACT_BYTES
        or cancel is not None
        and type(cancel) is not Event
    ):
        raise ValueError(
            "Expected a nonnegative budget, a bounded positive chunk size and an optional Event"
        )
    return meter


def _admit(meter, raw, registry):
    meter.require_active("authority")
    _checked_bytes(meter, "authority-extent", raw, MAX_AUTHORITY_BYTES)
    meter.charge("traversal", 64 + blocks(len(raw)))
    try:
        wire, rows, envelope = science.decode_authority(raw)
    except ValueError as error:
        raise Stopped(str(error), "traversal") from error

    costs = phase_cost(len(raw), rows, envelope)
    meter.charge("structure", costs.structure)
    meter.charge("provenance", costs.provenance)
    meter.charge("normalization", costs.normalization)
    meter.consume(
        (
            ("trusted-lookup", costs.trusted_lookup),
            ("trusted-comparison", costs.trusted_comparison),
        )
    )
    try:
        authority = science.admit_fixture_authority(wire, registry)
    except ValueError as error:
        raise Stopped(str(error), "provenance") from error
    return authority, costs


def _recipe(meter, authority, costs):
    meter.charge("recipe-plan", costs.recipe_plan)
    return meter.emit(
        science.recipe_from_authority(authority),
        "recipe-extent",
        "recipe-serialization",
        MAX_ARTIFACT_BYTES,
        separate_hash=True,
    )


def _ledger(meter, authority, costs, recipe_digest):
    meter.charge("geometry", costs.geometry)
    meter.charge("ledger-plan", costs.ledger_plan)
    return meter.emit(
        science.ledger_from_authority(authority, recipe_digest),
        "ledger-extent",
        "encoding",
        MAX_ARTIFACT_BYTES,
    )


def _start(meter, authority, *, historical=False):
    meter.require_active("registry-anchor")
    if type(historical) is not bool:
        raise Stopped("INVALID_SYNTHETIC_PROFILE", "registry-anchor")
    _checked_bytes(meter, "authority-extent", authority, MAX_AUTHORITY_BYTES)
    registry = load_registry(meter, historical=True) if historical else load_registry(meter)
    evaluation, costs = _admit(meter, authority, registry)
    recipe, recipe_digest = _recipe(meter, evaluation, costs)
    ledger, ledger_digest = _ledger(meter, evaluation, costs, recipe_digest)
    return registry, recipe, recipe_digest, ledger, ledger_digest


def stage_opportunity(
    authority: bytes, *, budget: int, cancel: Event | None = None, historical: bool = False
) -> StagedOpportunity | OpportunityFailure:
    """Derive provisional artifacts using the default or compiled AGG-003 pins."""
    meter = _meter(budget, 64, cancel)
    try:
        _, recipe, _, ledger, _ = _start(meter, authority, historical=historical)
        meter.require_active("stage-result")
        meter.charge("stage-result", FINISH_WORK)
    except Stopped as stopped:
        return meter.failure(stopped)
    return StagedOpportunity(recipe, ledger, meter.report())


def publish_opportunity(
    authority: bytes,
    *,
    staged_ledger: bytes,
    submitted_recipe: bytes,
    submitted_ledger: bytes,
    budget: int,
    replay_authority: bytes | None = None,
    chunk_size: int = 64,
    cancel: Event | None = None,
    historical: bool = False,
) -> PublishedOpportunity | OpportunityFailure:
    """Verify one publication attempt and return both artifacts together on completion.

    Expected bytes and digests come from independently admitted evaluation and replay.
    Staged and submitted bytes are inputs to verification. They carry no authority.
    """
    meter = _meter(budget, chunk_size, cancel)
    replay_source = authority if replay_authority is None else replay_authority
    try:
        registry, _, pinned_recipe, evaluation_ledger, pinned_ledger = _start(
            meter, authority, historical=historical
        )
        meter.phase = "publication"
        _checked_bytes(meter, "staged-extent", staged_ledger, MAX_ARTIFACT_BYTES)
        _checked_bytes(meter, "submitted-recipe-extent", submitted_recipe, MAX_ARTIFACT_BYTES)
        _checked_bytes(meter, "submitted-extent", submitted_ledger, MAX_ARTIFACT_BYTES)
        if len(staged_ledger) != len(evaluation_ledger):
            raise Stopped("RECEIPT_MISMATCH", "staged-length")
        replay, costs = _admit(meter, replay_source, registry)
        staged_digest, _ = meter.stream(("staged-read", "staged-integrity"), staged_ledger)
        if staged_digest != pinned_ledger:
            raise Stopped("RECEIPT_MISMATCH", "staged-integrity")
        recipe, recipe_digest = _recipe(meter, replay, costs)
        if recipe_digest != pinned_recipe:
            raise Stopped("RECIPE_MISMATCH", "recipe-hash")
        ledger, ledger_digest = _ledger(meter, replay, costs, recipe_digest)
        if ledger_digest != pinned_ledger:
            raise Stopped("REPLAY_MISMATCH", "encoding")
        for operation, submitted, expected, pin in (
            ("submitted-recipe-read", submitted_recipe, recipe, recipe_digest),
            ("submitted-read", submitted_ledger, ledger, ledger_digest),
        ):
            digest, matches = meter.stream((operation,), submitted, compare_to=expected)
            if digest != pin or not matches:
                raise Stopped("SUBMISSION_MISMATCH", operation)

        meter.require_active("publication-result")
        meter.charge("publication-result", FINISH_WORK)
    except Stopped as stopped:
        return meter.failure(stopped)
    return PublishedOpportunity(
        recipe, ledger, registry.sha256, recipe_digest.hex(), ledger_digest.hex(), meter.report()
    )
