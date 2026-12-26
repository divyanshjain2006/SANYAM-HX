"""Controlled synthetic ALG-03 acceptance at the public offline entry points."""

from dataclasses import replace
from decimal import Decimal
from fractions import Fraction
from itertools import product
import json

import pytest

from scientific_core.matching import geographic
from scientific_core.matching.geographic import Budget, Incomplete, Observation, evaluate, verify

D = 10**9
TURN = 360 * D
GATE = 1_800_000_000
POSITIVE = "CERTIFIED_POSITIVE"
ZERO = "CERTIFIED_NO_POSITIVE_AREA"
SHARED = (73_960_000_000, 26_970_000_000, 74_040_000_000, 27 * D)


def box(west: str, south: str, east: str, north: str) -> tuple[int, int, int, int]:
    return tuple(int(Decimal(value) * D) for value in (west, south, east, north))


def pair(a, b, *, error=(0, 0), index=True):
    return [Observation("m", "MODIS", 0, a), Observation("v", "VIIRS", 0, b, error, index)]


def row(rows, chart, **options):
    artifact, _ = evaluate(rows, chart, **options)
    return json.loads(verify(rows, chart, artifact, **options)[0])["ledger"][0]


@pytest.mark.parametrize("offset", [1, 2, 3, 4, 6, 9])
def test_qgis_false_overlap_is_exact_shared_parallel(offset):
    # The independent R and R2 QGIS probes used different chord samples for the
    # same geographic parallel. Neither those projected areas nor a tolerance
    # enters this exact predicate.
    other = SHARED[0] + offset * 10**6, 27 * D, SHARED[2] - offset * 500_000, 27_030_000_000
    entry = row(pair(SHARED, other), "rajasthan")
    assert (entry["route"], entry["outcome"], entry["reason"]) == ("CANDIDATE", ZERO, "TOUCH")
    assert entry["area_m2"] == ["0", "0"]


def test_one_nanodegree_sliver_and_gap():
    a = box("73.96", "26.97", "74.04", "27")
    b = box("73.97", "26.999999999", "74.03", "27.03")
    entry = row(pair(a, b), "rajasthan", area_width=1)
    assert entry["outcome"] == POSITIVE
    low, high = map(Fraction, entry["area_m2"])
    # Independent Decimal ellipsoidal surface integral in ALG-03-PREP-R2.
    expected = Fraction("0.6598674744653231812792648498")
    assert 0 < low < expected < high
    gap = row(pair(a, (b[0], 27 * D + 1, b[2], b[3])), "rajasthan")
    assert (gap["route"], gap["outcome"], gap["area_m2"]) == ("CERTIFIED_PRUNE", ZERO, ["0", "0"])


@pytest.mark.parametrize(
    ("chart", "sign", "caps"),
    [("north", 1, False), ("south", -1, False), ("north", 1, True), ("south", -1, True)],
)
def test_poles_include_pole_contact_and_full_turn_caps(chart, sign, caps):
    def polar(west, east, boundary):
        south, north = sorted((sign * boundary, sign * 90 * D))
        return west * D, south, east * D, north

    if caps:
        first = polar(-180, 180, 89_900_000_000)
        second = polar(-180, 180, 89_960_000_000)
        entry = row(pair(first, second), chart)
        assert entry["outcome"] == POSITIVE
        assert Fraction(entry["area_m2"][0]) > 0
    else:
        first = polar(-2, 0, 89_960_000_000)
        second = polar(2, 4, 89_960_000_000)
        entry = row(pair(first, second), chart)
        assert (entry["outcome"], entry["reason"], entry["area_m2"]) == (ZERO, "TOUCH", ["0", "0"])


def test_seam_identity_and_contacts():
    first = box("179.97", "-0.01", "180.02", "0.01")
    second = box("179.99", "-0.01", "180.04", "0.01")
    rows = pair(first, second)
    artifact, meta = evaluate(rows, "seam")
    shifted = (first[0] - TURN, first[1], first[2] - TURN, first[3])
    assert evaluate([rows[1], replace(rows[0], box=shifted)], "seam") == (artifact, meta)
    assert row(rows, "seam")["outcome"] == POSITIVE
    left, right = box("179.99", "0", "180", ".01"), box("-180", "0", "-179.99", ".01")
    touch = row(pair(left, right), "seam")
    assert (touch["outcome"], touch["reason"]) == (ZERO, "TOUCH")
    with pytest.raises(ValueError, match="domain"):
        evaluate(rows, "equator")


@pytest.mark.parametrize(
    ("error", "area_width", "expected"),
    [
        (None, None, "UNKNOWN_ENVELOPE"),
        ((0, 2), None, "INTERVAL_CONTAINS_ZERO"),
        ((0, 0), None, "POSITIVE"),
    ],
)
def test_bounded_uncertainty_in_fallback(error, area_width, expected):
    other = box("73.97", "26.999999999", "74.03", "27.03")
    entry = row(pair(SHARED, other, error=error, index=False), "rajasthan", area_width=area_width)
    assert entry["route"] == "FALLBACK"
    assert entry["reason"] == expected
    assert entry["outcome"] == (POSITIVE if expected == "POSITIVE" else "UNRESOLVED")
    if error is None:
        assert "area_m2" not in entry
    if expected == "INTERVAL_CONTAINS_ZERO":
        low, high = map(Fraction, entry["area_m2"])
        assert low == 0 < high


def test_fixed_precision_abstains_and_recipe_changes():
    rows = pair(SHARED, box("73.97", "26.99", "74.03", "27.03"))
    a, meta = evaluate(rows, "rajasthan")
    b, tight = evaluate(rows, "rajasthan", area_width=1)
    assert tight["recipe"] != meta["recipe"]
    assert json.loads(a)["ledger"][0]["outcome"] == POSITIVE
    resolved = json.loads(verify(rows, "rajasthan", b, area_width=1)[0])
    assert resolved["ledger"][0]["reason"] == "AREA_ACCURACY_UNMET"
    assert resolved["dispositions"] == {"m": "UNRESOLVED", "v": "UNRESOLVED"}
    assert evaluate([replace(rows[0], t_us=1), rows[1]], "rajasthan")[1]["recipe"] != meta["recipe"]


def complete_scene():
    a = box("179.99", "0", "180.02", ".01")
    b = box("180.1", "0", "180.2", ".01")
    return [
        Observation("m", "MODIS", 0, a),
        Observation("m2", "MODIS", 0, a, None),
        Observation("v", "VIIRS", GATE, a, index=False),
        Observation("v2", "VIIRS", GATE + 1, a),
        Observation("v3", "VIIRS", GATE - 1, b),
    ]


def test_ledger_partitions_every_pair_and_refuses_tampering():
    rows = complete_scene()
    artifact, _ = evaluate(rows, "seam")
    result = json.loads(artifact)
    entries = result["ledger"]
    assert len(entries) == 6
    assert {tuple(e["pair"]) for e in entries} == set(product(("m", "m2"), ("v", "v2", "v3")))
    assert {(tuple(e["pair"]), e["route"], e["outcome"]) for e in entries} == {
        (("m", "v"), "FALLBACK", POSITIVE),
        (("m", "v2"), "TIME_GATED", "NOT_EVALUATED_TIME"),
        (("m", "v3"), "CERTIFIED_PRUNE", ZERO),
        (("m2", "v"), "FALLBACK", "UNRESOLVED"),
        (("m2", "v2"), "TIME_GATED", "NOT_EVALUATED_TIME"),
        (("m2", "v3"), "FALLBACK", "UNRESOLVED"),
    }
    assert result["dispositions"] == {
        "m": "HAS_POSITIVE_EDGE",
        "m2": "UNRESOLVED",
        "v": "HAS_POSITIVE_EDGE",
        "v2": "CERTIFIED_ZERO_EDGE",
        "v3": "UNRESOLVED",
    }
    assert verify(rows, "seam", artifact)[0] == artifact
    for tampered in (
        entries[1:],
        [*entries, entries[-1]],
        [{**entries[0], "outcome": ZERO}, *entries[1:]],
    ):
        changed = json.dumps({**result, "ledger": tampered}, sort_keys=True, separators=(",", ":"))
        with pytest.raises(ValueError, match="complete authority"):
            verify(rows, "seam", changed.encode("ascii"))


# Based on the documented fixed charges for six rows, five endpoints, one
# qualified outer check and three proof evaluations, plus the evidence envelope.
EXACT = Budget(pairs=6, work=1474, arithmetic_bits=512, evidence_bytes=7296)


@pytest.mark.parametrize("counter", ["pairs", "work", "arithmetic_bits", "evidence_bytes"])
@pytest.mark.parametrize("phase", ["evaluation", "publication"])
def test_exact_and_one_short_reservations(counter, phase):
    rows = complete_scene()
    accepted, original = evaluate(rows, "seam")
    assert original["usage"] == {
        "pairs": 6,
        "work": 1474,
        "arithmetic_bits": 512,
        "evidence_bytes": 7296,
    }
    exact, evidence = (
        evaluate(rows, "seam", EXACT)
        if phase == "evaluation"
        else verify(rows, "seam", accepted, EXACT)
    )
    assert exact == accepted
    assert evidence["recipe"] == original["recipe"]
    assert evidence["execution_id"] != original["execution_id"]
    cap = getattr(EXACT, counter)
    below = replace(EXACT, **{counter: cap - 1})
    with pytest.raises(Incomplete) as exc:
        if phase == "evaluation":
            evaluate(rows, "seam", below)
        else:
            verify(rows, "seam", accepted, below)
    diagnostic = exc.value.diagnosis
    assert diagnostic["status"] == "INCOMPLETE_BUDGET"
    assert (diagnostic["phase"], diagnostic["counter"]) == (phase, counter)
    assert (diagnostic["allowed"], diagnostic["required"]) == (cap - 1, cap)
    assert "ledger" not in diagnostic


def test_all_time_gated_pairs_consume_full_capacity():
    rows = [
        Observation(f"{prefix}{i}", sensor, t, None)
        for prefix, sensor, t in (("m", "MODIS", 0), ("v", "VIIRS", GATE + 1))
        for i in range(32)
    ]
    artifact, _ = evaluate(rows, "equator", Budget(pairs=1024))
    ledger = json.loads(verify(rows, "equator", artifact)[0])["ledger"]
    assert len(ledger) == 1024
    assert {r["route"] for r in ledger} == {"TIME_GATED"}
    with pytest.raises(Incomplete) as exc:
        evaluate(rows, "equator", Budget(pairs=1023))
    assert exc.value.diagnosis["required"] == 1024


def test_oversized_publication_refuses_before_replay():
    with pytest.raises(Incomplete) as exc:
        verify([], "equator", b" " * 513, Budget(evidence_bytes=512))
    assert exc.value.diagnosis == {
        "status": "INCOMPLETE_BUDGET",
        "phase": "publication",
        "counter": "evidence_bytes",
        "required": 513,
        "allowed": 512,
        "usage": {"arithmetic_bits": 0, "pairs": 0, "work": 0, "evidence_bytes": 0},
    }


@pytest.mark.parametrize("bad", [(0, 0, 0, 1), (0, 1, 1, 0), (0, 0, 1.0, 1), (0, 0, 1, True)])
def test_invalid_axes_or_non_integer_ticks_rejected(bad):
    with pytest.raises(ValueError):
        evaluate(pair(bad, (0, 0, 1, 1)), "equator")


@pytest.fixture
def snapshot_rows():
    box = (0, 0, 10, 10)
    return Observation("m", "MODIS", 0, box), Observation("v", "VIIRS", 0, box)


@pytest.mark.parametrize("phase", ("evaluation", "publication"))
def test_observation_snapshot_survives_append_during_charge(monkeypatch, phase, snapshot_rows):
    first, second = snapshot_rows
    caller_rows = [first]
    single, single_run = evaluate((first,), "equator")
    both, _ = evaluate(snapshot_rows, "equator")
    charge = geographic.Meter.charge

    def append_after_count(meter, operation, count=1):
        if operation == "observation":
            assert count == 1
            caller_rows.append(second)
        return charge(meter, operation, count)

    monkeypatch.setattr(geographic.Meter, "charge", append_after_count)
    limit = Budget(work=555)
    if phase == "evaluation":
        artifact, run = evaluate(caller_rows, "equator", limit)
    else:
        with pytest.raises(ValueError, match="Evidence does not match"):
            verify(caller_rows, "equator", both, limit)
        assert caller_rows == list(snapshot_rows)
        caller_rows.pop()
        artifact, run = verify(caller_rows, "equator", single, limit)
    assert caller_rows == list(snapshot_rows)
    assert artifact == single
    assert run["usage"] == single_run["usage"]
    assert run["phase"] == phase


@pytest.mark.parametrize("phase", ("evaluation", "publication"))
@pytest.mark.parametrize("limit", (555, 556))
def test_snapshot_charges_append_at_acquisition(monkeypatch, phase, limit, snapshot_rows):
    first, second = snapshot_rows
    both, original_run = evaluate(snapshot_rows, "equator")
    caller_rows = [first]

    class GrowOnLimitRead(dict):
        def __getitem__(self, name):
            if name == "observations":
                assert caller_rows == [first]
                caller_rows.append(second)
            return super().__getitem__(name)

    monkeypatch.setattr(geographic, "HARD", GrowOnLimitRead(geographic.HARD))

    def attempt():
        budget = Budget(work=limit)
        if phase == "publication":
            return verify(caller_rows, "equator", both, budget)
        return evaluate(caller_rows, "equator", budget)

    if limit == 555:
        with pytest.raises(Incomplete) as caught:
            attempt()
        diagnostic = caught.value.diagnosis
        assert diagnostic["status"] == "INCOMPLETE_BUDGET"
        assert (diagnostic["phase"], diagnostic["counter"]) == (phase, "work")
        assert (diagnostic["required"], diagnostic["allowed"]) == (556, 555)
        assert diagnostic["usage"]["pairs"] == 1
        assert "ledger" not in diagnostic and "dispositions" not in diagnostic
    else:
        artifact, run = attempt()
        assert artifact == both
        assert run["usage"] == original_run["usage"]
        assert run["usage"]["work"] == 556
    assert caller_rows == list(snapshot_rows)


@pytest.mark.parametrize("container", (list, tuple))
@pytest.mark.parametrize("phase", ("evaluation", "publication"))
def test_snapshot_observation_cap(container, phase):
    accepted = [Observation(f"m{i}", "MODIS", 0, None) for i in range(64)]
    overflow = Observation("extra", "MODIS", 0, None)
    artifact, evaluation = evaluate(accepted, "equator")
    if phase == "evaluation":
        assert evaluate(container(accepted), "equator") == (artifact, evaluation)
        with pytest.raises(ValueError, match="Observation profile exceeded"):
            evaluate(container([*accepted, overflow]), "equator")
    else:
        assert verify(container(accepted), "equator", artifact)[0] == artifact
        with pytest.raises(ValueError, match="Observation profile exceeded"):
            verify(container([*accepted, overflow]), "equator", artifact)


@pytest.mark.parametrize("phase", ("evaluation", "publication"))
def test_snapshot_refuses_growth_past_cap_before_validation(monkeypatch, phase):
    caller_rows = [Observation(f"m{i}", "MODIS", 0, None) for i in range(64)]
    artifact, _ = evaluate(caller_rows, "equator")
    original_limits = geographic.HARD

    class GrowPastCap(dict):
        def __getitem__(self, name):
            if name == "observations":
                caller_rows.extend([None] * 128)
            return super().__getitem__(name)

    def unexpected_validation(*_):
        pytest.fail("An over-limit snapshot reached observation validation")

    monkeypatch.setattr(geographic, "HARD", GrowPastCap(original_limits))
    monkeypatch.setattr(geographic, "admissible", unexpected_validation)
    with pytest.raises(ValueError, match="Observation profile exceeded"):
        if phase == "publication":
            verify(caller_rows, "equator", artifact)
        else:
            evaluate(caller_rows, "equator")
    assert len(caller_rows) == 192


@pytest.mark.parametrize("phase", ("evaluation", "publication"))
def test_snapshot_charges_before_validation(monkeypatch, phase, snapshot_rows):
    artifact, _ = evaluate(snapshot_rows, "equator")

    def unexpected_validation(*_):
        pytest.fail("Observation validation began before reserving its work")

    monkeypatch.setattr(geographic, "admissible", unexpected_validation)
    budget = Budget(work=191)
    with pytest.raises(Incomplete) as caught:
        if phase == "publication":
            verify(list(snapshot_rows), "equator", artifact, budget)
        else:
            evaluate(list(snapshot_rows), "equator", budget)
    diagnostic = caught.value.diagnosis
    assert (diagnostic["phase"], diagnostic["counter"]) == (phase, "work")
    assert (diagnostic["required"], diagnostic["allowed"]) == (192, 191)
    assert diagnostic["usage"]["work"] == 64
