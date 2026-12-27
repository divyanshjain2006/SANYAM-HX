"""Offline runtime acceptance for the independently reviewed ALG-04 profile."""

from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from itertools import permutations, product
import json
from pathlib import Path
import pickle

import pytest

from scientific_core.harmonization import frp
from scientific_core.harmonization.frp import _authority, _codec, _science, _work

VECTORS = json.loads((Path(__file__).parent / "fixtures/alg04_vectors.json").read_bytes())
ASSOCIATION = tuple(VECTORS[f"association-{role}"].encode() for role in ("input", "output"))
CASES = json.loads(VECTORS["correction-cases"])


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def authority():
    return json.loads(VECTORS["authority"])


def inspection(data, budget=None):
    return frp.evaluate(
        encode(data), budget if budget is not None else frp.Budget(), association=ASSOCIATION
    )


def publication(data):
    pending = inspection(data)
    return pending.publish(pending.candidate)


def golden(variant):
    return VECTORS[f"{variant}-ledger"].encode()


@pytest.mark.parametrize(("variant", "gate"), [("inclusive", 10), ("one-short", 9)])
def test_golden_permutations_and_time_policy(variant, gate):
    data = authority()
    data["policies"]["frp_gate_us"] = gate
    fixture = json.loads(VECTORS[f"{variant}-recipe"])
    assert sha256(encode(fixture)).hexdigest() == json.loads(golden(variant))["recipe_sha256"]
    for owners, occurrences in product(
        permutations(data["owners"]), permutations(data["occurrences"])
    ):
        altered = {**data, "owners": list(owners), "occurrences": list(occurrences)}
        assert publication(altered).ledger == golden(variant)
    previous = json.loads(golden("inclusive"))
    updated = json.loads(golden(variant))
    for key in ("association", "owners", "occurrences", "groups"):
        assert previous[key] == updated[key]
    assert previous["association"]["input_sha256"] == sha256(ASSOCIATION[0]).hexdigest()
    assert previous["association"]["output_sha256"] == sha256(ASSOCIATION[1]).hexdigest()


@pytest.mark.parametrize("representation", [None, "UNKNOWN", "absent"])
def test_unknown_collection_golden_and_support_normalization(representation):
    data = authority()
    if representation == "absent":
        del data["owners"][0]["collection"]
    else:
        data["owners"][0]["collection"] = representation
    assert publication(data).ledger == golden("unknown-collection")
    data = authority()
    if representation == "absent":
        del data["owners"][0]["support_m"]
    else:
        data["owners"][0]["support_m"] = representation
    expected = authority()
    expected["owners"][0]["support_m"] = None
    assert publication(data).ledger == publication(expected).ledger


SUPPORTS = [
    ([0, 0, 2, 1], None),
    (None, "SUPPORT_UNKNOWN"),
    ([0, 0, 0, 1], "SUPPORT_INVALID"),
    ([2, 0, 3, 1], None),
]


@pytest.mark.parametrize(
    ("position", "qa", "watts", "footprint", "variance"),
    product(
        (0, 1), ("PASS", "SATURATED", "UNKNOWN"), (0, 12_000_000), SUPPORTS, (4 * 10**12, None, -1)
    ),
)
def test_eligibility_matrix(position, qa, watts, footprint, variance):
    data = authority()
    owner = data["owners"][position]
    key = owner["id"]
    support, support_error = footprint
    owner.update(qa=qa, power_w=watts, support_m=support, variance_w2=variance)
    for row in data["occurrences"]:
        if row["owner_id"] == key:
            row["reported_w"] = watts // (2 if position else 1)
    data["groups"] = [{"id": "group", "owner_ids": [key]}]
    original = publication(data).ledger
    data["owners"].reverse()
    data["occurrences"].reverse()
    assert publication(data).ledger == original
    ledger = json.loads(original)
    assert ledger["association"] == authority()["association"]
    assert ledger["owners"][1 - position] == json.loads(golden("inclusive"))["owners"][1 - position]
    row = ledger["owners"][position]
    (group,) = ledger["groups"]
    (pair,) = ledger["comparisons"]
    reason = "QA_UNQUALIFIED" if qa != "PASS" else support_error
    if reason:
        assert row["status"] == pair["status"] == reason
        assert row["reported_w"] == watts and row["qa"] == qa
        assert row["cells"] == []
        assert all(row[k] is None for k in ("power_mw", "variance_mw2", "unusable", "outside"))
        assert pair["difference_mw"] is None and pair["variance_mw2"] is None
        assert group["total_mw"] is None
        assert (
            pair["excluded_measurements"]
            == group["excluded_measurements"]
            == [{"owner_id": key, "reason": reason}]
        )
        return

    # Independent oracle. Unit-square counts give the exact overlap weights.
    x0, y0, x1, y1 = support
    occupied = set(product(range(x0, x1), range(y0, y1)))
    masked = len(occupied & {(1, 0)})
    usable = len(occupied & {(0, 0)})
    outside = len(occupied) - masked - usable
    terms = [*row["cells"], row["unusable"], row["outside"]]
    areas = ([usable] if usable else []) + [masked, outside]
    weights = [Fraction(n, len(occupied)) for n in areas]
    assert list(map(Fraction, (t["weight"] for t in terms))) == weights
    power = Fraction(watts, 10**6)
    assert [Fraction(t["mw"]) for t in terms] == [w * power for w in weights]
    assert sum(Fraction(t["mw"]) for t in terms) == power
    assert row["absolute_error_mw"] == "0"
    assert group["status"] == "ROLLUP_QUALIFIED" and group["total_mw"] == str(power)
    expected_variance = [str(4 * w * w) if variance == 4 * 10**12 else None for w in weights]
    assert [t["variance_mw2"] for t in terms] == expected_variance
    if usable:
        delta = (15_000_000 - watts) if position == 0 else (watts - 12_000_000)
        assert pair["status"] == "ELIGIBLE" and pair["difference_mw"] == str(Fraction(delta, 10**6))
        assert pair["variance_mw2"] == (
            ("2" if position else "7") if variance == 4 * 10**12 else None
        )
    else:
        assert pair["status"] == "SUPPORT_MISMATCH" and pair["difference_mw"] is None
        assert row["outside"]["mw"] == str(power)


@pytest.mark.parametrize(
    ("name", "changes", "status", "mw"),
    [
        *CASES["rollup"],
        ("overlap", {"support_m": [1, 0, 4, 1]}, "ROLLUP_OVERLAP", None),
        ("partial-group", {"qa": "UNKNOWN"}, "ROLLUP_QUALIFIED", "12"),
        ("all-excluded", {"qa": "UNKNOWN"}, "ROLLUP_NO_QUALIFIED_OWNERS", None),
    ],
)
def test_grouping_through_publication(name, changes, status, mw):
    data = authority()
    base = data["owners"][0]
    base.update(collection="C6", provider_profile="profile-a")
    other = deepcopy(base)
    other.update(id="m-other", support_m=[2, 0, 4, 1])
    other["locator"]["sample"] = [0, 2]
    other.update(changes)
    for key in tuple(other):
        if other[key] == "__REMOVE__":
            del other[key]
    data["owners"].append(other)
    data["groups"][0]["owner_ids"] += [other["id"]]
    if name == "all-excluded":
        base["qa"] = "UNKNOWN"
    (group,) = json.loads(publication(data).ledger)["groups"]
    assert (group["status"], group["total_mw"]) == (status, mw)


@pytest.mark.parametrize(
    ("name", "m", "v", "cov", "evidence", "status", "value"),
    [
        *CASES["uncertainty"],
        (
            "known-no-justification",
            4 * 10**12,
            9 * 10**12,
            0,
            False,
            "COVARIANCE_UNJUSTIFIED",
            None,
        ),
    ],
)
def test_pair_uncertainty_publication(name, m, v, cov, evidence, status, value):
    data = authority()
    data["owners"][0]["variance_w2"] = m
    data["owners"][1]["variance_w2"] = v
    data["covariances"][0].update(covariance_w2=cov, evidence_ref="reviewed" if evidence else None)
    (pair,) = json.loads(publication(data).ledger)["comparisons"]
    assert (pair["uncertainty_status"], pair["variance_mw2"], pair["difference_mw"]) == (
        status,
        value,
        "3",
    )


@pytest.mark.parametrize("time", [None, "UNKNOWN", [0, None]])
def test_unknown_retrieval_time_preserves_power(time):
    data = authority()
    data["owners"][0]["interval_us"] = time
    result = json.loads(publication(data).ledger)
    assert result["owners"][0]["power_mw"] == "12"
    assert result["groups"][0]["status"] == "ROLLUP_COMPATIBILITY_UNKNOWN"
    assert result["comparisons"][0]["status"] == "TIME_UNKNOWN"


def test_atomic_budget_and_receipt(monkeypatch):
    data = authority()
    reference = publication(data)
    required = reference.execution.spent
    for chunk in (1, 32, 64, 65536):
        monkeypatch.setattr(_work, "CHUNK", chunk)
        candidate = inspection(data, frp.Budget(work_units=required))
        result = candidate.publish(candidate.candidate)
        assert (
            result.ledger == reference.ledger
            and result.execution.charges == reference.execution.charges
        )
        with pytest.raises(ValueError, match="consumed"):
            candidate.publish(result.ledger)
    candidate = inspection(data, frp.Budget(work_units=required - 1))
    with pytest.raises(frp.Incomplete) as stopped:
        candidate.publish(candidate.candidate)
    assert (stopped.value.phase, stopped.value.operation, stopped.value.required) == (
        "publication",
        "submitted-read",
        required,
    )
    assert stopped.value.released == 0
    with pytest.raises(ValueError, match="consumed"):
        candidate.publish(candidate.candidate)
    with pytest.raises(TypeError, match="in-process"):
        pickle.dumps(inspection(data))


@pytest.mark.parametrize("parts", [[64], [32, 32], [1] * 64])
def test_transport_358_357_executes_real_meter_and_receipt_checks(parts):
    # The preparation fixture prices one structural pass at 177 units.
    data = bytes(range(64))
    for limit in (357, 358):
        meter = _work.Meter(frp.Budget(work_units=limit, evidence_bytes=64))
        meter.charge("structure", 177)
        chunks = iter(data[sum(parts[:i]) : sum(parts[: i + 1])] for i in range(len(parts)))
        checksum, _, _ = meter.stream("encoding", 64, chunks)
        meter.phase = "publication"
        frp._extents(meter, data, data, 64)
        meter.charge("structure", 177)
        frp._receipt(meter, data, checksum)
        meter.stream("encoding", 64, [data])
        if limit == 357:
            with pytest.raises(frp.Incomplete) as stopped:
                frp._compare(meter, data, data, checksum)
            assert stopped.value.operation == "submitted-read" and meter.spent == 357
        else:
            frp._compare(meter, data, data, checksum)
            assert meter.spent == 358


def test_caps_are_checked_before_decode_or_publication_reads(monkeypatch):
    data = authority()
    raw = encode(data)
    total = len(raw) + sum(map(len, ASSOCIATION))
    evaluated = inspection(data, frp.Budget(input_bytes=total))
    evidence = len(evaluated.candidate)
    full = inspection(data, frp.Budget(evidence_bytes=evidence))
    assert full.publish(full.candidate).ledger == evaluated.candidate
    with pytest.raises(frp.Incomplete, match="expected-evidence"):
        inspection(data, frp.Budget(evidence_bytes=evidence - 1))
    submitted = inspection(data, frp.Budget(evidence_bytes=evidence))
    staged = inspection(data, frp.Budget(evidence_bytes=evidence))

    def forbidden(*args, **kwargs):
        pytest.fail("Accessed content before its admission check")

    monkeypatch.setattr(_codec, "parse", forbidden)
    with pytest.raises(frp.Incomplete, match="authority-extent"):
        inspection(data, frp.Budget(input_bytes=total - 1))
    with pytest.raises(frp.Incomplete, match="arithmetic"):
        inspection(data, frp.Budget(arithmetic_bits=2047))
    with pytest.raises(frp.Incomplete, match="traversal"):
        inspection(data, frp.Budget(work_units=1))
    with pytest.raises(frp.Incomplete, match="submitted-evidence"):
        submitted.publish(submitted.candidate + b"x")
    with pytest.raises(frp.Incomplete, match="receipt-evidence"):
        staged.publish(staged.candidate, staged=staged.candidate + b"x")


@pytest.mark.parametrize("staged", [False, True])
def test_rehashed_or_corrupted_evidence_fails_publication(staged):
    evaluation = inspection(authority())
    original = evaluation.candidate
    corrupt = original.replace(b'"power_mw":"12"', b'"power_mw":"13"', 1)
    assert len(corrupt) == len(original) and corrupt != original
    with pytest.raises(ValueError, match="RECEIPT_MISMATCH" if staged else "SUBMISSION_MISMATCH"):
        evaluation.publish(original if staged else corrupt, staged=corrupt if staged else None)


@pytest.mark.parametrize(
    "source",
    [
        b'{"a":1,"a":2}',
        b'{"x":-0}',
        b'{"x":1e3}',
        b'{"x":1.0}',
        b'{"x":NaN}',
        b'{"x":9223372036854775808}',
        b'{"x":"\\u0041"}',
        b'{"x": 0}',
        b'{"x":"\n"}',
        b'{"x":' + b"[" * 13 + b"0" + b"]" * 13 + b"}",
    ],
)
def test_malformed_wire_tokens_rejected(source):
    with pytest.raises(ValueError):
        frp.evaluate(source)


@pytest.mark.parametrize(
    "case",
    [
        "duplicate-locator",
        "duplicate-component",
        "false-complete",
        "wrong-polarity",
        "cross-group-owner",
        "unknown-owner",
        "native",
        "negative-time",
        "out-of-chart",
        "same-source-conflict",
    ],
)
def test_authority_consistency(case):
    data = authority()
    first, second = data["owners"]
    if case == "duplicate-locator":
        second["locator"] = first["locator"]
    elif case == "duplicate-component":
        data["occurrences"][2].update(component_id="v-c1", reported_w=123)
    elif case == "false-complete":
        data["occurrences"][2]["reported_w"] = 0
    elif case == "wrong-polarity":
        data["comparison"]["modis_owner_ids"] = ["v"]
    elif case == "cross-group-owner":
        data["groups"].append({"id": "other", "owner_ids": ["m"]})
    elif case == "unknown-owner":
        data["occurrences"][0]["owner_id"] = "missing"
    elif case == "native":
        data["origin"] = "NATIVE"
    elif case == "negative-time":
        first["interval_us"] = [-1, 0]
    elif case == "out-of-chart":
        data["grid"].update(origin_m=[524288, 0])
    elif case == "same-source-conflict":
        data["occurrences"][1]["source_ref"] = data["occurrences"][0]["source_ref"]
    with pytest.raises(ValueError):
        inspection(data)


def test_component_alias_and_independent_association_custody():
    data = authority()
    alias = dict(data["occurrences"][1], id="ov1-repeat", source_ref="repeat")
    data["occurrences"].append(alias)
    repeated = json.loads(publication(data).ledger)
    assert repeated["owners"][1]["power_mw"] == "15"
    assert repeated["owners"][1]["attribution_gap_mw"] == "0"
    with pytest.raises(ValueError, match="digest mismatch"):
        frp.evaluate(encode(data), association=(ASSOCIATION[0] + b"x", ASSOCIATION[1]))
    zero = _science.difference_uncertainty(0, 0, 0, True)
    assert zero == ("AVAILABLE", "0")


def test_receipt_extent_and_work_reject_before_hashing_staged_bytes(monkeypatch):
    data = authority()
    reference = publication(data)
    before_receipt = sum(
        c.units
        for c in reference.execution.charges
        if c.operation in ("traversal", "structure")
        or (c.phase == "evaluation" and c.operation == "encoding")
    )
    pending = inspection(data, frp.Budget(work_units=before_receipt))
    calls = []
    original = _work.sha256

    def observed():
        calls.append("opened")
        return original()

    monkeypatch.setattr(_work, "sha256", observed)
    with pytest.raises(frp.Incomplete) as stopped:
        pending.publish(pending.candidate)
    assert stopped.value.operation == "receipt-read" and calls == []
    assert stopped.value.spent == before_receipt


def test_structural_rejection_precedes_scientific_integer_decode(monkeypatch):
    data = authority()
    data["owners"] = [data["owners"][0]] * 33

    def forbidden(*_):
        pytest.fail("Converted scientific integers before structural admission")

    monkeypatch.setattr(_codec, "materialize", forbidden)
    with pytest.raises(ValueError, match="count"):
        inspection(data)


def test_same_owner_covariance_and_known_collection_identity():
    data = authority()
    pre = publication(data)
    source = json.loads(pre.ledger)["owners"][0]
    weights = [
        Fraction(entry["weight"])
        for entry in [*source["cells"], source["unusable"], source["outside"]]
    ]
    variance = Fraction(source["variance_mw2"])
    # Sum of marginal terms and every off-diagonal covariance term.
    assert sum(variance * a * b for a, b in product(weights, repeat=2)) == variance
    data["owners"][0]["collection"] = "SYN-C2"
    changed = publication(data)
    assert changed.recipe_sha256 != pre.recipe_sha256
    assert json.loads(changed.ledger)["association"] == json.loads(pre.ledger)["association"]


@pytest.mark.parametrize(
    "edit",
    (
        {"unexpected": 81},
        {"unexpected": [{"nested": [81, 82, 83]}]},
        {"locator": {"asset_sha256": "a" * 64, "field": "w", "sample": [81, 82], "extra": 83}},
        {"locator": {"asset_sha256": "a" * 64, "field": "w", "sample": [81, 82, 83]}},
        {"interval_us": [81, [82, 83]]},
        {"power_w": {"nested": 81}},
        {"collection": 81},
        {"power_w": 9223372036854775808},
    ),
)
def test_unadmitted_owner_has_no_numeric_conversion(edit, monkeypatch):
    data = authority()
    # A malformed later owner must stop the conversion of earlier owners as well.
    data["owners"][1].update(edit)
    raw = encode(data)
    visited = []
    monkeypatch.setattr(_codec, "int", lambda value: visited.append(value), raising=False)
    with pytest.raises(ValueError):
        frp.evaluate(raw, association=ASSOCIATION)
    assert visited == []
    meter = _work.Meter(frp.Budget())
    meter.phase = "publication"
    with pytest.raises(ValueError):
        frp._admit(raw, ASSOCIATION, meter)
    assert visited == []


@pytest.mark.parametrize(
    "record",
    ("occurrence", "grid", "group", "covariance", "comparison", "policy", "association"),
)
def test_nonowner_nested_shape_rejection_precedes_conversion(record, monkeypatch):
    data = authority()
    if record == "occurrence":
        data["occurrences"][-1]["reported_w"] = [81, 82]
    elif record == "grid":
        data["grid"]["unusable_cells"] = [[81, [82]]]
    elif record == "group":
        data["groups"][0]["owner_ids"] = [["m", 81]]
    elif record == "covariance":
        data["covariances"][0]["pair"] = ["m", ["v", 81]]
    elif record == "comparison":
        data["comparison"]["modis_owner_ids"] = [81]
    elif record == "policy":
        data["policies"]["calibration"] = 81
    else:
        data["association"]["extra"] = 81
    visited = []
    monkeypatch.setattr(_codec, "int", lambda value: visited.append(value), raising=False)
    with pytest.raises(ValueError):
        inspection(data)
    assert visited == []


def test_publication_converts_only_retained_authority(monkeypatch):
    data = authority()
    raw = encode(data)
    observed = []
    parse = _codec.parse

    def capture(value):
        observed.append(value)
        return parse(value)

    monkeypatch.setattr(_codec, "parse", capture)
    pending = inspection(data)
    invalid_submitted = pending.candidate.replace(b'"difference_mw":"3"', b'"unapproved":81')
    assert invalid_submitted != pending.candidate
    with pytest.raises(ValueError, match="SUBMISSION_MISMATCH"):
        pending.publish(invalid_submitted)
    assert observed == [raw, raw]


@pytest.mark.parametrize(
    ("day", "stratum", "angle", "status", "fields"),
    [
        ("DAY", "DAY-demo-zenith-band", 11000, "ROLLUP_QUALIFIED", None),
        ("NIGHT", "DAY-demo-zenith-band", 10000, "ROLLUP_INCOMPATIBLE", ["day_night", "stratum"]),
        ("DAY", "NIGHT-demo-zenith-band", 10000, "ROLLUP_INCOMPATIBLE", ["day_night", "stratum"]),
        (None, "DAY-demo-zenith-band", 10000, "ROLLUP_COMPATIBILITY_UNKNOWN", ["day_night"]),
        ("UNKNOWN", "DAY-demo-zenith-band", 10000, "ROLLUP_COMPATIBILITY_UNKNOWN", ["day_night"]),
        ("DAY", "DAY-other-zenith-band", 10000, "ROLLUP_INCOMPATIBLE", ["stratum"]),
        ("DAY", "DAY-demo-zenith-band", None, "ROLLUP_COMPATIBILITY_UNKNOWN", ["view_angle_mdeg"]),
        ("DAY", "DAY-demo-zenith-band", 90001, "ROLLUP_COMPATIBILITY_UNKNOWN", ["view_angle_mdeg"]),
        ("DAY", "opaque", 10000, "ROLLUP_INCOMPATIBLE", ["stratum"]),
    ],
)
def test_rollup_reports_acquisition_context(day, stratum, angle, status, fields):
    data = authority()
    other = deepcopy(data["owners"][0])
    other.update(id="m-other", support_m=[2, 0, 4, 1], stratum=stratum, view_angle_mdeg=angle)
    other["locator"]["sample"] = [0, 2]
    if day is None:
        del other["day_night"]
    else:
        other["day_night"] = day
    data["owners"].append(other)
    data["groups"][0]["owner_ids"].append(other["id"])
    ledger = json.loads(publication(data).ledger)
    group = ledger["groups"][0]
    assert group["status"] == status
    assert group["total_mw"] == ("24" if fields is None else None)
    assert [owner["power_mw"] for owner in ledger["owners"][:2]] == ["12", "12"]
    if fields is not None:
        reported = set(group.get("differing_fields", ()))
        for detail in (*group.get("unresolved", ()), *group.get("conflicts", ())):
            assert detail["owner_id"] == other["id"]
            reported.update(detail["fields"])
        assert sorted(reported) == fields


def test_night_context_may_roll_up_when_consistent():
    data = authority()
    first = data["owners"][0]
    first.update(day_night="NIGHT", stratum="NIGHT-demo-zenith-band")
    other = deepcopy(first)
    other.update(id="m-other", support_m=[2, 0, 4, 1])
    other["locator"]["sample"] = [0, 2]
    data["owners"].append(other)
    data["groups"][0]["owner_ids"].append(other["id"])
    result = json.loads(publication(data).ledger)
    assert result["groups"][0]["total_mw"] == "24"
    assert result["comparisons"][0]["status"] == "DAY_NIGHT_MISMATCH"


@pytest.mark.parametrize(
    "field",
    (*_authority.KEY_FIELDS, "day_night", "view_angle_mdeg", "snapshot", "variance_w2"),
)
def test_optional_compatibility_unknowns_share_identity(field):
    outcomes = set()
    for spelling in ("absent", None, "UNKNOWN"):
        data = authority()
        owner = data["owners"][0]
        if field == "instrument":
            data["comparison"]["modis_owner_ids"] = []
            data["covariances"] = []
        if spelling == "absent":
            owner.pop(field)
        else:
            owner[field] = spelling
        outcomes.add(publication(data).ledger)
    assert len(outcomes) == 1


def test_known_context_has_distinct_recipe_and_immutable_association():
    data = authority()
    day = json.loads(publication(data).ledger)
    for owner in data["owners"]:
        owner.update(day_night="NIGHT", stratum="NIGHT-demo-zenith-band")
    night = json.loads(publication(data).ledger)
    assert day["recipe_sha256"] != night["recipe_sha256"]
    for field in ("association", "comparisons", "owners", "occurrences", "groups"):
        assert day[field] == night[field]


@pytest.mark.parametrize("malformed", [[81, 82, 83, 84, 85], [81, [82], 83, 84], {"x": 81}])
def test_malformed_support_never_converts_coordinates(malformed, monkeypatch):
    data = authority()
    data["owners"][0]["support_m"] = malformed
    converted = []

    materialize = _codec.materialize

    def capture(value):
        if type(value) is _codec.IntegerToken:
            converted.append(str(value))
        return materialize(value)

    monkeypatch.setattr(_codec, "materialize", capture)
    result = json.loads(publication(data).ledger)
    assert converted and set(converted).isdisjoint({"81", "82", "83", "84", "85"})
    affected, unaffected = result["owners"]
    assert affected["status"] == "SUPPORT_INVALID"
    assert affected["cells"] == [] and affected["power_mw"] is None
    assert affected["outside"] is None and affected["unusable"] is None
    assert unaffected == json.loads(golden("inclusive"))["owners"][1]


@pytest.mark.parametrize(
    ("qa", "context", "support"),
    product(
        ("PASS", "SATURATED"), ("DAY", "UNKNOWN"), ([0, 0, 2, 1], [0, 0, 2, 1, 9], [2, 0, 4, 1])
    ),
)
def test_corrected_paths_preserve_replay_and_work_boundary(qa, context, support):
    data = authority()
    data["owners"][0].update(qa=qa, day_night=context, support_m=support)
    expected = publication(data)
    required = expected.execution.spent
    data["owners"].reverse()
    data["occurrences"].reverse()
    replay = inspection(data, frp.Budget(work_units=required))
    assert replay.publish(replay.candidate).ledger == expected.ledger
    short = inspection(data, frp.Budget(work_units=required - 1))
    with pytest.raises(frp.Incomplete, match="submitted-read"):
        short.publish(short.candidate)
    ledger = json.loads(expected.ledger)
    owner = ledger["owners"][0]
    reason = (
        "QA_UNQUALIFIED"
        if qa != "PASS"
        else "SUPPORT_INVALID"
        if len(support) != 4
        else "QUALIFIED"
    )
    assert owner["status"] == reason
    if reason == "QUALIFIED":
        assert owner["power_mw"] == "12"
        assert ledger["groups"][0]["status"] == (
            "ROLLUP_QUALIFIED" if context == "DAY" else "ROLLUP_COMPATIBILITY_UNKNOWN"
        )
        if support[0] == 2:
            assert owner["outside"]["mw"] == "12"
    else:
        assert owner["cells"] == [] and owner["variance_mw2"] is None
    assert ledger["owners"][1] == json.loads(golden("inclusive"))["owners"][1]
