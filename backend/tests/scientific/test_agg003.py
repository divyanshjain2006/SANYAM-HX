"""Acceptance checks for historical sampled activity and the seven protected roles."""

from dataclasses import replace
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import combinations_with_replacement
import json
from pathlib import Path
import random
from threading import Event

import pytest

from scientific_core.aggregation.common_grid import (
    AggregationFailure,
    PublishedAggregation,
    publish_aggregation,
    stage_aggregation,
)
from scientific_core.aggregation.historical import (
    Delivery,
    IncompleteHistory,
    PublishedHistory,
    StagedHistory,
    publish_history,
    stage_history,
)
from scientific_core.aggregation.historical import _authority, _science, _work
from scientific_core.observation_opportunity import OpportunityFailure, stage_opportunity
from scientific_core.observation_opportunity._authority import Authority
from scientific_core.observation_opportunity._geometry import area_ledger

pytestmark = pytest.mark.scientific
FIXTURES = Path(__file__).parent / "fixtures"
MATERIALS = json.loads((FIXTURES / "agg003_upstream.json").read_bytes())
CATALOG = json.loads(_authority.REGISTRY.read_bytes())
CHUNKS = (1, 17, 63, 64, 127)


def child_sources(record):
    return tuple(
        (role, tuple((name, value.encode("ascii")) for name, value in fields.items()))
        for role, fields in record.items()
    )


def role(label):
    slot = next(slot for slot in CATALOG["frame"]["roster"] if slot["label"] == label)
    context = "agg003-" + label
    inputs = MATERIALS[context]
    return Delivery(
        tuple(slot["acquisition"]),
        context,
        child_sources(inputs["sources"]),
        inputs["recipe"].encode("ascii"),
        inputs["ledger"].encode("ascii"),
        label,
    )


def target(selected, label):
    return next(row for row in selected["frame"]["roster"] if row["label"] == label)


def submit(staged, inputs, **options):
    return publish_history(
        "monthly",
        inputs,
        staged_ledger=options.pop("staged_ledger", staged.ledger),
        submitted_recipe=options.pop("submitted_recipe", staged.recipe),
        submitted_ledger=options.pop("submitted_ledger", staged.ledger),
        **options,
    )


@pytest.fixture(scope="module")
def deliveries():
    return tuple(role(label) for label in CATALOG["plans"])


@pytest.fixture(scope="module")
def monthly(deliveries):
    result = stage_history("monthly", deliveries)
    assert type(result) is StagedHistory
    return result


def summary(ledger, index):
    return json.loads(ledger)["summaries"][index]


def test_installed_month_and_season(deliveries, monthly):
    assert [
        (row["detected_usable"], row["usable"], row["sampled_frequency"])
        for row in json.loads(monthly.ledger)["summaries"]
    ] == [(1, 2, "1/2"), (1, 4, "1/4"), (0, 0, None)]
    visits = [visit for row in json.loads(monthly.ledger)["summaries"] for visit in row["visits"]]
    detected = [visit for visit in visits if visit["disposition"] == "USABLE_DETECTED"]
    assert len(detected) == 2
    assert all(
        visit["areas_m2"] == {"FIRE_DETECTED": 1, "VALID_NON_DETECTION": 3}
        and len(visit["detections"]) == 2
        for visit in detected
    )
    assert json.loads(monthly.recipe)["grid"]["rows"] == 2
    assert json.loads(monthly.recipe)["grid"]["columns"] == 2
    crossing = json.loads(monthly.ledger)["unassigned"]
    assert [row["candidate_periods"] for row in crossing] == [["2000-01", "2000-02"]]
    season = stage_history("season", deliveries)
    assert type(season) is StagedHistory
    assert (
        summary(season.ledger, 0)["usable"],
        summary(season.ledger, 0)["sampled_frequency"],
    ) == (7, "2/7")
    verified = publish_history(
        "season",
        deliveries,
        staged_ledger=season.ledger,
        submitted_recipe=season.recipe,
        submitted_ledger=season.ledger,
    )
    assert type(verified) is PublishedHistory and verified.ledger == season.ledger
    assert summary(stage_history("monthly", (role("clear"),)).ledger, 0)["sampled_frequency"] == "0"
    assert summary(stage_history("monthly", ()).ledger, 0)["sampled_frequency"] is None


def test_scope_and_availability_quarantine(deliveries):
    detected = role("first")
    unavailable = replace(detected, acquisition=tuple(target(CATALOG, "off")["acquisition"]))
    inconsistent = replace(
        role("clear"),
        context=detected.context,
        sources=detected.sources,
        recipe=detected.recipe,
        ledger=detected.ledger,
    )
    bad_pin = replace(detected, ledger=detected.ledger[:-1] + b"X")
    result = stage_history("monthly", (*deliveries, unavailable, inconsistent, bad_pin))
    jan, feb = [summary(result.ledger, i) for i in (0, 1)]
    assert jan["sampled_frequency"] is None and feb["sampled_frequency"] == "1/4"
    assert jan["rejected_visits"] == 3 and jan["admitted_visits"] == 0
    for old, reasons in (
        ("off", {"AVAILABILITY_CONFLICT", "NO_REGISTERED_RECEIPT_ROLE"}),
        ("clear", {"REGISTERED_CONTEXT_MISMATCH", "CONFLICTING_ACQUISITION_EVIDENCE"}),
        ("first", {"UPSTREAM_CONTENT_MISMATCH", "CONFLICTING_ACQUISITION_EVIDENCE"}),
    ):
        slot = target(CATALOG, old)
        evidence = next(e for e in jan["visits"] if e["acquisition"] == slot["acquisition"])
        assert evidence["availability"] == slot["availability"]
        assert set(evidence["reasons"]) == reasons
        assert evidence["areas_m2"] is evidence["detected"] is None


@pytest.mark.parametrize("conflicting", [False, True])
def test_120_canonical_permutations(conflicting, deliveries, monkeypatch):
    # Verify each child once, then exercise runtime admission and complete receipt
    # validation on the same genuine results for every presentation permutation.
    original = _authority.publish_aggregation

    @lru_cache(maxsize=7)
    def verified(context, slots, **options):
        order = tuple((role, tuple(sorted(fields))) for role, fields in sorted(slots))
        return original(context, order, **options)

    def replay(context, slots, **options):
        normalized = tuple((role, tuple(sorted(fields))) for role, fields in sorted(slots))
        return verified(context, normalized, **options)

    monkeypatch.setattr(_authority, "publish_aggregation", replay)
    rows = (*deliveries, replace(role("first"), label="secondary-display-alias"))
    if conflicting:
        rows += (replace(role("clear"), context="agg003-first"),)
    golden = stage_history("monthly", rows)
    if not conflicting:
        canonical = stage_history("monthly", deliveries)
        assert (canonical.recipe, canonical.ledger) == (golden.recipe, golden.ledger)
    rng = random.Random(1922)
    for _ in range(120):
        shuffled = list(rows)
        rng.shuffle(shuffled)
        permuted = tuple(
            replace(
                row,
                sources=tuple(
                    (role, tuple(reversed(streams))) for role, streams in reversed(row.sources)
                ),
            )
            for row in shuffled
        )
        assert stage_history("monthly", permuted) == golden
    assert type(submit(golden, rows, replay_deliveries=tuple(reversed(rows)))) is PublishedHistory


def test_actual_grid_and_acquisition_compatibility():
    row = role("first")
    real = publish_aggregation(
        row.context,
        row.sources,
        staged_ledger=row.ledger,
        submitted_recipe=row.recipe,
        submitted_ledger=row.ledger,
    )
    assert type(real) is PublishedAggregation
    frame = _authority.freeze(CATALOG["frame"])
    slot = _authority.freeze(target(CATALOG, "first"))
    provenance = CATALOG["plans"]["first"]["result"]
    meter = _work.Meter(1_000_000, None)
    assert _science.project(meter, real, frame, slot, provenance)["detected"]
    changed = json.loads(real.recipe)
    changed["scope"]["grid"]["origin_m"] = [1, 0]
    with pytest.raises(_work.Stopped, match="UPSTREAM_GRID_MISMATCH"):
        _science.project(meter, replace(real, recipe=_work.wire(changed)), frame, slot, provenance)
    changed["scope"]["visit"][-2] = "other-acquisition"
    with pytest.raises(_work.Stopped, match="UPSTREAM_ACQUISITION_MISMATCH"):
        _science.project(meter, replace(real, recipe=_work.wire(changed)), frame, slot, provenance)


def test_actual_obs_area_oracle():
    tiles = ((0, 0, 1, 1), (1, 0, 2, 1), (0, 1, 1, 2), (1, 1, 2, 2))
    target_box = (0, 0, 2, 2)
    for f, q, u in combinations_with_replacement(range(5), 3):
        labels = ["FIRE"] * f + ["CLEAR"] * (q - f)
        labels += ["UNQUALIFIED"] * (4 - q) if q == u else ["MISSING"] * (u - q)
        items = tuple((str(i), code, tiles[i], (4, 4)) for i, code in enumerate(labels))
        rows = tuple((str(i), *item) for i, item in enumerate(items))
        trace = area_ledger(
            Authority(
                target_box,
                (0, 10),
                (target_box,) if q == u else tiles[:u],
                True,
                rows,
                items,
                ("artificial",),
                None,
            )
        )
        projected = _science.opportunity(
            {
                "areas_m2": trace["areas"],
                "qualified_native_detection_ids": list(range(f)),
                "qualified_area_m2": trace["qualified_m2"],
                "coverage_exact": trace["exact"],
                "target_area_m2": trace["denominator_m2"],
                "qualified_fraction_lower": trace["coverage"],
                "qualified_fraction_upper": trace["upper"],
            },
            4,
        )
        assert (projected["lower"], projected["upper"], projected["detected"]) == (
            str(Fraction(q, 4)),
            str(Fraction(u, 4)),
            bool(f),
        )
        assert projected["disposition"].startswith("USABLE") == (q == 4)


@pytest.mark.parametrize("chunk", CHUNKS)
def test_installed_publication_boundaries(chunk, monthly, deliveries):
    staged = submit(monthly, deliveries, chunk_size=chunk)
    assert type(staged) is PublishedHistory
    assert staged.recipe == monthly.recipe and staged.ledger == monthly.ledger
    operations = {entry.operation: entry.consumed for entry in staged.work.records}
    staged_blocks = (len(monthly.ledger) + 63) // 64
    recipe_blocks = (len(monthly.recipe) + 63) // 64
    eval_cost = sum(r.consumed for r in staged.work.records if r.phase == "evaluation")
    assert eval_cost == 16 + monthly.work.spent - 4
    exact = 2 * eval_cost - 16 + (9 * staged_blocks + 7 * recipe_blocks + 5) + 4
    assert exact == staged.work.spent and operations["atomic-pair-construction"] == 4
    assert submit(monthly, deliveries, chunk_size=chunk, limit=exact) == staged
    short = submit(monthly, deliveries, chunk_size=chunk, limit=exact - 1)
    assert type(short) is IncompleteHistory
    assert (short.outcome, short.operation, short.required, short.work.spent) == (
        "INCOMPLETE_BUDGET",
        "atomic-pair-construction",
        exact,
        exact - 4,
    )
    corrupted = submit(
        monthly, deliveries, chunk_size=chunk, staged_ledger=monthly.ledger[:-1] + b"X"
    )
    assert (corrupted.outcome, corrupted.work.spent) == (
        "STAGE_MISMATCH",
        eval_cost + 2 * staged_blocks + 1,
    )
    assert all(entry.phase != "replay" for entry in corrupted.work.records)


@pytest.mark.parametrize("chunk", CHUNKS)
def test_after_final_staged_byte(chunk, monthly, deliveries, monkeypatch):
    token = Event()
    original = _work.Meter.active

    def fence(meter, operation):
        if operation == "staged-ledger-read" and meter.held is not None and meter.remaining() == 1:
            token.set()
        original(meter, operation)

    monkeypatch.setattr(_work.Meter, "active", fence)
    outcome = submit(monthly, deliveries, chunk_size=chunk, cancel=token)
    assert type(outcome) is IncompleteHistory and outcome.outcome == "INTERRUPTED"
    assert outcome.work.records[-1].released == 1
    assert all(entry.phase != "replay" for entry in outcome.work.records)


@pytest.mark.parametrize(
    "at",
    [
        "replay-recipe",
        "replay-ledger",
        "submitted-recipe",
        "submitted-ledger",
        "before-acceptance",
        "atomic-pair-construction",
    ],
)
def test_cancellation_late_in_publication(at, monthly, deliveries, monkeypatch):
    token = Event()
    original = _work.Meter.active

    def fence(meter, operation):
        if operation == at and (at == "before-acceptance" or meter.held is not None):
            token.set()
        original(meter, operation)

    monkeypatch.setattr(_work.Meter, "active", fence)
    result = submit(monthly, deliveries, cancel=token)
    assert type(result) is IncompleteHistory and result.operation == at
    assert result.outcome == "INTERRUPTED"
    if at == "atomic-pair-construction":
        assert result.work.records[-1].released == 4


@pytest.mark.parametrize("corrupt", [False, True])
def test_validate_full_child_before_parent_cancel(corrupt, monkeypatch):
    row = role("first")
    cancel = Event()
    real = publish_aggregation(
        row.context,
        row.sources,
        staged_ledger=row.ledger,
        submitted_recipe=row.recipe,
        submitted_ledger=row.ledger,
    )

    def terminal(*args, **kwargs):
        cancel.set()
        if corrupt:
            # A terminal failure after the last success charge is impossible.
            return AggregationFailure(
                "UNVERIFIABLE_REGISTRY",
                "evaluation",
                "registry-open-and-read",
                real.work,
                None,
                real.work,
                real.charges,
                0,
            )
        return real

    monkeypatch.setattr(_authority, "publish_aggregation", terminal)
    outcome = stage_history("monthly", (row,), cancel=cancel)
    assert type(outcome) is IncompleteHistory
    assert outcome.outcome == ("UPSTREAM_WORK_MISMATCH" if corrupt else "INTERRUPTED")
    assert outcome.work.released == 0


def test_real_failed_child_settlement(monkeypatch):
    from scientific_core.aggregation.common_grid import _authority as common_authority

    monkeypatch.setattr(common_authority, "HISTORICAL_REGISTRY", Path("/absent-agg003-registry"))
    outcome = stage_history("monthly", (role("first"),))
    assert type(outcome) is IncompleteHistory and outcome.outcome == "UPSTREAM_INCOMPLETE"
    assert outcome.work.records[-1].operation == "common-grid-replay-and-receipt"
    assert outcome.work.records[-1].released > 0


def test_swapped_replay_rejected(monthly, deliveries):
    outcome = submit(monthly, deliveries, replay_selection="season")
    assert type(outcome) is IncompleteHistory and outcome.outcome == "REPLAY_AUTHORITY_MISMATCH"
    outcome = submit(monthly, deliveries, submitted_recipe=monthly.recipe[:-1] + b"X")
    assert type(outcome) is IncompleteHistory and outcome.outcome == "SUBMISSION_MISMATCH"


def test_registry_identity_precedes_decoding(monkeypatch, tmp_path):
    contents = _authority.REGISTRY.read_bytes()
    temporary = tmp_path / "registry"
    temporary.write_bytes(contents[:-1] + b"X")
    monkeypatch.setattr(_authority, "REGISTRY", temporary)
    result = stage_history("monthly", ())
    assert type(result) is IncompleteHistory and result.outcome == "REGISTRY_IDENTITY_MISMATCH"
    assert all(
        entry.operation != "registry-parse-normalize-freeze" for entry in result.work.records
    )


def test_historical_source_does_not_enter_legacy_obs():
    raw = dict(dict(role("first").sources)["obs:0:0"])["authority"]
    assert type(stage_opportunity(raw, budget=100_000)) is OpportunityFailure
    receipt = stage_opportunity(raw, budget=100_000, historical=True)
    assert sha256(receipt.recipe).hexdigest() == json.loads(receipt.ledger)["recipe_sha256"]


@pytest.mark.parametrize(
    "label",
    (
        "golden",
        "snapshot-mismatching",
        "missing-link",
        "outside-area",
        "unknown-area",
        "invalid-link",
    ),
)
def test_legacy_six_scenarios(label):
    legacy = json.loads((FIXTURES / "agg002_upstream.json").read_bytes())[label]
    evaluated = stage_aggregation(label, child_sources(legacy))
    if label == "invalid-link":
        assert type(evaluated) is AggregationFailure
        return
    replay = publish_aggregation(
        label,
        child_sources(legacy),
        staged_ledger=evaluated.ledger,
        submitted_recipe=evaluated.recipe,
        submitted_ledger=evaluated.ledger,
    )
    assert type(replay) is PublishedAggregation and replay.ledger == evaluated.ledger


@pytest.mark.parametrize("chunk", CHUNKS)
def test_runtime_stream_offsets_and_phase_fences(chunk, monkeypatch):
    """The 522 positions and six phase fences per chunk also use runtime code."""
    from scientific_core.aggregation import historical

    size = {
        "staged": 129,
        "replay-recipe": 65,
        "replay-ledger": 129,
        "submitted-recipe": 65,
        "submitted-ledger": 129,
    }
    original = _work.Meter.active
    checked = 0
    for name, length in size.items():
        content = b"R" * length
        compare = name != "staged"
        digest = None if name.startswith("replay") else sha256(content).hexdigest()
        rate = 1 + 2 * compare + (digest is not None)
        for offset in range(length + 1):
            cancel = Event()
            meter = _work.Meter(250, cancel)
            target_step = (offset + chunk - 1) // chunk
            active_steps = 0

            def stream_check(
                meter, operation, offset=offset, target_step=target_step, cancel=cancel
            ):
                nonlocal active_steps
                if offset == 0 or (meter.held is not None and active_steps == target_step):
                    cancel.set()
                if meter.held is not None:
                    active_steps += 1
                original(meter, operation)

            with monkeypatch.context() as patcher:
                patcher.setattr(_work.Meter, "active", stream_check)
                with pytest.raises(_work.Stopped, match="INTERRUPTED") as caught:
                    _work.verify_stream(
                        meter, name, content, content, digest, chunk, "MISMATCH", compare=compare
                    )
                result = meter.diagnostic(caught.value)
            charged = rate * ((min(length, target_step * chunk) + 63) // 64)
            expected_release = rate * ((length + 63) // 64) + 1 - charged if offset else 0
            assert (result.work.spent, result.work.released) == (charged, expected_release)
            checked += 1
    assert checked == 522

    recipe, ledger = b"R" * 65, b"L" * 129

    def bounded_pair(meter, selection, deliveries):
        meter.charge("test-derivation-fence", 100)
        return recipe, sha256(recipe).hexdigest(), ledger, sha256(ledger).hexdigest()

    monkeypatch.setattr(historical, "derive", bounded_pair)
    for phase, name, held in (
        ("evaluation", "test-derivation-fence", False),
        ("staged", "staged-ledger-read", False),
        ("replay", "test-derivation-fence", False),
        ("replay", "replay-recipe", False),
        ("publication", "before-acceptance", False),
        ("publication", "atomic-pair-construction", True),
    ):
        cancel = Event()

        def phase_check(meter, operation, phase=phase, name=name, held=held, cancel=cancel):
            if (meter.phase, operation, meter.held is not None) == (phase, name, held):
                cancel.set()
            original(meter, operation)

        with monkeypatch.context() as patcher:
            patcher.setattr(_work.Meter, "active", phase_check)
            result = publish_history(
                "monthly",
                (),
                staged_ledger=ledger,
                submitted_recipe=recipe,
                submitted_ledger=ledger,
                chunk_size=chunk,
                cancel=cancel,
            )
        assert type(result) is IncompleteHistory
        assert (result.outcome, result.phase, result.operation) == ("INTERRUPTED", phase, name)


@pytest.mark.parametrize("mutation", ["omit", "reorder", "duplicate", "budget", "phase"])
def test_bad_receipts_in_parent_replay(mutation, monkeypatch):
    row = role("first")
    stage = stage_history("monthly", (row,))
    original = _authority.publish_aggregation
    seen = 0

    def modified(*args, **kwargs):
        nonlocal seen
        actual = original(*args, **kwargs)
        seen += 1
        if seen == 1:
            return actual
        trace = actual.charges
        if mutation == "omit":
            return replace(actual, charges=trace[1:])
        if mutation == "reorder":
            return replace(actual, charges=(trace[1], trace[0], *trace[2:]))
        if mutation == "duplicate":
            return replace(actual, charges=(trace[0], *trace))
        if mutation == "budget":
            return replace(actual, work=actual.work - 1)
        return replace(actual, charges=(("publication", *trace[0][1:]), *trace[1:]))

    monkeypatch.setattr(_authority, "publish_aggregation", modified)
    result = submit(stage, (row,))
    assert type(result) is IncompleteHistory and result.outcome == "UPSTREAM_WORK_MISMATCH"
    assert result.phase == "replay" and result.work.released == 0


def test_capture_isolates_submitted_delivery(monkeypatch):
    row = role("first")
    original = _authority.stream_pin
    mutated = False

    def mutate_after_capture(meter, raw):
        nonlocal mutated
        if not mutated:
            object.__setattr__(row, "recipe", b"mutated caller record")
            mutated = True
        return original(meter, raw)

    monkeypatch.setattr(_authority, "stream_pin", mutate_after_capture)
    captured = stage_history("monthly", (row,))
    assert mutated and summary(captured.ledger, 0)["sampled_frequency"] == "1"
    assert summary(stage_history("monthly", (row,)).ledger, 0)["sampled_frequency"] is None


def test_nested_registry_failure_is_verified_before_release(monkeypatch):
    from scientific_core.observation_opportunity import _authority as observation_authority

    monkeypatch.setattr(
        observation_authority, "HISTORICAL_REGISTRY_PATH", Path("/absent-agg003-obs-registry")
    )
    outcome = stage_history("monthly", (role("first"),))
    assert type(outcome) is IncompleteHistory and outcome.outcome == "UPSTREAM_INCOMPLETE"
    assert outcome.work.records[-1].released > 0


def test_registry_replacement_between_phases_does_not_publish(monkeypatch, tmp_path):
    from scientific_core.aggregation import historical

    inputs = (role("first"),)
    staged = stage_history("monthly", inputs)
    contents = _authority.REGISTRY.read_bytes()
    registry = tmp_path / "historical-registry.json"
    registry.write_bytes(contents)
    monkeypatch.setattr(_authority, "REGISTRY", registry)
    derive = historical.derive

    def replace_after_evaluation(meter, selection, deliveries):
        result = derive(meter, selection, deliveries)
        if meter.phase == "evaluation":
            registry.write_bytes(contents[:-1] + b"X")
        return result

    monkeypatch.setattr(historical, "derive", replace_after_evaluation)
    result = submit(staged, inputs)
    assert type(result) is IncompleteHistory
    assert (result.phase, result.outcome) == ("replay", "REGISTRY_IDENTITY_MISMATCH")
