"""Offline synthetic AGG-003 historical sampled-activity entry points."""

from dataclasses import dataclass
from threading import Event

from ._authority import (
    BASE,
    REGISTRY_SHA256,
    UPSTREAM,
    Delivery,
    capture,
    indexed_deliveries,
    plain,
    verify_child,
)
from ._science import project, summarize
from ._work import (
    MAX_CHUNK,
    MAX_WORK,
    IncompleteHistory,
    Meter,
    Stopped,
    Work,
    bounded_artifact,
    emit,
    require,
    verify_stream,
)

__all__ = [
    "Delivery",
    "IncompleteHistory",
    "PublishedHistory",
    "StagedHistory",
    "publish_history",
    "stage_history",
]

METHOD = "AGG003-SYNTHETIC-EXACT-FULL-1"
ACCOUNTING = "AGG003-WORK-1"


@dataclass(frozen=True, slots=True)
class StagedHistory:
    recipe: bytes
    ledger: bytes
    work: Work


@dataclass(frozen=True, slots=True)
class PublishedHistory:
    recipe: bytes
    ledger: bytes
    work: Work


def missing(disposition, reasons=()):
    return {
        "disposition": disposition,
        "reasons": list(reasons),
        "areas_m2": None,
        "lower": None,
        "upper": None,
        "detections": None,
        "detected": None,
    }


def per_acquisition(meter, authority, slot, copies):
    base = {
        key: plain(slot[key])
        for key in ("acquisition", "window", "stratum", "source_pin", "availability")
    }
    if not copies:
        state = (
            "PLATFORM_UNAVAILABLE"
            if slot["availability"] == "PLATFORM_UNAVAILABLE"
            else "MISSING_EVIDENCE"
        )
        return {**base, **missing(state)}
    plan = authority.plans.get(slot["label"])
    reasons = set()
    if slot["availability"] == "PLATFORM_UNAVAILABLE":
        reasons.add("AVAILABILITY_CONFLICT")
    if len(copies) > 1:
        reasons.add("CONFLICTING_ACQUISITION_EVIDENCE")
    for row, sources, artifacts in copies.values():
        meter.charge("registered-acquisition-role-match", 256)
        if plan is None:
            reasons.add("NO_REGISTERED_RECEIPT_ROLE")
        elif row.context != plan["context"]:
            reasons.add("REGISTERED_CONTEXT_MISMATCH")
        elif sources != plan["sources"] or artifacts != plan["result"]:
            reasons.add("UPSTREAM_CONTENT_MISMATCH")
    if reasons:
        return {**base, **missing("EVIDENCE_REJECTED", sorted(reasons))}
    row, _, artifacts = next(iter(copies.values()))
    answer = verify_child(meter, row, plan)
    result = project(meter, answer, authority.frame, slot, artifacts)
    return {**base, **result, "upstream": artifacts}


def derive(meter, selection, deliveries):
    authority = capture(meter, selection)
    meter.charge("registered-roster-index", 16 * len(authority.frame["roster"]))
    roster = {slot["acquisition"]: slot for slot in authority.frame["roster"]}
    acquired = indexed_deliveries(meter, deliveries, roster)
    count = len(deliveries)
    sort_bound = count * max(1, (count - 1).bit_length())
    meter.charge(
        "canonical-acquisition-traversals",
        128 + 32 * len(roster) + 16 * len(acquired) + 4 * sort_bound,
    )
    visits = [
        per_acquisition(meter, authority, slot, acquired.get(key, {}))
        for key, slot in sorted(roster.items())
    ]
    scientific = summarize(meter, authority.frame, authority.periods, visits)
    meter.charge("recipe-and-ledger-input-projection", 256 + 48 * len(roster) + 32 * len(acquired))
    receipt_pins = [
        {"acquisition": list(visit["acquisition"]), "upstream": visit["upstream"]}
        for visit in visits
        if "upstream" in visit
    ]
    recipe_value = {
        "format": "SANYAM-HX/AGG003/recipe-v1",
        "method": METHOD,
        "accounting": ACCOUNTING,
        "codec": "AGG003-ASCII-FIXED-1",
        "registry_sha256": REGISTRY_SHA256,
        "source_git": BASE,
        "upstream_registry_sha256": UPSTREAM,
        "selection": selection,
        "periods": plain(authority.periods),
        "grid": plain(authority.frame["grid"]),
        "chart": plain(authority.frame["chart"]),
        "target_m": plain(authority.frame["target_m"]),
        "epoch_utc": authority.frame["epoch_utc"],
        "strata": plain(authority.frame["strata"]),
        "receipt_roles": receipt_pins,
        "deliveries": [
            {"acquisition": list(key), "content_sha256": sorted(copies)}
            for key, copies in sorted(acquired.items())
        ],
    }
    recipe, identity = emit(
        meter, "recipe", recipe_value, 128 + 96 * len(roster) + 16 * len(deliveries)
    )
    ledger, receipt = emit(
        meter,
        "ledger",
        {"format": "SANYAM-HX/AGG003/ledger-v1", "recipe_sha256": identity, **scientific},
        128 + 192 * len(roster),
    )
    return recipe, identity, ledger, receipt


def stage_history(
    selection: str,
    deliveries: tuple[Delivery, ...],
    *,
    limit: int = MAX_WORK,
    cancel: Event | None = None,
) -> StagedHistory | IncompleteHistory:
    """Stage evidence derived from immutable, registered synthetic roles."""
    meter = Meter(limit, cancel)
    try:
        recipe, _, ledger, _ = derive(meter, selection, deliveries)
        meter.charge("staged-pair-construction", 4)
        return StagedHistory(recipe, ledger, meter.report())
    except Stopped as error:
        return meter.diagnostic(error)


def publish_history(
    selection: str,
    deliveries: tuple[Delivery, ...],
    *,
    staged_ledger: bytes,
    submitted_recipe: bytes,
    submitted_ledger: bytes,
    replay_selection: str | None = None,
    replay_deliveries: tuple[Delivery, ...] | None = None,
    chunk_size: int = 64,
    limit: int = MAX_WORK,
    cancel: Event | None = None,
) -> PublishedHistory | IncompleteHistory:
    """Independently derive both phases and return an atomic paired publication."""
    meter = Meter(limit, cancel)
    try:
        meter.charge("publication-options", 16)
        require(type(chunk_size) is int and 1 <= chunk_size <= MAX_CHUNK, "INVALID_CHUNK_SIZE")
        require(
            all(map(bounded_artifact, (staged_ledger, submitted_recipe, submitted_ledger))),
            "INVALID_PUBLICATION_EXTENT",
        )
        original_recipe, _, original_ledger, receipt = derive(meter, selection, deliveries)
        meter.phase = "staged"
        verify_stream(
            meter,
            "staged-ledger-read",
            staged_ledger,
            original_ledger,
            receipt,
            chunk_size,
            "STAGE_MISMATCH",
            compare=False,
        )
        meter.phase = "replay"
        recipe, identity, ledger, ledger_digest = derive(
            meter,
            selection if replay_selection is None else replay_selection,
            deliveries if replay_deliveries is None else replay_deliveries,
        )
        verify_stream(
            meter,
            "replay-recipe",
            recipe,
            original_recipe,
            None,
            chunk_size,
            "REPLAY_AUTHORITY_MISMATCH",
        )
        verify_stream(
            meter,
            "replay-ledger",
            ledger,
            original_ledger,
            None,
            chunk_size,
            "REPLAY_AUTHORITY_MISMATCH",
        )
        meter.phase = "publication"
        verify_stream(
            meter,
            "submitted-recipe",
            submitted_recipe,
            recipe,
            identity,
            chunk_size,
            "SUBMISSION_MISMATCH",
        )
        verify_stream(
            meter,
            "submitted-ledger",
            submitted_ledger,
            ledger,
            ledger_digest,
            chunk_size,
            "SUBMISSION_MISMATCH",
        )
        meter.active("before-acceptance")
        meter.hold("atomic-pair-construction", 4)
        meter.active("atomic-pair-construction")
        meter.consume(4)
        meter.settle()
        return PublishedHistory(recipe, ledger, meter.report())
    except Stopped as error:
        return meter.diagnostic(error)
