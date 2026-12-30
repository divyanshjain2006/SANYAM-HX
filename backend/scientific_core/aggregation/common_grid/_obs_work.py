"""Validate receipts against the pinned OBS-001 accounting plan."""

from ...observation_opportunity import OpportunityFailure, OpportunityWork, StagedOpportunity
from ...observation_opportunity import _publication as obs
from ...observation_opportunity import _authority as obs_authority
from ._work import require

MISMATCH = "UPSTREAM_WORK_MISMATCH"
# Every admitted OBS authority in the protected AGG-002 role registry has this shape.
ROWS, ENVELOPES = 4, 2

# The registry file is the only fallible external input to the pinned child call.
REGISTRY_FAILURES = {
    "REGISTRY_FILE_INVALID": "registry-read",
    "REGISTRY_EXTENT_MISMATCH": "registry-read",
    "REGISTRY_UNAVAILABLE": "registry-read",
    "REGISTRY_IDENTITY_MISMATCH": "registry-identity",
}


def work_plan(streams, *, stage, historical=False, rows=ROWS, envelopes=ENVELOPES):
    """Describe the stages and interruptible reads of the fixed child call."""
    costs = obs.phase_cost(streams["authority"]["bytes"], rows, envelopes)
    recipe_blocks = obs.blocks(streams["recipe"]["bytes"])
    ledger_blocks = obs.blocks(streams["ledger"]["bytes"])
    registry_size = (
        obs_authority.HISTORICAL_REGISTRY_SIZE
        if historical
        else obs_authority.TRUSTED_REGISTRY_SIZE
    )
    phase = "evaluation"
    trace, stops = [], {}

    def checkpoint(operation):
        stops[phase, operation] = (len(trace), ())

    def batch(*operations, stream=False):
        held = tuple(obs.WorkCharge(phase, name, units, True) for name, units in operations)
        if stream:
            stops[phase, operations[0][0]] = (len(trace), held)
        trace.extend(held)
        trace.extend(obs.WorkCharge(phase, name, units, False) for name, units in operations)

    def admit():
        checkpoint("authority")
        batch(("traversal", costs.traverse))
        batch(("structure", costs.structure))
        batch(("provenance", costs.provenance))
        batch(("normalization", costs.normalization))
        batch(
            ("trusted-lookup", costs.trusted_lookup),
            ("trusted-comparison", costs.trusted_comparison),
        )

    def artifacts():
        batch(("recipe-plan", costs.recipe_plan))
        batch(("recipe-serialization", recipe_blocks), ("recipe-hash", recipe_blocks))
        batch(("geometry", costs.geometry))
        batch(("ledger-plan", costs.ledger_plan))
        batch(("encoding", ledger_blocks))

    checkpoint("registry-anchor")
    batch(("registry-anchor", 2))
    batch(*obs.registry_read_charges(registry_size))
    failures = {"registry-read": len(trace)}
    batch(("registry-hash", obs.blocks(registry_size)))
    batch(("registry-identity", 1))
    failures["registry-identity"] = len(trace)
    batch(*obs.registry_decode_charges(registry_size))
    batch(*obs.registry_canonical_charges(registry_size))
    batch(("registry-snapshot", obs.REGISTRY_SNAPSHOT_WORK))
    admit()
    artifacts()
    if stage:
        terminal = "stage-result"
    else:
        phase = "publication"
        admit()
        batch(("staged-read", ledger_blocks), ("staged-integrity", ledger_blocks), stream=True)
        artifacts()
        batch(("submitted-recipe-read", recipe_blocks), stream=True)
        batch(("submitted-read", ledger_blocks), stream=True)
        terminal = "publication-result"
    checkpoint(terminal)
    batch((terminal, obs.FINISH_WORK))
    return tuple(trace), stops, failures


def verify_work(
    result, ceiling, streams, completed_type, *, historical=False, rows=ROWS, envelopes=ENVELOPES
):
    """Return verified work and whether an actual OBS interruption point was reached."""
    require(type(result) in (OpportunityFailure, completed_type), MISMATCH)
    work = result.work
    require(
        type(work) is OpportunityWork
        and type(work.spent) is int
        and type(work.released) is int
        and type(work.charges) is tuple,
        MISMATCH,
    )
    expected, stops, failures = work_plan(
        streams,
        stage=completed_type is StagedOpportunity,
        historical=historical,
        rows=rows,
        envelopes=envelopes,
    )
    require(
        len(work.charges) <= len(expected)
        and sum(event.units for event in expected if event.reserved) == ceiling,
        MISMATCH,
    )
    for event in work.charges:
        require(
            type(event) is obs.WorkCharge
            and type(event.phase) is str
            and type(event.operation) is str
            and type(event.units) is int
            and type(event.reserved) is bool,
            MISMATCH,
        )

    released = 0
    failed = type(result) is OpportunityFailure
    if failed:
        require(
            type(result.outcome) is str
            and type(result.phase) is str
            and type(result.operation) is str
            and result.allowed is None
            and result.required is None,
            MISMATCH,
        )
    interrupted = failed and result.outcome == "INTERRUPTED"
    if interrupted:
        require((result.phase, result.operation) in stops, MISMATCH)
        end, held = stops[result.phase, result.operation]
        expected = expected[:end]
        if held:
            require(len(work.charges) == end + 2 * len(held), MISMATCH)
            count = work.charges[end + len(held)].units
            # OBS reads one 64-byte block per chunk and stops at a common block
            # count for all operations in the read batch.
            require(0 <= count < held[0].units, MISMATCH)
            consumed = tuple(
                obs.WorkCharge(event.phase, event.operation, count, False) for event in held
            )
            expected += held + consumed
            released = sum(event.units - count for event in held)
    elif failed:
        operation = REGISTRY_FAILURES.get(result.outcome)
        require(
            result.phase == "evaluation"
            and operation is not None
            and result.operation == operation,
            MISMATCH,
        )
        expected = expected[: failures[operation]]

    spent = sum(event.units for event in expected if not event.reserved)
    require(
        work.charges == expected
        and work.spent == spent
        and work.released == released
        and 0 <= spent + released <= ceiling,
        MISMATCH,
    )
    return spent, interrupted
