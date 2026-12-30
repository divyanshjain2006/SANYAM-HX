"""Public AGG-002 acceptance checks on the registered offline synthetic profile."""

from dataclasses import replace
import json
from fractions import Fraction
from hashlib import sha256
from itertools import permutations, product
from pathlib import Path
from threading import Event

import pytest

from scientific_core.aggregation.common_grid import (
    AggregationFailure,
    PublishedAggregation,
    StagedAggregation,
    publish_aggregation,
    stage_aggregation,
)
from scientific_core.aggregation.common_grid import _authority, _publication
from scientific_core.aggregation.common_grid import _science as science
from scientific_core.aggregation.common_grid._obs_work import ENVELOPES, ROWS
from scientific_core.observation_opportunity import OpportunityFailure
from scientific_core.observation_opportunity import _publication as opportunity

pytestmark = pytest.mark.scientific
FIXTURE = Path(__file__).parent / "fixtures/agg002_upstream.json"
BUNDLE = json.loads(FIXTURE.read_bytes())
CHUNKS = (1, 17, 63, 64, 127)
EXACT = 295_865
STAGE_FENCE = 147_688


def authority(context):
    return tuple(
        (role, tuple((key, value.encode("ascii")) for key, value in streams.items()))
        for role, streams in BUNDLE[context].items()
    )


def stage(context):
    value = stage_aggregation(context, authority(context))
    assert isinstance(value, StagedAggregation), value
    return value


def publish(context, artifact, **options):
    return publish_aggregation(
        context,
        authority(context),
        **(
            {
                "staged_ledger": artifact.ledger,
                "submitted_recipe": artifact.recipe,
                "submitted_ledger": artifact.ledger,
            }
            | options
        ),
    )


def failure(value, outcome, phase=None):
    assert isinstance(value, AggregationFailure), value
    assert value.outcome == outcome
    if phase is not None:
        assert value.phase == phase
    assert not hasattr(value, "recipe")
    assert not hasattr(value, "ledger")


@pytest.fixture(scope="module")
def golden():
    return stage("golden")


def cells_in(rectangle):
    left, bottom, right, top = rectangle
    return set(product(range(left, right), range(bottom, top)))


def test_exact_scientific_identity(golden):
    result = publish("golden", golden)
    assert isinstance(result, PublishedAggregation)
    assert result.work == EXACT
    recipe = json.loads(result.recipe)
    ledger = json.loads(result.ledger)
    assert recipe["method"] == "AGG002-RUNTIME-SYNTHETIC-1"
    assert recipe["scope"]["expected_frp_snapshot_id"] == "synthetic-pass-1-us11"
    assert ledger["recipe_sha256"] == sha256(result.recipe).hexdigest()
    raw_frp = json.loads(BUNDLE["golden"]["frp"]["authority"])
    grid_keys = set()
    total_power = Fraction(0)
    outside = {}
    for row in ledger["cells"]:
        y, x = row["cell"]
        source = json.loads(BUNDLE["golden"][f"obs:{y}:{x}"]["authority"])
        region = cells_in(source["target_m"])
        fire = set()
        clear = set()
        names = set()
        for obs in source["occurrences"]:
            points = region & cells_in(obs["support_m"])
            if points and obs["raw_code"] == "FIRE":
                fire |= points
                names.add(obs["locator"])
            if obs["raw_code"] == "CLEAR":
                clear |= points
        grid_keys |= names
        assert row["qualified_native_detection_ids"] == sorted(names)
        assert row["qualified_area_m2"] == 4
        areas = {"FIRE_DETECTED": len(fire), "VALID_NON_DETECTION": len(clear - fire)}
        assert row["areas_m2"] == {key: v for key, v in areas.items() if v}
        terms = {}
        for owner in raw_frp["owners"]:
            points = cells_in(owner["support_m"])
            overlap = len(points & region)
            power = Fraction(owner["power_w"], 1_000_000)
            outside.setdefault(owner["id"], power)
            if overlap:
                term = power * Fraction(overlap, len(points))
                terms[owner["id"]] = str(term)
                outside[owner["id"]] -= term
                total_power += term
        assert {term["owner"]: term["mw"] for term in row["frp_owner_terms"]} == terms
    assert (total_power, sum(outside.values())) == (16, 4)
    assert [
        ledger["frp"][k] for k in ("source_mw", "allocated_mw", "outside_mw", "closure_error_mw")
    ] == ["20", "16", "4", "0"]
    assert grid_keys == {"p2"}
    assert sum(c["qualified_native_detection_count"] for c in ledger["cells"]) == 2
    assert ledger["grid_native_detection_count"] == 1
    assert ledger["frp"]["uncertainty_status"] == "CROSS_OWNER_COVARIANCE_UNAVAILABLE"


@pytest.mark.parametrize(
    ("context", "reason", "power", "variance", "owners"),
    [
        ("snapshot-alternate", "ROLLUP_QUALIFIED", "20", None, ("12", "8")),
        ("snapshot-substituted", "FRP_SNAPSHOT_MISMATCH", None, None, ("12", "8")),
        ("snapshot-mismatching", "FRP_SNAPSHOT_MISMATCH", None, None, ("12", "8")),
        ("snapshot-null", "FRP_SNAPSHOT_UNAVAILABLE", None, None, ("12", "8")),
        ("snapshot-missing", "FRP_SNAPSHOT_UNAVAILABLE", None, None, ("12", "8")),
        ("snapshot-unknown", "FRP_SNAPSHOT_UNAVAILABLE", None, None, ("12", "8")),
        ("incompatible", "ROLLUP_INCOMPATIBLE", None, None, ("12", "8")),
        ("repeated-acquisition", "ROLLUP_INCOMPATIBLE", None, None, ("12", "8")),
        ("missing-support", "EXCLUDED_MEASUREMENTS", "12", "4", ("12", None)),
        ("excluded", "EXCLUDED_MEASUREMENTS", "12", "4", ("12", None)),
        ("all-excluded", "ROLLUP_NO_QUALIFIED_OWNERS", None, None, (None, None)),
    ],
)
def test_group_retains_individual_science(context, reason, power, variance, owners, monkeypatch):
    prototype = stage(context)
    group_calls = []
    join = _publication.scientific_join

    def capture(meter, scope, children, identity, objects):
        merged = join(meter, scope, children, identity, objects)
        group_calls.append(
            (meter.phase, scope["expected_frp_snapshot_id"], merged["group"]["reason"])
        )
        return merged

    monkeypatch.setattr(_publication, "scientific_join", capture)
    result = publish(context, prototype)
    assert isinstance(result, PublishedAggregation)
    ledger = json.loads(result.ledger)
    recipe = json.loads(result.recipe)
    expected_snapshot = recipe["scope"]["expected_frp_snapshot_id"]
    assert group_calls == [(phase, expected_snapshot, reason) for phase in ("evaluation", "replay")]
    assert tuple(o["power_mw"] for o in ledger["owners"]) == owners
    assert sum(c["qualified_area_m2"] for c in ledger["cells"]) == 16
    assert ledger["grid_native_detection_count"] == 1
    if power is None:
        assert ledger["group"]["included_owner_ids"] == []
        assert all(cell["allocated_frp_mw"] is None for cell in ledger["cells"])
    assert ledger["frp"]["source_mw"] == power
    assert ledger["frp"]["total_variance_mw2"] == variance


@pytest.mark.parametrize(
    ("context", "power", "area", "density", "reason", "variance"),
    [
        ("singleton", "8", 2, "4", "AVAILABLE", "4"),
        ("missing-variance", "8", 2, "4", "AVAILABLE", None),
        ("zero", "0", 2, "0", "AVAILABLE", "0"),
        ("missing-link", "8", 2, None, "OPTIONAL_DENSITY_LINK_ABSENT", "4"),
        ("unknown-area", "8", 0, None, "COVERAGE_UNRESOLVED", "4"),
        ("outside-area", "8", 0, None, "ZERO_QUALIFIED_AREA", "4"),
        ("unaligned", "8", 2, None, "DENSITY_SUPPORT_MISMATCH", "4"),
    ],
)
def test_density_and_missingness(context, power, area, density, reason, variance):
    result = publish(context, stage(context))
    assert isinstance(result, PublishedAggregation)
    ledger = json.loads(result.ledger)
    cell = ledger["cells"][0]
    assert (
        cell["allocated_frp_mw"],
        cell["qualified_area_m2"],
        cell["qualified_area_density_mw_per_m2"],
        cell["density_reason"],
    ) == (power, area, density, reason)
    assert ledger["frp"]["total_variance_mw2"] == variance
    if not area:
        assert cell["areas_m2"].get("VALID_NON_DETECTION", 0) == 0


@pytest.mark.parametrize("chunk", CHUNKS)
def test_exact_publication_boundaries(golden, chunk, monkeypatch):
    result = publish("golden", golden, limit=EXACT, chunk=chunk)
    assert result == publish("golden", golden)
    assert isinstance(result, PublishedAggregation) and result.work == EXACT
    short = publish("golden", golden, limit=EXACT - 1, chunk=chunk)
    failure(short, "INCOMPLETE_BUDGET", "publication")
    assert (short.operation, short.required, short.spent) == (
        "atomic-pair-construction",
        EXACT,
        EXACT - 4,
    )

    original = _publication.derive
    passes = []

    def counted(meter, *args):
        passes.append(meter.phase)
        return original(meter, *args)

    monkeypatch.setattr(_publication, "derive", counted)
    corrupt = golden.ledger[:-1] + bytes((golden.ledger[-1] ^ 1,))
    stopped = publish("golden", golden, staged_ledger=corrupt, limit=STAGE_FENCE, chunk=chunk)
    failure(stopped, "STAGE_MISMATCH", "replay")
    assert (stopped.spent, passes) == (STAGE_FENCE, ["evaluation"])
    passes.clear()
    before_read = publish("golden", golden, limit=STAGE_FENCE - 1, chunk=chunk)
    failure(before_read, "INCOMPLETE_BUDGET", "replay")
    assert before_read.operation == "staged-read-hash-check" and passes == ["evaluation"]


def test_permutations(golden):
    slots = authority("golden")
    expected = publish("golden", golden)
    count = 0
    for order in permutations(slots):
        replay = tuple((role, tuple(reversed(streams))) for role, streams in reversed(order))
        assert (
            publish_aggregation(
                "golden",
                order,
                staged_ledger=golden.ledger,
                submitted_recipe=golden.recipe,
                submitted_ledger=golden.ledger,
                replay_slots=replay,
            )
            == expected
        )
        count += 1
    assert count == 120


def test_bad_link_rejects_each_phase(golden):
    failure(
        stage_aggregation("invalid-link", authority("invalid-link")),
        "INVALID_DENSITY_REFERENCE",
        "evaluation",
    )
    result = publish(
        "golden", golden, replay_context="invalid-link", replay_slots=authority("invalid-link")
    )
    failure(result, "INVALID_DENSITY_REFERENCE", "replay")


@pytest.mark.parametrize(
    "direction",
    [
        ("snapshot-alternate", "snapshot-substituted"),
        ("snapshot-substituted", "snapshot-alternate"),
    ],
)
def test_same_receipt_different_parent(direction):
    first, second = direction
    assert BUNDLE[first] == BUNDLE[second]
    expected = stage(first)
    other = stage(second)
    assert expected.recipe != other.recipe
    assert expected.ledger != other.ledger
    failure(
        publish(first, expected, replay_context=second, replay_slots=authority(second)),
        "REPLAY_AUTHORITY_MISMATCH",
        "replay",
    )
    failure(
        publish(first, expected, submitted_recipe=other.recipe, submitted_ledger=other.ledger),
        "SUBMISSION_MISMATCH",
        "publication",
    )


def test_child_bytes_match_independent_pin(golden):
    original = tuple(
        (
            role,
            tuple(
                (key, b"!" + payload[1:] if role == "frp" and key == "authority" else payload)
                for key, payload in streams
            ),
        )
        for role, streams in authority("golden")
    )
    failure(stage_aggregation("golden", original), "UPSTREAM_CONTENT_MISMATCH", "evaluation")
    failure(publish("golden", golden, replay_slots=original), "UPSTREAM_CONTENT_MISMATCH", "replay")
    mutable = tuple(
        (role, tuple((key, bytearray(blob)) for key, blob in streams))
        for role, streams in authority("golden")
    )
    failure(stage_aggregation("golden", mutable), "INVALID_STREAM_SHAPE", "evaluation")


def test_registry_pin_rechecked_after_capture(golden, tmp_path, monkeypatch):
    actual = _authority.REGISTRY.read_bytes()
    path = tmp_path / "registry.json"
    path.write_bytes(actual)
    monkeypatch.setattr(_authority, "REGISTRY", path)
    load = _publication.load_registry

    def replace(meter):
        registered = load(meter)
        path.write_bytes(actual[:-1] + b"!")
        return registered

    monkeypatch.setattr(_publication, "load_registry", replace)
    failure(publish("golden", golden), "REGISTRY_IDENTITY_MISMATCH", "replay")


def test_cancellation_never_exposes_a_completed_pair(golden, monkeypatch):
    cancelled = Event()
    observed = _publication.compare

    def stop_on_stream(meter, name, *args, **kwargs):
        if name == "submitted-ledger-stream":
            charge = meter.charge

            def cancel_after_reservation(operation, units):
                charge(operation, units)
                cancelled.set()

            monkeypatch.setattr(meter, "charge", cancel_after_reservation)
        return observed(meter, name, *args, **kwargs)

    monkeypatch.setattr(_publication, "compare", stop_on_stream)
    result = publish("golden", golden, cancel=cancelled, chunk=17)
    failure(result, "INTERRUPTED", "publication")
    assert result.released == 241
    assert result.spent + result.released == sum(units for _, _, units in result.charges)
    assert not any(operation == "atomic-pair-construction" for _, operation, _ in result.charges)
    failure(
        stage_aggregation("golden", authority("golden"), cancel=cancelled),
        "INTERRUPTED",
        "evaluation",
    )


@pytest.mark.parametrize(("phase", "call_number"), [("evaluation", 1), ("replay", 5)])
@pytest.mark.parametrize("child", ["stage_opportunity", "publish_opportunity"])
@pytest.mark.parametrize("timing", ["before", "during", "after"])
def test_cancelled_child_reservation(golden, monkeypatch, phase, call_number, child, timing):
    cancelled = Event()
    run_child = getattr(_authority, child)
    load_registry = opportunity.load_registry
    calls = 0
    receipt = None

    def interrupt_after_load(meter):
        registry = load_registry(meter)
        cancelled.set()
        return registry

    def capture(*args, **kwargs):
        nonlocal calls, receipt
        calls += 1
        if calls != call_number:
            return run_child(*args, **kwargs)
        with monkeypatch.context() as child_patch:
            if timing == "before":
                cancelled.set()
            elif timing == "during":
                child_patch.setattr(opportunity, "load_registry", interrupt_after_load)
            result = run_child(*args, **kwargs)
        if timing == "after":
            cancelled.set()
            assert result.work.spent == kwargs["budget"]
        else:
            assert isinstance(result, OpportunityFailure)
            assert result.outcome == "INTERRUPTED"
            assert result.work.spent == (0 if timing == "before" else 5843)
        receipt = kwargs["budget"], result.work
        return result

    monkeypatch.setattr(_authority, child, capture)
    result = publish("golden", golden, cancel=cancelled)
    failure(result, "INTERRUPTED", phase)
    allowance, work = receipt
    child_operation = "stage" if child == "stage_opportunity" else "publication"
    assert result.operation == f"child-{child_operation}-result:obs:0:0"
    assert result.released == allowance - work.spent
    assert result.spent + result.released == sum(units for _, _, units in result.charges)
    assert all(name != "atomic-pair-construction" for _, name, _ in result.charges)


def test_child_stream_release_is_settled_once(golden, monkeypatch):
    cancelled = Event()
    original_stream = opportunity._Meter.stream
    original_child = _authority.publish_opportunity
    receipt = None

    def stop_at_child_read(meter, names, *args, **kwargs):
        if names == ("submitted-read",):
            cancelled.set()
        return original_stream(meter, names, *args, **kwargs)

    def capture(*args, **kwargs):
        nonlocal receipt
        child = original_child(*args, **kwargs)
        assert isinstance(child, OpportunityFailure) and child.outcome == "INTERRUPTED"
        assert child.work.released > 0
        receipt = kwargs["budget"], child.work
        return child

    monkeypatch.setattr(opportunity._Meter, "stream", stop_at_child_read)
    monkeypatch.setattr(_authority, "publish_opportunity", capture)
    result = publish("golden", golden, cancel=cancelled)
    failure(result, "INTERRUPTED", "evaluation")
    allowance, work = receipt
    assert work.spent + work.released < allowance
    assert result.released == allowance - work.spent
    assert result.spent + result.released == sum(units for _, _, units in result.charges)


def test_child_cannot_report_interruption_after_stage_finish_charge(monkeypatch):
    run_child = _authority.stage_opportunity

    def report_after_full_work(*args, **kwargs):
        child = run_child(*args, **kwargs)
        return OpportunityFailure("INTERRUPTED", "evaluation", "stage-result", child.work)

    monkeypatch.setattr(_authority, "stage_opportunity", report_after_full_work)
    result = stage_aggregation("golden", authority("golden"))
    failure(result, "UPSTREAM_WORK_MISMATCH", "evaluation")
    assert result.released == 0
    assert result.spent == sum(units for _, _, units in result.charges)


@pytest.mark.parametrize(("phase", "call_number"), [("evaluation", 1), ("replay", 5)])
@pytest.mark.parametrize(
    ("timing", "misreport"),
    [("phase_entry", False), ("partial", False), ("partial", True), ("full", True)],
)
def test_child_interruption_phase_bounds_trace(
    golden, monkeypatch, phase, call_number, timing, misreport
):
    cancelled = Event()
    run_child = _authority.publish_opportunity
    original_admit = opportunity._admit
    original_stream = opportunity._Meter.stream
    calls = 0
    receipt = None

    def stop_before_first_publication_charge(meter, *args, **kwargs):
        if meter.phase == "publication":
            cancelled.set()
        return original_admit(meter, *args, **kwargs)

    def stop_at_final_read(meter, names, *args, **kwargs):
        if names == ("submitted-read",):
            cancelled.set()
        return original_stream(meter, names, *args, **kwargs)

    def capture(*args, **kwargs):
        nonlocal calls, receipt
        calls += 1
        if calls != call_number:
            return run_child(*args, **kwargs)
        with monkeypatch.context() as child_patch:
            if timing == "phase_entry":
                child_patch.setattr(opportunity, "_admit", stop_before_first_publication_charge)
            elif timing == "partial":
                child_patch.setattr(opportunity._Meter, "stream", stop_at_final_read)
            child = run_child(*args, **kwargs)
        allowance = kwargs["budget"]
        if timing == "full":
            assert isinstance(child, opportunity.PublishedOpportunity)
            assert child.work.spent == allowance
            child = OpportunityFailure(
                "INTERRUPTED", "publication", "publication-result", child.work
            )
        else:
            assert isinstance(child, OpportunityFailure) and child.outcome == "INTERRUPTED"
            assert 0 < child.work.spent < allowance
        assert child.phase == "publication"
        assert child.work.charges[-1].phase == (
            "evaluation" if timing == "phase_entry" else "publication"
        )
        receipt = allowance, child.work
        return replace(child, phase="evaluation") if misreport else child

    monkeypatch.setattr(_authority, "publish_opportunity", capture)
    result = publish("golden", golden, cancel=cancelled)
    failure(result, "UPSTREAM_WORK_MISMATCH" if misreport else "INTERRUPTED", phase)
    allowance, work = receipt
    assert result.operation == "child-publication-result:obs:0:0"
    assert result.released == (0 if misreport else allowance - work.spent)
    assert result.spent + result.released == sum(units for _, _, units in result.charges)
    assert all(operation != "atomic-pair-construction" for _, operation, _ in result.charges)


def test_child_interruption_remains_terminal_without_set_event(monkeypatch):
    run_child = _authority.stage_opportunity

    def report_before_work(*args, **kwargs):
        child_cancel = Event()
        child_cancel.set()
        kwargs["cancel"] = child_cancel
        return run_child(*args, **kwargs)

    monkeypatch.setattr(_authority, "stage_opportunity", report_before_work)
    result = stage_aggregation("golden", authority("golden"))
    failure(result, "INTERRUPTED", "evaluation")
    assert result.released == 13465


def test_all_registered_obs_plans_match_accepted_accounting():
    roles = {
        tuple(streams.items())
        for context in BUNDLE.values()
        for role, streams in context.items()
        if role.startswith("obs:")
    }
    assert len(roles) == 11
    registry = json.loads(_authority.REGISTRY.read_bytes())
    obs_pins = [pin for pin in registry["role_pins"] if "stage_units" in pin]
    by_authority = {pin["streams"]["authority"]["sha256"]: pin for pin in obs_pins}
    for item in roles:
        streams = {name: value.encode("ascii") for name, value in item}
        raw = streams["authority"]
        assert opportunity.science.decode_authority(raw)[1:] == (ROWS, ENVELOPES)
        pin = by_authority[sha256(raw).hexdigest()]
        staged = opportunity.stage_opportunity(raw, budget=pin["stage_units"])
        assert isinstance(staged, opportunity.StagedOpportunity)
        assert _authority.verify_work(
            staged, pin["stage_units"], pin["streams"], opportunity.StagedOpportunity
        ) == (pin["stage_units"], False)
        published = opportunity.publish_opportunity(
            raw,
            staged_ledger=staged.ledger,
            submitted_recipe=streams["recipe"],
            submitted_ledger=streams["ledger"],
            budget=pin["publish_units"],
        )
        assert isinstance(published, opportunity.PublishedOpportunity)
        assert _authority.verify_work(
            published, pin["publish_units"], pin["streams"], opportunity.PublishedOpportunity
        ) == (pin["publish_units"], False)


_CHILD_INTERRUPTION_POINTS = [
    ("stage_opportunity", "evaluation", "registry-anchor", None),
    ("stage_opportunity", "evaluation", "authority", None),
    ("stage_opportunity", "evaluation", "stage-result", None),
    ("publish_opportunity", "evaluation", "registry-anchor", None),
    ("publish_opportunity", "evaluation", "authority", None),
    ("publish_opportunity", "publication", "authority", None),
    ("publish_opportunity", "publication", "publication-result", None),
    *(
        ("publish_opportunity", "publication", operation, read_blocks)
        for operation, field in (
            ("staged-read", "ledger"),
            ("submitted-recipe-read", "recipe"),
            ("submitted-read", "ledger"),
        )
        for read_blocks in range(opportunity.blocks(len(BUNDLE["golden"]["obs:0:0"][field])))
    ),
]


@pytest.mark.parametrize(("parent_phase", "call_number"), [("evaluation", 1), ("replay", 5)])
@pytest.mark.parametrize(
    ("child_api", "child_phase", "operation", "blocks_read"), _CHILD_INTERRUPTION_POINTS
)
def test_every_child_interrupt_point(
    golden, monkeypatch, parent_phase, call_number, child_api, child_phase, operation, blocks_read
):
    cancel = Event()
    call_child = getattr(_authority, child_api)
    require_active = opportunity._Meter.require_active
    read_stream = opportunity._Meter.stream
    calls = 0
    receipt = None

    def interrupt_on_checkpoint(meter, current):
        if blocks_read is None and (meter.phase, current) == (child_phase, operation):
            cancel.set()
        return require_active(meter, current)

    def interrupt_during_stream(meter, names, *args, **kwargs):
        if blocks_read is None or (meter.phase, names[0]) != (child_phase, operation):
            return read_stream(meter, names, *args, **kwargs)
        consumed = 0

        def cancel_at_block():
            nonlocal consumed
            if consumed == blocks_read:
                cancel.set()
            consumed += 1
            return cancel.is_set()

        with monkeypatch.context() as stream_patch:
            stream_patch.setattr(meter, "cancelled", cancel_at_block)
            return read_stream(meter, names, *args, **kwargs)

    def capture(*args, **kwargs):
        nonlocal calls, receipt
        calls += 1
        if calls != call_number:
            return call_child(*args, **kwargs)
        with monkeypatch.context() as child_patch:
            child_patch.setattr(opportunity._Meter, "require_active", interrupt_on_checkpoint)
            child_patch.setattr(opportunity._Meter, "stream", interrupt_during_stream)
            outcome = call_child(*args, **kwargs)
        assert isinstance(outcome, OpportunityFailure) and outcome.outcome == "INTERRUPTED"
        assert (outcome.phase, outcome.operation) == (child_phase, operation)
        if blocks_read is not None:
            assert outcome.work.charges[-1].units == blocks_read
            assert outcome.work.released > 0
        receipt = kwargs["budget"], outcome.work
        return outcome

    monkeypatch.setattr(_authority, child_api, capture)
    result = publish("golden", golden, cancel=cancel)
    failure(result, "INTERRUPTED", parent_phase)
    allowance, work = receipt
    assert result.released == allowance - work.spent
    assert result.spent + result.released == sum(units for _, _, units in result.charges)
    assert all(name != "atomic-pair-construction" for _, name, _ in result.charges)


def alter_child_receipt(receipt, case):
    work = receipt.work
    events = work.charges
    anchor = events[:2]
    assert [entry.operation for entry in anchor] == ["registry-anchor", "registry-anchor"]
    cost = anchor[0].units
    if case == "empty":
        work = replace(work, charges=(), spent=0, released=0)
    elif case == "truncate":
        work = replace(work, charges=events[:2], spent=cost, released=0)
    elif case == "delete-event":
        work = replace(work, charges=events[1:])
    elif case == "duplicate-event":
        work = replace(work, charges=events[:1] + events)
    elif case == "delete-pair":
        work = replace(work, charges=events[2:], spent=work.spent - cost)
    elif case == "duplicate-pair":
        work = replace(work, charges=anchor + events, spent=work.spent + cost)
    elif case == "reorder-batches":
        work = replace(work, charges=events[2:6] + anchor + events[6:])
    elif case == "fabricated-operation":
        work = replace(
            work,
            charges=tuple(replace(event, operation="invented") for event in anchor) + events[2:],
        )
    elif case == "operation-charge":
        work = replace(
            work,
            charges=tuple(replace(event, units=cost - 1) for event in anchor) + events[2:],
            spent=work.spent - 1,
        )
    elif case == "stream-overconsumption":
        work = replace(
            work,
            charges=events[:-1] + (replace(events[-1], units=events[-2].units + 1),),
            spent=work.spent + events[-2].units + 1,
            released=0,
        )
    elif case == "atomically-released":
        work = replace(
            work,
            charges=events[:1] + (replace(events[1], units=cost - 1),) + events[2:],
            spent=work.spent - 1,
            released=work.released + 1,
        )
    elif case == "excess-release":
        work = replace(work, released=work.released + 1)
    elif case == "continue-after-release":
        work = replace(work, charges=events + anchor, spent=work.spent + cost)
    elif case == "wrong-phase":
        return replace(receipt, phase="evaluation")
    elif case == "wrong-checkpoint":
        return replace(receipt, operation="submitted-recipe-read")
    else:
        raise AssertionError(case)
    return replace(receipt, work=work)


@pytest.mark.parametrize(("parent_phase", "call_number"), [("evaluation", 1), ("replay", 5)])
@pytest.mark.parametrize(
    "case",
    [
        "empty",
        "truncate",
        "delete-event",
        "duplicate-event",
        "delete-pair",
        "duplicate-pair",
        "reorder-batches",
        "fabricated-operation",
        "operation-charge",
        "stream-overconsumption",
        "atomically-released",
        "excess-release",
        "continue-after-release",
        "wrong-phase",
        "wrong-checkpoint",
    ],
)
def test_impossible_child_receipts_release_nothing(
    golden, monkeypatch, parent_phase, call_number, case
):
    cancel = Event()
    call_child = _authority.publish_opportunity
    read_stream = opportunity._Meter.stream
    calls = 0

    def interrupt_final_read(meter, names, *args, **kwargs):
        if names == ("submitted-read",):
            cancel.set()
        return read_stream(meter, names, *args, **kwargs)

    def corrupt(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls != call_number:
            return call_child(*args, **kwargs)
        with monkeypatch.context() as child_patch:
            child_patch.setattr(opportunity._Meter, "stream", interrupt_final_read)
            child = call_child(*args, **kwargs)
        assert isinstance(child, OpportunityFailure) and child.outcome == "INTERRUPTED"
        assert (child.phase, child.operation) == ("publication", "submitted-read")
        return alter_child_receipt(child, case)

    monkeypatch.setattr(_authority, "publish_opportunity", corrupt)
    result = publish("golden", golden, cancel=cancel)
    failure(result, "UPSTREAM_WORK_MISMATCH", parent_phase)
    assert result.released == 0
    assert result.spent == sum(units for _, _, units in result.charges)


@pytest.mark.parametrize(("parent_phase", "call_number"), [("evaluation", 1), ("replay", 5)])
@pytest.mark.parametrize("child_api", ["stage_opportunity", "publish_opportunity"])
def test_completed_child_with_reordered_work_cannot_publish(
    golden, monkeypatch, parent_phase, call_number, child_api
):
    call_child = getattr(_authority, child_api)
    calls = 0

    def reorder(*args, **kwargs):
        nonlocal calls
        calls += 1
        child = call_child(*args, **kwargs)
        if calls != call_number:
            return child
        assert child.work.spent == kwargs["budget"] and child.work.released == 0
        charges = child.work.charges
        reshuffled = charges[2:6] + charges[:2] + charges[6:]
        return replace(child, work=replace(child.work, charges=reshuffled))

    monkeypatch.setattr(_authority, child_api, reorder)
    result = publish("golden", golden)
    failure(result, "UPSTREAM_WORK_MISMATCH", parent_phase)
    assert result.released == 0
    assert all(name != "atomic-pair-construction" for _, name, _ in result.charges)


@pytest.mark.parametrize(("parent_phase", "call_number"), [("evaluation", 1), ("replay", 5)])
@pytest.mark.parametrize("child_api", ["stage_opportunity", "publish_opportunity"])
@pytest.mark.parametrize("late_cancel", [False, True])
@pytest.mark.parametrize(
    "case",
    [
        "complete",
        "REGISTRY_FILE_INVALID",
        "REGISTRY_EXTENT_MISMATCH",
        "REGISTRY_UNAVAILABLE",
        "REGISTRY_IDENTITY_MISMATCH",
        "interrupted",
        "failure-after-completion",
        "interruption-after-completion",
        "missing-outcome",
        "missing-operation",
        "wrong-failure-operation",
        "wrong-failure-phase",
        "wrong-failure-prefix",
        "wrong-failure-reason",
        "budget-fields",
        "one-budget-field",
        "impossible-budget-exhaustion",
        "interrupted-budget-fields",
        "wrong-completed-artifact",
        "mutable-completed-artifact",
    ],
)
def test_child_terminal_receipts(
    golden, monkeypatch, parent_phase, call_number, child_api, late_cancel, case
):
    cancel = Event()
    run_child = getattr(_authority, child_api)
    calls = 0
    captured = []
    expected_failures = {
        "REGISTRY_FILE_INVALID",
        "REGISTRY_EXTENT_MISMATCH",
        "REGISTRY_UNAVAILABLE",
        "REGISTRY_IDENTITY_MISMATCH",
    }
    terminal = "stage-result" if child_api == "stage_opportunity" else "publication-result"

    def child(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls != call_number:
            return run_child(*args, **kwargs)
        complete = case in (
            "complete",
            "failure-after-completion",
            "interruption-after-completion",
            "wrong-completed-artifact",
            "mutable-completed-artifact",
        )
        with monkeypatch.context() as scoped:
            if case in ("interrupted", "interrupted-budget-fields"):
                local_cancel = Event()
                local_cancel.set()
                kwargs["cancel"] = local_cancel
            elif case == "REGISTRY_IDENTITY_MISMATCH":
                raw_registry = opportunity.science.TRUSTED_REGISTRY_PATH.read_bytes()
                scoped.setattr(
                    opportunity.science, "read_registry", lambda _: b"!" + raw_registry[1:]
                )
            elif not complete:
                failure_reason = case if case in expected_failures else "REGISTRY_UNAVAILABLE"

                def unavailable(_):
                    raise ValueError(failure_reason)

                scoped.setattr(opportunity.science, "read_registry", unavailable)
            actual = run_child(*args, **kwargs)
        if case in expected_failures:
            assert isinstance(actual, OpportunityFailure)
            assert actual.outcome == case and actual.phase == "evaluation"
            assert actual.operation == (
                "registry-identity" if case == "REGISTRY_IDENTITY_MISMATCH" else "registry-read"
            )
        if complete:
            assert (
                actual.work.spent == kwargs["budget"]
                and actual.work.charges[-1].operation == terminal
            )
        captured.append(actual)
        if late_cancel:
            cancel.set()
        if case == "failure-after-completion":
            return OpportunityFailure(
                "REGISTRY_UNAVAILABLE", "evaluation", "registry-read", actual.work
            )
        if case == "interruption-after-completion":
            phase = "evaluation" if child_api == "stage_opportunity" else "publication"
            return OpportunityFailure("INTERRUPTED", phase, terminal, actual.work)
        if case == "wrong-completed-artifact":
            return replace(actual, ledger=b"!" + actual.ledger[1:])
        if case == "mutable-completed-artifact":
            return replace(actual, recipe=bytearray(actual.recipe))
        if case == "wrong-failure-prefix":
            return replace(
                actual, work=replace(actual.work, spent=2, charges=actual.work.charges[:2])
            )
        fields = {
            "missing-outcome": {"outcome": None},
            "missing-operation": {"operation": None},
            "wrong-failure-operation": {"operation": terminal},
            "wrong-failure-phase": {"phase": "publication"},
            "wrong-failure-reason": {"outcome": "REGISTRY_IDENTITY_MISMATCH"},
            "budget-fields": {"allowed": 1, "required": 2},
            "one-budget-field": {"allowed": 1},
            "impossible-budget-exhaustion": {
                "outcome": opportunity.INCOMPLETE,
                "operation": "registry-hash",
                "allowed": kwargs["budget"],
                "required": kwargs["budget"] + 1,
            },
            "interrupted-budget-fields": {"allowed": 0, "required": 1},
        }
        return replace(actual, **fields[case]) if case in fields else actual

    monkeypatch.setattr(_authority, child_api, child)
    result = publish("golden", golden, cancel=cancel)
    assert len(captured) == 1
    if case == "complete" and not late_cancel:
        assert isinstance(result, PublishedAggregation) and result.work == EXACT
        assert (result.recipe, result.ledger) == (golden.recipe, golden.ledger)
        return
    if case == "interrupted" or (late_cancel and (case == "complete" or case in expected_failures)):
        expected = "INTERRUPTED"
    elif case in expected_failures:
        expected = (
            "UPSTREAM_INCOMPLETE"
            if child_api == "stage_opportunity"
            else "UPSTREAM_INCOMPLETE_OR_INVALID"
        )
    else:
        expected = "UPSTREAM_WORK_MISMATCH"
    failure(result, expected, parent_phase)
    if case == "interrupted":
        assert result.released == (13465 if child_api == "stage_opportunity" else 21157)
    else:
        assert result.released == 0
    assert result.spent + result.released == sum(units for _, _, units in result.charges)
    assert all(name != "atomic-pair-construction" for _, name, _ in result.charges)


@pytest.mark.parametrize(("phase", "call_number"), [("evaluation", 1), ("replay", 5)])
@pytest.mark.parametrize("cancel_after", [False, True])
@pytest.mark.parametrize("field", ["registry_sha256", "recipe_sha256", "ledger_sha256"])
def test_wrong_completed_child_identities(
    golden, monkeypatch, phase, call_number, cancel_after, field
):
    cancel = Event()
    run_child = _authority.publish_opportunity
    calls = 0

    def child(*args, **kwargs):
        nonlocal calls
        calls += 1
        actual = run_child(*args, **kwargs)
        if calls != call_number:
            return actual
        if cancel_after:
            cancel.set()
        return replace(actual, **{field: "0" * 64})

    monkeypatch.setattr(_authority, "publish_opportunity", child)
    result = publish("golden", golden, cancel=cancel)
    failure(result, "UPSTREAM_WORK_MISMATCH", phase)
    assert result.released == 0
    assert all(name != "atomic-pair-construction" for _, name, _ in result.charges)


@pytest.mark.parametrize(
    "corrupt",
    [
        lambda work: replace(work, spent=-1),
        lambda work: replace(work, spent=True),
        lambda work: replace(work, spent=work.spent + 1),
        lambda work: replace(work, spent=work.spent - 1),
        lambda work: replace(work, released=1),
        lambda work: replace(work, charges=work.charges[:-1]),
        lambda work: replace(
            work, charges=(replace(work.charges[0], operation="wrong"), *work.charges[1:])
        ),
        lambda work: replace(work, charges=tuple(reversed(work.charges))),
    ],
)
@pytest.mark.parametrize(("phase", "call_number"), [("evaluation", 1), ("replay", 5)])
def test_contradictory_child_usage_cannot_release_or_publish(
    golden, monkeypatch, corrupt, phase, call_number
):
    cancelled = Event()
    run_child = _authority.publish_opportunity
    calls = 0

    def misreport(*args, **kwargs):
        nonlocal calls
        calls += 1
        child = run_child(*args, **kwargs)
        if calls == call_number:
            cancelled.set()
            return OpportunityFailure("INTERRUPTED", "publication", "test", corrupt(child.work))
        return child

    monkeypatch.setattr(_authority, "publish_opportunity", misreport)
    result = publish("golden", golden, cancel=cancelled)
    failure(result, "UPSTREAM_WORK_MISMATCH", phase)
    assert result.released == 0
    assert result.spent == sum(units for _, _, units in result.charges)


def test_nonnegative_time_census():
    observations = {
        "window_rejected": 0,
        "invalid": 0,
        "missing": 0,
        "in": 0,
        "out": 0,
        "unresolved": 0,
    }
    for lo, hi in product(range(-2, 2), range(5)):
        if hi <= lo:
            continue
        for interval in [None, *product(range(-4, 8), repeat=2)]:
            if not science.valid_ticks([lo, hi], window=True):
                assert lo < 0
                observations["window_rejected"] += 1
            elif interval is None:
                observations["missing"] += 1
            elif not science.valid_ticks(list(interval)):
                assert min(interval) < 0 or interval[0] > interval[1]
                observations["invalid"] += 1
            else:
                acquisition = set(range(interval[0], interval[1] + 1))
                window = set(range(lo, hi))
                outcome = (
                    "in"
                    if acquisition <= window
                    else "out"
                    if not acquisition & window
                    else "unresolved"
                )
                observations[outcome] += 1
    assert observations == {
        "window_rejected": 1450,
        "invalid": 756,
        "missing": 7,
        "in": 30,
        "out": 123,
        "unresolved": 99,
    }
