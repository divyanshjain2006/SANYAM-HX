"""Exact serialization and budget boundary regressions for offline ALG-02."""

from dataclasses import asdict, replace
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
import operator
import sys

import pytest
from rfc8785 import _impl as canonicalizer

from alg01_fixtures import run_id
from scientific_core import ScientificBundle, identity
from scientific_core.matching import footprint
from scientific_core.matching.footprint import (
    DEFAULT_BUDGET,
    ExecutionBudget,
    evaluate_footprint,
    prepare_footprint,
    verify_publication,
)
from scientific_core.matching.footprint import metrics as exact_geometry, resources
from scientific_core.matching.footprint.metrics import GRID_PER_METRE, MAX_COORDINATE
from scientific_core.matching.footprint.resources import (
    IncompleteFootprint,
    Meter,
    add_exact,
    at_most_exact,
    divide_exact,
    multiply_exact,
    reported_time_limit_us,
    wire_float,
    decode_exact,
    encode_exact,
)
from test_alg02 import SHAPES, STAMP, build, config


def prepare(case, budget=DEFAULT_BUDGET):
    data, artifacts, selected, supports, _ = case
    return prepare_footprint(
        ScientificBundle(data, artifacts),
        config(),
        run_id=run_id(43),
        geometry_ids_by_observation=selected,
        planar_supports=supports,
        started_at=STAMP,
        budget=budget,
    )


def publish(case, budget=DEFAULT_BUDGET):
    prepared = prepare(case, budget)
    candidate = evaluate_footprint(prepared, finished_at=STAMP)
    return verify_publication(prepared, candidate)


def rectangle(min_x, min_y, max_x, max_y):
    return {
        "type": "Polygon",
        "coordinates": [
            [[min_x, min_y], [max_x, min_y], [max_x, max_y], [min_x, max_y], [min_x, min_y]]
        ],
    }


def long_rational_case():
    # Slice disjoint triangles at y=0. A triangle of height h and base 1
    # retains a similar triangle of height h-1 and base (h-1)/h.
    primes = [p for p in range(2, 10_000) if all(p % d for d in range(2, 1 + int(p**0.5)))]
    heights = [p**3 for p in primes[-390:]]
    width = 3 * len(heights)
    parts = [
        [[[x, -1], [x + 1, -1], [x, h - 1], [x, -1]]]
        for x, h in zip(range(0, width, 3), heights, strict=True)
    ]
    left, right = (
        rectangle(0, 0, width, MAX_COORDINATE),
        {"type": "MultiPolygon", "coordinates": parts},
    )
    scale = GRID_PER_METRE**2
    area_a = Fraction(width * MAX_COORDINATE, scale)
    area_b = sum(Fraction(h, 2 * scale) for h in heights)
    intersection = sum(Fraction((h - 1) ** 2, 2 * h * scale) for h in heights)
    return build([("m", "MODIS", left, 0), ("v", "VIIRS", right, 0)]), (
        area_a,
        area_b,
        intersection,
        area_a + area_b - intersection,
    )


def test_valid_390_component_publication_replay():
    protection = sys.get_int_max_str_digits()
    assert protection > 0
    case, (area_a, area_b, intersection, union) = long_rational_case()
    assert 10**4589 <= intersection.denominator < 10**4590
    # The valid large shape is admitted using explicit finite capacity.
    expanded = replace(DEFAULT_BUDGET, work_units=64_000_000)
    original = publish(case, expanded)
    repeated = publish(case, replace(expanded, work_units=96_000_000))
    assert original.bundle.artifacts == repeated.bundle.artifacts
    assert original.bundle.to_dict() == repeated.bundle.to_dict()
    run = original.result.provenance["run"]
    assert run["recipe_id"] == repeated.result.provenance["run"]["recipe_id"]
    assert original.result.provenance["execution"]["budget"] == asdict(expanded)
    edge = original.result.candidate_associations[0]
    assert len(original.result.candidate_associations) == 1
    assert edge["outcome"] == "ELIGIBLE"
    assert edge["intersection_area_m2"] == float(intersection)
    assert {row["state"] for row in original.result.dispositions} == {"HAS_ELIGIBLE_EDGE"}
    assert len(original.result.dispositions) == 2
    ledger_ref = run["outputs"][0]["ref"]
    metrics = json.loads(original.bundle.artifacts[ledger_ref])[0]["metrics_exact"]
    expected = {
        "modis_area_m2": area_a,
        "viirs_area_m2": area_b,
        "intersection_area_m2": intersection,
        "union_area_m2": union,
        "iou": intersection / union,
        "modis_overlap": intersection / area_a,
        "viirs_overlap": intersection / area_b,
        "smaller_footprint_overlap": intersection / min(area_a, area_b),
        "separation_squared_m2": Fraction(0),
    }
    assert {key: decode_exact(value) for key, value in metrics.items()} == expected
    ScientificBundle(original.bundle.to_dict(), original.bundle.artifacts)
    assert sys.get_int_max_str_digits() == protection


@pytest.mark.parametrize(
    "value",
    [
        Fraction(0),
        Fraction(-1),
        Fraction(2, 3),
        Fraction(-1999, 3001),
        Fraction(10**9 - 1),
        Fraction(10**9),
        Fraction(10**9 + 1),
        Fraction(-(10**18) + 1, 9),
    ],
)
def test_exact_codec_matches_normal_decimal_strings(value):
    text = encode_exact(value, Meter(DEFAULT_BUDGET, "evaluation"))
    assert text == str(value)
    assert decode_exact(text) == value


@pytest.mark.parametrize(
    ("num", "den"),
    [
        (10**4600 + 1, 3),
        (1, 10**4600 + 3),
        (-(10**4600 + 1), 10**4590 + 3),
    ],
    ids=["large-numerator", "large-denominator", "large-negative-ratio"],
)
def test_exact_codec_beyond_python_integer_protection(num, den):
    size = sys.get_int_max_str_digits()
    value = Fraction(num, den)
    assert size > 0
    assert decode_exact(encode_exact(value, Meter(DEFAULT_BUDGET, "evaluation"))) == value
    assert sys.get_int_max_str_digits() == size


@pytest.mark.parametrize(
    "bad", ["01", "-0", "+1", "1/01", "2/4", "0/1", "2/1", "1/0", "1E3", " 1", "1.0", "١"]
)
def test_decoder_rejects_noncanonical_metrics(bad):
    with pytest.raises(ValueError, match="canonical"):
        decode_exact(bad)


@pytest.mark.parametrize("limit", list(asdict(DEFAULT_BUDGET)))
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_each_approved_numeric_boundary(limit, offset):
    meter = Meter(DEFAULT_BUDGET, "evaluation")
    cap = getattr(DEFAULT_BUDGET, limit)
    if offset == 1:
        with pytest.raises(IncompleteFootprint) as error:
            meter.charge(limit, cap + offset)
        assert (error.value.limit, error.value.allowed, error.value.required) == (
            limit,
            cap,
            cap + 1,
        )
        assert not meter.usage[limit]
    else:
        meter.charge(limit, cap + offset)
        assert meter.usage[limit] == cap + offset


@pytest.mark.parametrize("limit", list(asdict(DEFAULT_BUDGET)))
def test_pipeline_limits_and_retry_equivalence(limit):
    shape = SHAPES["a"]
    case = build([("m", "MODIS", shape, 0), ("v", "VIIRS", shape, 0)])
    baseline = publish(case)
    usage = baseline.result.provenance["execution"]["usage"]
    threshold = usage[limit] + (
        usage.get("scratch_input_units", 0) if limit == "input_units" else 0
    )
    if limit != "pairs":
        with pytest.raises(IncompleteFootprint) as error:
            publish(case, replace(DEFAULT_BUDGET, **{limit: threshold - 1}))
        assert error.value.limit == limit
    else:
        doubled = build(
            [("m", "MODIS", shape, 0), ("v", "VIIRS", shape, 0), ("w", "VIIRS", shape, 0)]
        )
        with pytest.raises(IncompleteFootprint) as error:
            publish(doubled, replace(DEFAULT_BUDGET, pairs=1))
        assert error.value.required == 2 and error.value.usage["completed_pairs_in_pass"] == 0
    for cap in (threshold, threshold + 1):
        retry = publish(case, replace(DEFAULT_BUDGET, **{limit: cap}))
        assert baseline.bundle.artifacts == retry.bundle.artifacts
        assert baseline.bundle.to_dict() == retry.bundle.to_dict()
        assert retry.result.provenance["execution"]["budget"][limit] == cap


def test_budget_stops_before_pair_search_and_before_publication(monkeypatch):
    case = build([("m", "MODIS", SHAPES["a"], 0), ("v", "VIIRS", SHAPES["a"], 0)])
    authority = prepare(case)
    full = evaluate_footprint(authority, finished_at=STAMP)

    def unexpected_pair(*args, **kwargs):
        pytest.fail("Exhausted geometry or output preflight reached pair evaluation")

    monkeypatch.setattr(footprint, "measure_pair", unexpected_pair)
    with pytest.raises(IncompleteFootprint) as geometry:
        evaluate_footprint(prepare(case, replace(DEFAULT_BUDGET, segments=7)), finished_at=STAMP)
    assert geometry.value.limit == "segments"
    with pytest.raises(IncompleteFootprint) as evidence:
        verify_publication(prepare(case, replace(DEFAULT_BUDGET, evidence_bytes=1)), full)
    assert evidence.value.limit == "evidence_bytes"


def test_rational_intermediate_charged_before_addition():
    a, b = Fraction(1, 2**768 - 1), Fraction(1, 2**768 + 1)
    # Both operands fit. The unreduced denominator product does not.
    meter = Meter(replace(DEFAULT_BUDGET, arithmetic_bits=1_024), "evaluation")
    with pytest.raises(IncompleteFootprint) as error:
        add_exact(a, b, meter)
    assert error.value.limit == "arithmetic_bits"
    assert error.value.required > 1_536


def test_64_square_all_time_excluded_accounted_with_exact_evidence_budget(monkeypatch):
    def unexpected_pair(*args, **kwargs):
        pytest.fail("Time gate did not short-circuit expensive pair geometry")

    monkeypatch.setattr(footprint, "measure_pair", unexpected_pair)
    rows = [(f"m{i}", "MODIS", SHAPES["a"], 0) for i in range(64)]
    rows += [(f"v{i}", "VIIRS", SHAPES["a"], 1_800_000_001) for i in range(64)]
    case = build(rows)
    prepared = prepare(case)
    candidate = evaluate_footprint(prepared, finished_at=STAMP)
    ledger, result = (candidate.artifacts[item["ref"]] for item in candidate.run["outputs"])
    assert len(ledger) + len(result) == 7_052_061
    assert len(json.loads(ledger)) == len(json.loads(result)["edges"]) == 4_096
    assert all(row["reason"] == "TIME_GATE_EXCEEDED" for row in json.loads(ledger))
    assert not any(row["state"] != "UNMATCHED" for row in json.loads(result)["dispositions"])
    assert (
        candidate.run["recipe_id"]
        == prepare(case, ExecutionBudget(pairs=4_097)).run_template["recipe_id"]
    )
    # Same inputs with insufficient capacity cannot publish the completed artifact.
    with pytest.raises(IncompleteFootprint) as error:
        verify_publication(prepare(case, ExecutionBudget(evidence_bytes=7_052_060)), candidate)
    assert error.value.required == 7_052_061
    published = verify_publication(prepared, candidate)
    assert published.result.provenance["coverage"]["evaluated_pairs"] == 4_096
    assert published.result.provenance["execution"]["usage"]["evidence_bytes"] == 7_052_061


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_decoder_at_approved_intermediate_bit_boundary(offset):
    bits = DEFAULT_BUDGET.arithmetic_bits + offset
    integer = 1 << (bits - 1)
    text = str(Decimal(integer))
    if offset > 0:
        with pytest.raises(IncompleteFootprint) as error:
            decode_exact(text)
        assert error.value.limit == "arithmetic_bits"
        assert error.value.allowed == DEFAULT_BUDGET.arithmetic_bits
    else:
        assert decode_exact(text) == integer


@pytest.mark.parametrize("as_denominator", [False, True], ids=["numerator", "denominator"])
def test_decimal_boundary_before_integer_construction(monkeypatch, as_denominator):
    bits = DEFAULT_BUDGET.arithmetic_bits
    permitted = (1 << bits) - 1
    oversized = permitted + 1
    blocked_text = str(Decimal(oversized))
    observed = []

    def trace(value):
        observed.append(value)
        if isinstance(value, int):
            assert value.bit_length() <= bits
        assert value != blocked_text
        return Decimal(value)

    monkeypatch.setattr(resources, "Decimal", trace)

    def rational_text(value):
        text = str(Decimal(value))
        return f"1/{text}" if as_denominator else text

    for n in (permitted - 1, permitted):
        assert decode_exact(rational_text(n)) == (Fraction(1, n) if as_denominator else n)
    with pytest.raises(IncompleteFootprint) as error:
        decode_exact(rational_text(oversized))
    assert error.value.required == bits + 1
    assert error.value.limit == "arithmetic_bits"
    assert blocked_text not in observed
    assert sys.get_int_max_str_digits() > 0


@pytest.mark.parametrize("work", ["bits", "units"])
def test_geometry_area_comparison_is_preflighted(monkeypatch, work):
    limit = MAX_COORDINATE
    primes = [p for p in range(2, 10_000) if all(p % d for d in range(2, 1 + int(p**0.5)))]
    heights = [p**3 for p in primes[-50:]]
    width = 3 * len(heights)
    parts = [
        [[[x, -1], [x + 1, -1], [x, h - 1], [x, -1]]]
        for x, h in zip(range(0, width, 3), heights, strict=True)
    ]
    left = exact_geometry.qualify(
        {
            "type": "MultiPolygon",
            "coordinates": [
                rectangle(0, 0, width, limit)["coordinates"],
                rectangle(-limit, 0, -limit // 2, limit)["coordinates"],
            ],
        }
    )
    right = exact_geometry.qualify(
        {
            "type": "MultiPolygon",
            "coordinates": parts
            + [
                rectangle(limit // 2, 0, limit, limit)["coordinates"],
            ],
        }
    )
    area = sum(Fraction((h - 1) ** 2, 2 * h) for h in heights)
    bound = min(left.area, right.area)
    expected_product_bits = (area.denominator * bound.numerator).bit_length()
    assert expected_product_bits == 2067
    pilot = Meter(DEFAULT_BUDGET, "evaluation")
    assert exact_geometry._overlay(left.segments, right.segments, pilot)[0] == area
    assert pilot.usage["arithmetic_bits"] == 2034
    cap = {"arithmetic_bits": 2034} if work == "bits" else {"work_units": pilot.usage["work_units"]}

    original = Fraction._richcmp

    def inspect(a, b, op):
        if op is operator.le and a == area and b == bound:
            pytest.fail("Unbudgeted area comparison reached rational cross-products")
        return original(a, b, op)

    with monkeypatch.context() as context:
        context.setattr(Fraction, "_richcmp", inspect)
        with pytest.raises(IncompleteFootprint) as error:
            exact_geometry.measure_pair(
                left, right, meter=Meter(replace(DEFAULT_BUDGET, **cap), "evaluation")
            )
    assert error.value.limit == next(iter(cap))
    complete = exact_geometry.measure_pair(left, right, meter=Meter(DEFAULT_BUDGET, "evaluation"))
    assert complete.intersection_area_m2 == area / GRID_PER_METRE**2


@pytest.mark.parametrize(
    ("helper", "operator_name"),
    [
        (add_exact, "__add__"),
        (multiply_exact, "__mul__"),
        (divide_exact, "__truediv__"),
        (at_most_exact, "__le__"),
    ],
)
def test_rational_operator_never_runs_with_oversized_products(monkeypatch, helper, operator_name):
    a, b = Fraction(2**96 + 1, 3), Fraction(2**96 + 7, 2**92 + 11)
    budget = replace(DEFAULT_BUDGET, arithmetic_bits=128)

    def unexpected(*args):
        pytest.fail("Unbudgeted rational arithmetic")

    with monkeypatch.context() as context:
        context.setattr(Fraction, operator_name, unexpected)
        with pytest.raises(IncompleteFootprint) as error:
            helper(a, b, Meter(budget, "evaluation"))
    assert error.value.limit == "arithmetic_bits"


def test_wire_conversion_reserves_work_before_float(monkeypatch):
    value = Fraction(1, 3)

    def unexpected(*args):
        pytest.fail("Unbudgeted float conversion")

    monkeypatch.setattr(Fraction, "__float__", unexpected)
    with pytest.raises(IncompleteFootprint) as error:
        wire_float(value, Meter(replace(DEFAULT_BUDGET, work_units=1), "evaluation"))
    assert error.value.limit == "work_units"


@pytest.mark.parametrize(
    ("encoded", "exact"),
    [
        (b"0", 0),
        (b"1800.000001", 1_800_000_001),
        (b"0.000001", 1),
        (b"1e+21", 10**27),
    ],
)
def test_metered_canonical_microsecond_threshold(encoded, exact):
    assert reported_time_limit_us(encoded, Meter(DEFAULT_BUDGET, "preparation")) == exact


def test_threshold_rejects_oversized_scaling_before_integer_conversion(monkeypatch):
    def unexpected(*args):
        pytest.fail("Oversized exact threshold reached integer conversion")

    monkeypatch.setattr(resources, "Decimal", unexpected)
    with pytest.raises(IncompleteFootprint) as error:
        reported_time_limit_us(
            b"1e+21",
            Meter(replace(DEFAULT_BUDGET, arithmetic_bits=64), "preparation"),
        )
    assert error.value.limit == "arithmetic_bits"


def witness_json_integer_conversion(monkeypatch):
    tokens = []
    loads = json.loads

    def observe_token(text):
        tokens.append(text)
        return int(text)

    def instrument_load(*args, **kwargs):
        with monkeypatch.context() as scope:
            scope.setattr(resources, "int", observe_token, raising=False)
            return loads(*args, **kwargs)

    monkeypatch.setattr(resources.json, "loads", instrument_load)
    return tokens


def test_unselected_support_is_bounded_before_any_geometry_evaluation(monkeypatch):
    coordinate = 1 << 21  # The first 22-bit value.
    shape = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [coordinate, 0], [0, 1], [0, 0]]],
    }
    data, artifacts, _, supports, _ = build([("m", "MODIS", shape, 0)])
    bundle = ScientificBundle(data, artifacts)
    settings = config(max_acquisition_delta_s=0)
    budgets = [replace(DEFAULT_BUDGET, arithmetic_bits=bits) for bits in (1, 21, 22, 23)]
    converted = witness_json_integer_conversion(monkeypatch)

    def prepare_with(budget):
        return prepare_footprint(
            bundle,
            settings,
            run_id=run_id(43),
            geometry_ids_by_observation={},
            planar_supports=supports,
            started_at=STAMP,
            budget=budget,
        )

    for budget in budgets[:2]:
        with pytest.raises(IncompleteFootprint) as error:
            prepare_with(budget)
        assert error.value.diagnostic.code == "ALG02_INCOMPLETE_BUDGET"
        assert error.value.phase == "preparation"
        assert error.value.limit == "arithmetic_bits"
        assert error.value.allowed == budget.arithmetic_bits
        assert str(coordinate) not in converted

    publications = []
    for budget in budgets[2:]:
        prepared = prepare_with(budget)
        assert prepared.preparation_arithmetic_bits == budget.arithmetic_bits
        count = converted.count(str(coordinate))
        assert count > 0
        candidate = evaluate_footprint(prepared, finished_at=STAMP)
        result = verify_publication(prepared, candidate)
        assert converted.count(str(coordinate)) == count
        assert result.result.provenance["coverage"]["evaluated_pairs"] == 0
        assert (
            result.result.provenance["execution"]["usage"]["arithmetic_bits"]
            == prepared.preparation_arithmetic_bits
        )
        assert (
            result.result.provenance["execution"]["usage"]["work_units"]
            >= prepared.preparation_work
        )
        publications.append(result)
    assert publications[0].bundle.artifacts == publications[1].bundle.artifacts
    assert publications[0].result.provenance["run"] == publications[1].result.provenance["run"]


@pytest.mark.parametrize(
    ("output_index", "original"),
    [(0, b'"acquisition_delta_us":"0",'), (1, b'"acquisition_delta_s":0,')],
    ids=["pair-ledger", "candidate-results"],
)
def test_publication_bounds_integer_tokens_before_conversion(monkeypatch, output_index, original):
    shape = SHAPES["a"]
    case = build([("m", "MODIS", shape, 0), ("v", "VIIRS", shape, 0)])
    budget = replace(DEFAULT_BUDGET, arithmetic_bits=2048)
    authority = prepare(case, budget)
    candidate = evaluate_footprint(authority, finished_at=STAMP)
    verify_publication(authority, candidate)
    converted = witness_json_integer_conversion(monkeypatch)

    def candidate_with(number):
        run = footprint.thaw(candidate.run)
        artifacts = dict(candidate.artifacts)
        output = run["outputs"][output_index]
        raw = artifacts[output["ref"]]
        assert raw.count(original) == 1
        content = raw.replace(original, original.split(b":", 1)[0] + b":" + number + b",")
        output["sha256"] = sha256(content).hexdigest()
        artifacts[output["ref"]] = content
        return replace(candidate, run=run, artifacts=artifacts)

    permitted = str((1 << 2048) - 1)
    outside = str(1 << 2048)
    with pytest.raises(footprint.ScientificError) as rejected:
        verify_publication(authority, candidate_with(permitted.encode()))
    assert rejected.value.diagnostic.code == "ALG02_EVIDENCE_MISMATCH"
    assert permitted in converted
    with pytest.raises(IncompleteFootprint) as error:
        verify_publication(authority, candidate_with(outside.encode()))
    assert error.value.diagnostic.code == "ALG02_INCOMPLETE_BUDGET"
    assert error.value.phase == "publication"
    assert error.value.limit == "arithmetic_bits"
    assert error.value.allowed == 2048
    assert error.value.required == 2049
    assert outside not in converted


def test_json_integer_reserves_work_before_conversion(monkeypatch):
    below = replace(DEFAULT_BUDGET, work_units=5)
    exact = replace(DEFAULT_BUDGET, work_units=6)
    converted = witness_json_integer_conversion(monkeypatch)
    with pytest.raises(IncompleteFootprint) as error:
        resources.load_budgeted_json(b"[7]", Meter(below, "publication"))
    # One scan, token and arithmetic unit, each doubled for publication.
    assert error.value.limit == "work_units"
    assert converted == []
    meter = Meter(exact, "publication")
    assert resources.load_budgeted_json(b"[7]", meter) == [7]
    assert converted == ["7"]
    assert meter.usage["work_units"] == 6
    # A single-digit decimal has a conservative four-bit upper bound.
    assert meter.usage["arithmetic_bits"] == 4


def witness_canonical_exponents(monkeypatch, observe):
    class IntegerType(type):
        def __instancecheck__(cls, value):
            return isinstance(value, int)

    class IntegerWitness(metaclass=IntegerType):
        def __new__(cls, value):
            if isinstance(value, str):
                observe(value)
            return int(value)

    monkeypatch.setattr(canonicalizer, "int", IntegerWitness, raising=False)


@pytest.mark.parametrize(
    ("value", "exponent", "bits"),
    [(1e31, "+31", 5), (-1e-31, "-31", 5), (1e-6, "-6", 3), (0.0, None, 1), (-0.0, None, 1)],
)
def test_canonical_number_preflight_at_bit_and_work_boundaries(monkeypatch, value, exponent, bits):
    expected = identity.canonical_bytes(value)
    budget = replace(DEFAULT_BUDGET, arithmetic_bits=bits)
    pilot = Meter(budget, "preparation")
    assert resources.canonical_json(value, pilot) == expected
    work = pilot.usage["work_units"]

    events = []
    meter = pilot

    def observe(token):
        events.append((token, meter.usage["arithmetic_bits"], meter.usage["work_units"]))

    witness_canonical_exponents(monkeypatch, observe)
    if exponent is not None:
        meter = Meter(replace(budget, arithmetic_bits=bits - 1), "preparation")
        with pytest.raises(IncompleteFootprint) as error:
            resources.canonical_json(value, meter)
        assert (error.value.limit, error.value.required) == ("arithmetic_bits", bits)
        assert events == []

        meter = Meter(replace(budget, work_units=work - 1), "preparation")
        with pytest.raises(IncompleteFootprint) as error:
            resources.canonical_json(value, meter)
        assert (error.value.limit, error.value.required) == ("work_units", work)
        assert events == []

    meter = Meter(replace(budget, work_units=work), "preparation")
    assert resources.canonical_json(value, meter) == expected
    assert events == ([] if exponent is None else [(exponent, bits, work)])


@pytest.mark.parametrize("location", ["threshold", "unselected_support"])
def test_canonical_exponents_guard_entire_zero_pair_attempt(monkeypatch, location):
    shape = {
        "type": "Polygon",
        "coordinates": [[[0, 0], [1e-100, 0], [0, 1], [0, 0]]],
    }
    data, artifacts, _, supports, _ = build([("m", "MODIS", shape, 0)])
    bundle = ScientificBundle(data, artifacts)
    settings = config(max_acquisition_delta_s=1e-6 if location == "threshold" else 0)
    if location == "threshold":
        supports["geometries"] = {}
    expected_supports = identity.canonical_bytes(supports)
    events = []
    witness_canonical_exponents(monkeypatch, events.append)

    def run(budget):
        return footprint.run_footprint(
            bundle,
            settings,
            run_id=run_id(43),
            geometry_ids_by_observation={},
            planar_supports=supports,
            started_at=STAMP,
            finished_at=STAMP,
            budget=budget,
        )

    with pytest.raises(IncompleteFootprint) as error:
        run(replace(DEFAULT_BUDGET, arithmetic_bits=1))
    assert error.value.diagnostic.code == "ALG02_INCOMPLETE_BUDGET"
    assert error.value.phase == "preparation" and error.value.limit == "arithmetic_bits"
    # The exact decimal check can report the first impossible bit width.
    assert error.value.required == (2 if location == "threshold" else 7)
    assert events == []

    result = run(DEFAULT_BUDGET)
    assert ("-6" if location == "threshold" else "-100") in events
    provenance = result.result.provenance
    support_ref = provenance["run"]["inputs"][0]["ref"]
    assert result.bundle.artifacts[support_ref] == expected_supports
    assert provenance["coverage"]["evaluated_pairs"] == 0
    usage = provenance["execution"]["usage"]
    with pytest.raises(IncompleteFootprint) as error:
        run(replace(DEFAULT_BUDGET, work_units=usage["work_units"] - 1))
    assert error.value.diagnostic.code == "ALG02_INCOMPLETE_BUDGET"
    assert error.value.phase == "publication" and error.value.limit == "work_units"
    retry = run(replace(DEFAULT_BUDGET, work_units=usage["work_units"]))
    assert retry.bundle.artifacts == result.bundle.artifacts
    assert retry.result.provenance["run"] == provenance["run"]
