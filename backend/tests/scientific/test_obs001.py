"""OBS-001 application-path gates and independent bounded science oracles."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
from itertools import combinations, combinations_with_replacement, permutations, product
import json
from pathlib import Path
from random import Random
from threading import Event

import pytest

from scientific_core.observation_opportunity import (
    OpportunityFailure,
    PublishedOpportunity,
    StagedOpportunity,
    publish_opportunity,
    stage_opportunity,
)
from scientific_core.observation_opportunity import _authority as provenance
from scientific_core.observation_opportunity import _geometry as geometry
from scientific_core.observation_opportunity import _publication as publication


pytestmark = pytest.mark.scientific
FIXTURE = json.loads((Path(__file__).parent / "fixtures/obs001_vectors.json").read_bytes())
GOLDEN = FIXTURE["golden_authority"]
REGISTRY_PIN = "c0594cc0149c52113dd8b88b585450a5c21590425142cf395e06746a90980881"
STAGE_LIMIT = 13466
PUBLICATION_LIMIT = 21162
STAGED_FENCE = 15290


def wire(data):
    return json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode(
        "ascii"
    )


def stage(data=GOLDEN, *, budget=STAGE_LIMIT + 500):
    result = stage_opportunity(wire(data), budget=budget)
    assert isinstance(result, StagedOpportunity), result
    return result


def publish(staged, data=GOLDEN, *, budget=PUBLICATION_LIMIT + 500, **overrides):
    defaults = {
        "staged_ledger": staged.ledger,
        "submitted_recipe": staged.recipe,
        "submitted_ledger": staged.ledger,
        "budget": budget,
    }
    return publish_opportunity(wire(data), **(defaults | overrides))


def reject(result, outcome, operation, phase=None):
    assert isinstance(result, OpportunityFailure)
    assert (result.outcome, result.operation) == (outcome, operation)
    if phase is not None:
        assert result.phase == phase
    assert not any(hasattr(result, name) for name in ("recipe", "ledger", "registry_sha256"))
    return result


@pytest.fixture(scope="module")
def staged():
    return stage()


@pytest.fixture(scope="module")
def registry():
    expected, size = provenance.registry_anchor()
    raw = provenance.read_registry(size)
    assert sha256(raw).hexdigest() == expected == REGISTRY_PIN
    data = provenance.decode_registry(raw)
    assert wire(data) == raw
    return provenance.registry_snapshot(data, expected)


def registered_inventory(registry, reference):
    inv = registry.inventories[reference]
    cert = registry.certificates_by_ref.get(inv.certificate_ref)
    rows = []
    for occurrence, raw_ref in inv.members:
        who, locator, code, box, time = registry.sources[raw_ref].row
        assert who == occurrence
        rows.append(
            {
                "occurrence": who,
                "locator": locator,
                "raw_code": code,
                "support_m": box,
                "interval_us": time,
                "raw_evidence_ref": raw_ref,
            }
        )
    return {
        **GOLDEN,
        "visit": inv.visit,
        "occurrences": rows,
        "inventory": {"complete": inv.complete, "evidence_ref": reference},
        "envelope_evidence_ref": inv.certificate_ref,
        "envelope_m": None if cert is None else cert.envelope,
    }


def test_golden_canonical_identity_and_ledger(staged):
    assert staged.work.spent == STAGE_LIMIT
    assert len(staged.recipe) == 1251 and len(staged.ledger) == 1188
    recipe = json.loads(staged.recipe)
    ledger = json.loads(staged.ledger)
    assert wire(recipe) == staged.recipe and wire(ledger) == staged.ledger
    assert recipe[4:6] == ["OBS-001-A1", REGISTRY_PIN]
    assert recipe[-1] == GOLDEN
    assert ledger["version"] == 2
    assert ledger["areas"] == {"FIRE_DETECTED": 8, "VALID_NON_DETECTION": 8}
    assert ledger["denominator_m2"] == ledger["qualified_m2"] == 16
    assert [
        (o["occurrence"], o["representative"], o["support_overlap_m2"])
        for o in ledger["occurrences"]
    ] == [("a", "a", 12), ("b", "a", 12), ("c", "c", 8), ("d", "c", 8)]
    assert sha256(staged.recipe).hexdigest() == (
        "884405c8f5212740c147a227694145893d55762c7ee5dbe34a4933cf53334df9"
    )
    assert sha256(staged.ledger).hexdigest() == (
        "4e31e0c879f593f84ff0ff72bd838920b263974f69474fea9074382b416f7abe"
    )
    assert ledger["recipe_sha256"] == sha256(staged.recipe).hexdigest()


@pytest.mark.parametrize("size", [1, 17, 63, 64, 127])
def test_work_limits_at_all_chunk_sizes(staged, size):
    # 5,843 setup + 2 × (1,790 admission + 5,829 derivation) +
    # 38 staged + 20 submitted recipe + 19 submitted ledger + 4 result.
    result = publish(staged, budget=PUBLICATION_LIMIT, chunk_size=size)
    assert isinstance(result, PublishedOpportunity)
    assert result.work.spent == PUBLICATION_LIMIT
    assert (result.recipe, result.ledger, result.registry_sha256) == (
        staged.recipe,
        staged.ledger,
        REGISTRY_PIN,
    )
    setup = [
        c.units
        for c in result.work.charges
        if not c.reserved and c.operation.startswith("registry-")
    ]
    assert setup == [2, 2, 177, 177, 1, 241, 418, 177, 4648]
    assert sum(setup) == 5843
    assert {
        c.operation: c.units
        for c in result.work.charges
        if not c.reserved and c.operation.startswith("submitted-")
    } == {
        "submitted-recipe-read": 20,
        "submitted-read": 19,
    }
    short = reject(
        publish(staged, budget=PUBLICATION_LIMIT - 1, chunk_size=size),
        publication.INCOMPLETE,
        "publication-result",
        "publication",
    )
    assert short.work.spent == PUBLICATION_LIMIT - 4 and short.required == PUBLICATION_LIMIT
    short_read = reject(
        publish(staged, budget=PUBLICATION_LIMIT - 5, chunk_size=size),
        publication.INCOMPLETE,
        "submitted-read",
        "publication",
    )
    assert short_read.work.spent == PUBLICATION_LIMIT - 4 - 19


def test_stage_and_registry_budgets_precede_operations(monkeypatch):
    reject(
        stage_opportunity(wire(GOLDEN), budget=STAGE_LIMIT - 1),
        publication.INCOMPLETE,
        "stage-result",
    )
    called = False

    def forbidden(*_):
        nonlocal called
        called = True
        raise AssertionError("registry parsed before its reservation")

    monkeypatch.setattr(provenance, "decode_registry", forbidden)
    bad = reject(
        stage_opportunity(wire(GOLDEN), budget=599), publication.INCOMPLETE, "registry-parse"
    )
    assert bad.work.spent == 359 and not called


def test_corrupt_staged_data_precedes_replay_builders(staged, monkeypatch):
    calls = []
    original = provenance.recipe_from_authority

    def capture(authority):
        calls.append(authority)
        return original(authority)

    monkeypatch.setattr(provenance, "recipe_from_authority", capture)
    bad = reject(
        publish(staged, staged_ledger=b"!" + staged.ledger[1:]),
        "RECEIPT_MISMATCH",
        "staged-integrity",
        "publication",
    )
    assert bad.work.spent == STAGED_FENCE and len(calls) == 1
    assert not any(
        c.phase == "publication" and c.operation in {"geometry", "recipe-plan"}
        for c in bad.work.charges
    )


def test_both_cross_target_artifact_substitutions(staged):
    target = {**GOLDEN, "target_m": [0, 0, 3, 4]}
    other = stage(target)
    assert json.loads(other.ledger)["denominator_m2"] == 12
    assert json.loads(other.ledger)["areas"] == {"FIRE_DETECTED": 4, "VALID_NON_DETECTION": 8}
    for data, expected, stale in ((GOLDEN, staged, other), (target, other, staged)):
        reject(
            publish(expected, data, submitted_recipe=stale.recipe, submitted_ledger=stale.ledger),
            "SUBMISSION_MISMATCH",
            "submitted-recipe-read",
            "publication",
        )
        linked_stale = wire(
            {**json.loads(stale.ledger), "recipe_sha256": sha256(expected.recipe).hexdigest()}
        )
        reject(
            publish(expected, data, submitted_ledger=linked_stale),
            "SUBMISSION_MISMATCH",
            "submitted-read",
            "publication",
        )
    reject(publish(staged, replay_authority=wire(target)), "RECIPE_MISMATCH", "recipe-hash")


@pytest.mark.parametrize(
    "case",
    [
        "fire",
        "complete",
        "omission",
        "unknown-ref",
        "conflicting-duplicate",
        "missing-cert",
        "wrong-cert",
        "qa",
        "time",
        "support",
    ],
)
def test_unverified_science_rejected_in_both_phases(staged, case):
    candidate = deepcopy(GOLDEN)
    rows = candidate["occurrences"]
    if case == "fire":
        for row in rows:
            if row["locator"] == "p2":
                row["raw_code"] = "CLEAR"
        reason = "SOURCE_CONTENT_MISMATCH"
    elif case == "complete":
        candidate["inventory"]["complete"] = False
        reason = "INVENTORY_COMPLETENESS_MISMATCH"
    elif case == "omission":
        rows.pop()
        reason = "INVENTORY_CONTENT_MISMATCH"
    elif case == "unknown-ref":
        rows[0]["raw_evidence_ref"] = "caller-data"
        reason = "SOURCE_PROVENANCE_UNKNOWN"
    elif case == "conflicting-duplicate":
        rows.append({**rows[0], "raw_code": "FIRE"})
        reason = "OCCURRENCE_CONFLICT"
    elif case == "missing-cert":
        candidate.pop("envelope_evidence_ref")
        reason = "CERTIFICATE_REQUIRED"
    elif case == "wrong-cert":
        candidate["envelope_evidence_ref"] = "fixture-envelope-2"
        reason = "CERTIFICATE_VISIT_MISMATCH"
    elif case == "qa":
        rows[0]["quality"] = "caller-qa"
        reason = "SOURCE_CONTENT_MISMATCH"
    else:
        field, value = ("interval_us", [16, 16]) if case == "time" else ("support_m", [1, 0, 4, 4])
        for row in rows[:2]:
            row[field] = value
        reason = "SOURCE_CONTENT_MISMATCH"

    forged_recipe = wire([*json.loads(staged.recipe)[:-1], candidate])
    forged = wire({**json.loads(staged.ledger), "recipe_sha256": sha256(forged_recipe).hexdigest()})
    arguments = {"submitted_recipe": forged_recipe, "submitted_ledger": forged}
    reject(publish(staged, candidate, **arguments), reason, "provenance", "evaluation")
    reject(
        publish(staged, replay_authority=wire(candidate), **arguments),
        reason,
        "provenance",
        "publication",
    )


@pytest.mark.parametrize(
    ("reference", "areas"),
    [
        ("fixture-inventory-1", {"FIRE_DETECTED": 8, "VALID_NON_DETECTION": 8}),
        ("fixture-inventory-2", {"FIRE_DETECTED": 8, "VALID_NON_DETECTION": 8}),
        ("fixture-inventory-revised", {"VALID_NON_DETECTION": 16}),
        ("fixture-inventory-unknown", {"UNKNOWN": 16}),
        ("fixture-inventory-empty", {"OUTSIDE_SWATH": 16}),
    ],
)
def test_registered_inventories_publish(registry, reference, areas):
    data = registered_inventory(registry, reference)
    result = publish(stage(data), data)
    assert isinstance(result, PublishedOpportunity)
    assert json.loads(result.ledger)["areas"] == areas


def test_unknown_spellings_coalesce_in_full_publication(registry):
    data = registered_inventory(registry, "fixture-inventory-unknown")
    expected = stage(data)
    omitted = deepcopy(data)
    del omitted["envelope_m"], omitted["envelope_evidence_ref"]
    del omitted["occurrences"][0]["support_m"], omitted["occurrences"][0]["interval_us"]
    marker = deepcopy(data)
    marker["envelope_m"] = "UNKNOWN"
    marker["occurrences"][0].update(support_m="UNKNOWN", interval_us="UNKNOWN")
    for replay in (omitted, marker):
        result = publish(expected, data, replay_authority=wire(replay))
        assert isinstance(result, PublishedOpportunity)
        assert (result.recipe, result.ledger) == (expected.recipe, expected.ledger)
        assert json.loads(result.ledger)["qualified_m2"] == 0


def test_all_48_permutations_replay_byte_identically(staged):
    count = 0
    for rows, shapes in product(
        permutations(GOLDEN["occurrences"]), permutations(GOLDEN["envelope_m"])
    ):
        result = publish(
            staged, replay_authority=wire({**GOLDEN, "occurrences": rows, "envelope_m": shapes})
        )
        assert isinstance(result, PublishedOpportunity)
        assert (result.recipe, result.ledger) == (staged.recipe, staged.ledger)
        count += 1
    assert count == 48


def test_rebinding_after_capture_and_atomic_cancellation(staged, monkeypatch):
    raw = wire(GOLDEN)
    holder = [raw]
    started, released = Event(), Event()
    decoded, admitted = [], []
    decoder = provenance.decode_authority
    verifier = provenance.admit_fixture_authority

    def capture(source):
        decoded.append(source)
        return decoder(source)

    def hold(data, snapshot):
        admitted.append(snapshot)
        if len(admitted) == 1:
            started.set()
            assert released.wait(5)
        return verifier(data, snapshot)

    monkeypatch.setattr(provenance, "decode_authority", capture)
    monkeypatch.setattr(provenance, "admit_fixture_authority", hold)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(
            lambda: publish_opportunity(
                holder[0],
                staged_ledger=staged.ledger,
                submitted_recipe=staged.recipe,
                submitted_ledger=staged.ledger,
                budget=PUBLICATION_LIMIT,
            )
        )
        try:
            assert started.wait(5)
            holder[0] = wire({**GOLDEN, "target_m": [0, 0, 1, 4]})
        finally:
            released.set()
        assert isinstance(pending.result(timeout=5), PublishedOpportunity)
    assert len(decoded) == len(admitted) == 2
    assert decoded[0] is raw and decoded[1] is raw and admitted[0] is admitted[1]
    reject(
        publish(staged, replay_authority=bytearray(raw)),
        "IMMUTABLE_BYTES_REQUIRED",
        "authority-extent",
    )
    event = Event()
    event.set()
    reject(publish(staged, cancel=event), "INTERRUPTED", "registry-anchor")


def test_registry_identity_corruption_rejected_in_actual_entry_paths(staged, tmp_path, monkeypatch):
    raw = provenance.TRUSTED_REGISTRY_PATH.read_bytes()
    path = tmp_path / "trusted-registry.json"
    altered = raw.replace(b'"FIRE"', b'"NONE"', 1)
    assert len(altered) == len(raw) and altered != raw
    path.write_bytes(altered)
    (tmp_path / "SHA256SUMS").write_text(f"{sha256(altered).hexdigest()}  trusted-registry.json\n")
    monkeypatch.setattr(provenance, "TRUSTED_REGISTRY_PATH", path)
    for result in (stage_opportunity(wire(GOLDEN), budget=STAGE_LIMIT), publish(staged)):
        rejected = reject(result, "REGISTRY_IDENTITY_MISMATCH", "registry-identity")
        assert rejected.work.spent == 359
    path.write_bytes(raw[:-1])
    reject(publish(staged), "REGISTRY_EXTENT_MISMATCH", "registry-read")


def test_same_registry_snapshot_retained_after_file_replacement(staged, tmp_path, monkeypatch):
    raw = provenance.TRUSTED_REGISTRY_PATH.read_bytes()
    path = tmp_path / "trusted-registry.json"
    path.write_bytes(raw)
    alternate = tmp_path / "replacement.json"
    alternate.write_bytes(raw.replace(b'"FIRE"', b'"NONE"', 1))
    monkeypatch.setattr(provenance, "TRUSTED_REGISTRY_PATH", path)
    original = provenance.admit_fixture_authority
    snapshots = []

    def replace_after_capture(data, snapshot):
        snapshots.append(snapshot)
        if len(snapshots) == 1:
            alternate.replace(path)
        return original(data, snapshot)

    monkeypatch.setattr(provenance, "admit_fixture_authority", replace_after_capture)
    assert isinstance(publish(staged), PublishedOpportunity)
    assert len(snapshots) == 2 and snapshots[0] is snapshots[1]
    reject(publish(staged), "REGISTRY_IDENTITY_MISMATCH", "registry-identity")
    assert len(snapshots) == 2


def test_shadow_registry_is_outside_the_selected_package(staged, tmp_path):
    # Use inert import traps and a protected package selected in an isolated interpreter.
    import subprocess
    import sys

    for name in ("trusted_provenance", "verify_reference"):
        (tmp_path / f"{name}.py").write_text(
            "raise AssertionError('unexpected fixture module import')\n"
        )
    data = tmp_path / "authority.json"
    data.write_bytes(wire(GOLDEN))
    command = """
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
from scientific_core.observation_opportunity import stage_opportunity, StagedOpportunity
staged = stage_opportunity(Path(sys.argv[2]).read_bytes(), budget=13466)
assert isinstance(staged, StagedOpportunity)
assert 'trusted_provenance' not in sys.modules and 'verify_reference' not in sys.modules
sys.stdout.buffer.write(staged.recipe)
"""
    process = subprocess.run(
        [sys.executable, "-I", "-B", "-c", command, str(tmp_path), str(data)],
        capture_output=True,
        check=True,
    )
    assert process.stdout == staged.recipe


def _points(rect):
    return {(x, y) for x in range(rect[0], rect[2]) for y in range(rect[1], rect[3])}


def _clock(interval, query):
    if interval is None:
        return "UNKNOWN"
    if interval[0] > interval[1]:
        return "INVALID"
    samples = set(range(interval[0], interval[1] + 1))
    inside = samples.intersection(range(query[0], query[1]))
    if not inside:
        return "OUT"
    return "IN" if inside == samples else "UNRESOLVED"


def _cell_oracle(case, target, window):
    # Independent integer unit-square enumeration for the bounded test coordinates.
    covered = None if case["envelope"] is None else set().union(*map(_points, case["envelope"]))
    regions = {}
    for _, _, code, rect, interval in case["rows"]:
        time = _clock(interval, window)
        if code == "DETECTION_ONLY" or rect is None or time == "OUT":
            continue
        labels = {
            "CLEAR": "VALID_NON_DETECTION",
            "FIRE": "FIRE_DETECTED",
            "CLOUD": "CLOUD_OBSCURED",
            "UNQUALIFIED": "UNQUALIFIED",
            "INVALID": "INVALID_OBSERVATION",
            "DELETED": "INVALID_OBSERVATION",
            "MISSING": "MISSING_OBSERVATION",
            "UNKNOWN": "UNKNOWN",
        }
        for cell in _points(rect):
            regions.setdefault(cell, set()).add(labels[code] if time == "IN" else "UNKNOWN")
    result = {}
    for cell in _points(target):
        hits = regions.get(cell, set())
        if "FIRE_DETECTED" in hits:
            label = "FIRE_DETECTED"
        elif "VALID_NON_DETECTION" in hits:
            label = "VALID_NON_DETECTION"
        elif len(hits) == 1:
            label = next(iter(hits))
        elif not hits and covered is not None and cell not in covered:
            label = "OUTSIDE_SWATH"
        else:
            label = "UNKNOWN"
        result[label] = result.get(label, 0) + 1
    return result


@pytest.mark.parametrize("case", FIXTURE["cases"], ids=lambda case: case["id"])
def test_hand_geometry_against_frozen_and_independent_areas(case, registry):
    # These cases exercise the scientific kernel. Trusted publication is covered separately.
    certificate = registry.certificates.get(case["id"])
    payload = {k: case[k] for k in ("rows", "complete", "envelope")}
    payload["visit"] = GOLDEN["visit"] if certificate is None else certificate.visit
    payload["envelope_evidence_ref"] = None if certificate is None else certificate.ref
    certificates = () if certificate is None else (certificate,)
    if "reject" in case:
        with pytest.raises(ValueError, match=f"^{case['reject']}$"):
            provenance.validate(
                payload, FIXTURE["target"], FIXTURE["window_us"], certificates=certificates
            )
        return
    authority = provenance.validate(
        payload, FIXTURE["target"], FIXTURE["window_us"], certificates=certificates
    )
    ledger = geometry.area_ledger(authority)
    assert (ledger["areas"], ledger["exact"]) == (case["areas"], case["exact"])
    assert ledger["areas"] == FIXTURE["qgis_hand_areas"][case["id"]]
    assert ledger["areas"] == _cell_oracle(case, FIXTURE["target"], FIXTURE["window_us"])
    if case["id"] in FIXTURE["zero_coverage"]:
        assert ledger["qualified_m2"] == 0 and "VALID_NON_DETECTION" not in ledger["areas"]


def test_512_generated_exact_geometry_cases(registry):
    # Replay the prepared seeded generator, with a separate area oracle.
    generator = Random(20261227)
    rectangles = [
        (x0, y0, x1, y1)
        for x0, x1 in combinations_with_replacement(range(-2, 6), 2)
        for y0, y1 in combinations_with_replacement(range(-2, 6), 2)
        if x0 < x1 and y0 < y1
    ]
    codes = ("FIRE", "CLEAR", "CLOUD", "UNQUALIFIED", "INVALID", "DELETED", "MISSING", "UNKNOWN")
    target, window = FIXTURE["target"], FIXTURE["window_us"]
    for i in range(512):
        cert = registry.certificates["generated"] if i % 2 else None
        case = {
            "visit": cert.visit if cert else GOLDEN["visit"],
            "envelope": cert.envelope if cert else None,
            "envelope_evidence_ref": cert.ref if cert else None,
            "complete": bool(i % 3),
            "rows": [
                [
                    f"r{j}",
                    f"p{j}",
                    generator.choice(codes),
                    generator.choice(rectangles),
                    generator.choice(([10, 19], [9, 10], [20, 20], None)),
                ]
                for j in range(i % 7)
            ],
        }
        authority = provenance.validate(case, target, window, certificates=(cert,) if cert else ())
        result = geometry.area_ledger(authority)
        assert result["areas"] == _cell_oracle(case, target, window), i
        assert sum(result["areas"].values()) == result["denominator_m2"]


def test_1620_time_windows_with_independent_sampling_oracle():
    cases = list(product(combinations_with_replacement(range(9), 2), combinations(range(9), 2)))
    assert len(cases) == 1620
    for interval, window in cases:
        assert geometry.timing(interval, window) == _clock(interval, window)


def test_snapshot_admission_rejects_malformed_bytes_before_science(staged, monkeypatch):
    original = provenance.admit_fixture_authority
    calls = []

    def capture(*args):
        calls.append(args)
        return original(*args)

    monkeypatch.setattr(provenance, "admit_fixture_authority", capture)
    original_bytes = wire(GOLDEN)
    invalid = (
        (bytearray(original_bytes), "IMMUTABLE_BYTES_REQUIRED", "authority-extent"),
        (b" " * 65537, publication.INCOMPLETE, "authority-extent"),
        (b'{"origin":"SYNTHETIC",' + original_bytes[1:], "AUTHORITY_DUPLICATE_FIELD", "traversal"),
        (b"[" * 13 + b"0" + b"]" * 13, "AUTHORITY_NESTING_INVALID", "traversal"),
        (
            original_bytes.replace(b'"target_m":[0,0,4,4]', b'"target_m":[0,0,1e100000,4]'),
            "AUTHORITY_NUMBER_INVALID",
            "traversal",
        ),
    )
    for raw, reason, operation in invalid:
        if type(raw) is bytes:
            assert raw != original_bytes
        reject(stage_opportunity(raw, budget=STAGE_LIMIT + 500), reason, operation)
    assert not calls
    reject(
        publish(staged, submitted_ledger=b" " * (4194304 + 1)),
        publication.INCOMPLETE,
        "submitted-extent",
        "publication",
    )
    assert len(calls) == 1


def test_cancellation_releases_reserved_stream_work(staged, monkeypatch):
    cancel = Event()
    real_hash = sha256

    class InterruptOnFirstStreamChunk:
        def __init__(self, *args):
            self.hash = real_hash(*args)

        def update(self, data):
            self.hash.update(data)
            cancel.set()

        def digest(self):
            return self.hash.digest()

        def hexdigest(self):
            return self.hash.hexdigest()

    monkeypatch.setattr(publication, "sha256", InterruptOnFirstStreamChunk)
    stopped = reject(publish(staged, cancel=cancel), "INTERRUPTED", "staged-read", "publication")
    assert stopped.work.released == 36 and stopped.work.spent == STAGED_FENCE - 36
    assert not any(
        c.phase == "publication" and c.operation == "geometry" for c in stopped.work.charges
    )


def test_inventory_source_ref_is_bound_to_its_visit(staged, registry):
    other = registered_inventory(registry, "fixture-inventory-2")
    other["occurrences"][0]["raw_evidence_ref"] = GOLDEN["occurrences"][0]["raw_evidence_ref"]
    reject(publish(staged, other), "SOURCE_VISIT_MISMATCH", "provenance", "evaluation")
    reject(
        publish(staged, replay_authority=wire(other)),
        "SOURCE_VISIT_MISMATCH",
        "provenance",
        "publication",
    )
