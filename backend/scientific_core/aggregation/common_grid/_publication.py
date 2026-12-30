"""Evaluate and replay registered synthetic common-grid summaries."""

from dataclasses import dataclass
from hashlib import sha256
from threading import Event

from ._authority import (
    BASE,
    HISTORICAL_CONTEXT_PREFIX,
    HISTORICAL_OBS_PIN,
    HISTORICAL_REGISTRY_DIGEST,
    METHODS,
    OBS_PIN,
    REGISTRY_DIGEST,
    check_streams,
    checked_child,
    load_registry,
    preflight,
)
from ._science import admit_scope, scientific_join
from ._work import (
    MAX_ATTEMPT,
    MAX_STREAM,
    AggregationFailure,
    Meter,
    PublishedAggregation,
    Stop,
    blocks,
    digest,
    emit,
    require,
)

RoleStreams = tuple[tuple[str, bytes], ...]
AuthorityStreams = tuple[tuple[str, RoleStreams], ...]


@dataclass(frozen=True, slots=True)
class StagedAggregation:
    """Provisional paired artifacts derived during evaluation."""

    recipe: bytes
    ledger: bytes


def derive(meter, context, slots):
    streams = preflight(meter, context, slots)
    historical = context.startswith(HISTORICAL_CONTEXT_PREFIX)
    registry = load_registry(meter, historical=True) if historical else load_registry(meter)
    meter.charge("trusted-scenario-lookup", 16)
    require(context in registry["scenarios"], "UNVERIFIABLE_CONTEXT")
    scenario = registry["scenarios"][context]
    references = scenario["roles"]
    require(type(references) is dict and 1 <= len(references) <= 17, "INVALID_REGISTRY_ROLE_SET")
    meter.charge("resolve-registered-role-pins", 24 + 8 * len(references))
    pins = registry["role_pins"]
    require(
        all(type(index) is int and 0 <= index < len(pins) for index in references.values()),
        "INVALID_REGISTRY_ROLE_PIN",
    )
    roles = {role: pins[index] for role, index in references.items()}
    check_streams(meter, streams, roles)
    joined = {
        role: (
            checked_child(meter, role, streams[role], roles[role], historical=True)
            if historical
            else checked_child(meter, role, streams[role], roles[role])
        )
        for role in sorted(roles)
    }
    meter.charge("optional-map-normalization", 16)
    scope = {**scenario["scope"], "owner_links": scenario["scope"].get("owner_links", {})}
    admitted = admit_scope(meter, scope, joined)
    meter.charge("recipe-projection-and-plan", 192 + 64 * len(roles))
    recipe, identity = emit(
        meter,
        "recipe",
        {
            "format": "SANYAM-HX/AGG002/recipe-v1",
            "codec": "AGG002-ASCII-JSON-1",
            "method": "AGG002-RUNTIME-SYNTHETIC-1",
            "accounting": "AGG002-WORK-1",
            "context": context,
            "source_git": BASE,
            "registry_sha256": HISTORICAL_REGISTRY_DIGEST if historical else REGISTRY_DIGEST,
            "obs_registry_sha256": HISTORICAL_OBS_PIN if historical else OBS_PIN,
            "upstream_methods": METHODS,
            "scope": scope,
            "roles": roles,
        },
    )
    ledger, ledger_hash = emit(
        meter, "ledger", scientific_join(meter, scope, joined, identity, admitted)
    )
    return recipe, ledger, ledger_hash


def compare(meter, name, given, expected, expected_digest, chunk, *, staged=False):
    require(type(given) is bytes and len(given) <= MAX_STREAM, "INVALID_SUBMISSION_EXTENT")
    require(len(given) == len(expected), "STAGE_MISMATCH" if staged else "SUBMISSION_MISMATCH")
    stream_operations = 2 if staged else 4
    reserved_blocks = blocks(len(given))
    meter.charge(name, stream_operations * reserved_blocks + 1)
    hashed = sha256()
    matches = True
    for offset in range(0, len(given), chunk):
        meter.require_active(
            name, release=stream_operations * (reserved_blocks - blocks(offset)) + 1
        )
        data = given[offset : offset + chunk]
        hashed.update(data)
        if not staged:
            matches &= data == expected[offset : offset + len(data)]
    meter.require_active(name, release=1)
    require(
        hashed.hexdigest() == expected_digest and matches,
        "STAGE_MISMATCH" if staged else "SUBMISSION_MISMATCH",
    )


def stage_aggregation(
    context: str, slots: AuthorityStreams, *, limit: int = MAX_ATTEMPT, cancel: Event | None = None
) -> StagedAggregation | AggregationFailure:
    """Derive a proposed scientific recipe and ledger from a registered authority."""
    meter = Meter(limit, cancel)
    try:
        recipe, ledger, _ = derive(meter, context, slots)
        meter.require_active("staged-pair")
        return StagedAggregation(recipe, ledger)
    except Stop as exc:
        return meter.diagnostic(exc)


def publish_aggregation(
    context: str,
    slots: AuthorityStreams,
    *,
    staged_ledger: bytes,
    submitted_recipe: bytes,
    submitted_ledger: bytes,
    limit: int = MAX_ATTEMPT,
    chunk: int = 64,
    replay_context: str | None = None,
    replay_slots: AuthorityStreams | None = None,
    cancel: Event | None = None,
) -> PublishedAggregation | AggregationFailure:
    """Re-evaluate and replay authority, returning one verified immutable artifact pair."""
    meter = Meter(limit, cancel)
    try:
        meter.charge("publication-options", 8)
        require(type(chunk) is int and 1 <= chunk <= MAX_STREAM, "INVALID_CHUNK_SIZE")
        for content in (staged_ledger, submitted_recipe, submitted_ledger):
            require(
                type(content) is bytes and len(content) <= MAX_STREAM, "INVALID_SUBMISSION_EXTENT"
            )
        original_recipe, original_ledger, receipt = derive(meter, context, slots)
        meter.phase = "replay"
        compare(
            meter,
            "staged-read-hash-check",
            staged_ledger,
            original_ledger,
            receipt,
            chunk,
            staged=True,
        )
        recipe, ledger, expected_ledger = derive(
            meter,
            context if replay_context is None else replay_context,
            slots if replay_slots is None else replay_slots,
        )
        meter.charge("phase-artifact-link", blocks(len(original_recipe)) + blocks(len(recipe)) + 1)
        require(
            recipe == original_recipe and expected_ledger == receipt, "REPLAY_AUTHORITY_MISMATCH"
        )
        meter.phase = "publication"
        meter.charge("recipe-comparison-identity", blocks(len(recipe)))
        compare(meter, "submitted-recipe-stream", submitted_recipe, recipe, digest(recipe), chunk)
        compare(meter, "submitted-ledger-stream", submitted_ledger, ledger, expected_ledger, chunk)
        meter.charge("atomic-pair-construction", 4)
        return PublishedAggregation(recipe, ledger, meter.spent, tuple(meter.charges))
    except Stop as exc:
        return meter.diagnostic(exc)
