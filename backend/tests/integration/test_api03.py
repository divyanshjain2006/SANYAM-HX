"""Scoped grouped HTTP and persistence regression checks."""

from copy import deepcopy

import pytest

from backend.app.api.application import create_app
from backend.app.persistence.experiments import GRID, PRESET
from backend.app.persistence.grouped_budget import PHYSICAL_QUOTA, StorePermit
from backend.app.persistence.sqlite import StateConflict
from backend.app.services.experiments import Experiments
from backend.app.services.int01 import SyntheticVerification
from backend.tests.integration.test_api02 import DATASET, register, wire

ROUTE = "/api/v1/experiments"
KEY = {"Idempotency-Key": "fixed-grid-acceptance-test"}


@pytest.fixture
def context(tmp_path):
    env = SyntheticVerification(tmp_path / "group.sqlite3")
    register(env)
    lock = tmp_path / "writer"
    lock.touch(mode=0o600)
    info = lock.stat()
    grouped = Experiments(
        env.worker,
        StorePermit(lock, (info.st_dev, info.st_ino)),
        available_bytes=lambda: PHYSICAL_QUOTA,
        admit_allowed=lambda: True,
    )
    app = create_app(
        store=env.store, repository=env.catalog, methods=(env.method,), experiments=grouped
    )
    body = {
        "dataset_id": DATASET,
        "dataset_revision": env.store.revision(DATASET),
        "preset": PRESET,
        "grid": GRID,
    }
    return env, grouped, app, body


def test_default_boundary_and_fixed_admission(context):
    env, _, app, body = context
    default = env.application()
    assert wire(default, ROUTE, method="POST", body=body, headers=KEY).status_code == 409
    assert wire(app, ROUTE, method="POST", body=body, headers=KEY, trusted=False).status_code == 409

    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202, accepted.text
    location = accepted.headers["location"]
    assert wire(app, ROUTE, method="POST", body=body, headers=KEY).content == accepted.content

    inspected = wire(app, location)
    assert inspected.status_code == 200, inspected.text
    snapshot = inspected.json()
    assert snapshot["status"] == "PLANNED"
    assert snapshot["recipe_id"] == accepted.json()["recipe_id"]
    assert len({item["run_id"] for item in snapshot["members"]}) == 16
    baseline = snapshot["manifest"]["cells"][10]
    assert (baseline["ordinal"], baseline["distance_m"], baseline["time_s"]) == (11, 2_000, 1_800)
    assert all(member["scientific_result"] is None for member in snapshot["members"])
    assert env.store.pending(16) == ()
    with pytest.raises(StateConflict):
        env.worker.execute(snapshot["members"][0]["run_id"])

    stale = deepcopy(body)
    stale["dataset_revision"]["sha256"] = "f" * 64
    assert wire(app, ROUTE, method="POST", body=stale, headers=KEY).status_code == 409
    assert (
        wire(
            app,
            ROUTE,
            method="POST",
            body=stale,
            headers={"Idempotency-Key": "another-experiment-key"},
        ).status_code
        == 422
    )


def test_admission_rolls_back_all_members(context, monkeypatch):
    env, _, app, body = context
    original = env.store._insert_admission
    inserted = 0

    def fail_after_seven(*args, **kwargs):
        nonlocal inserted
        inserted += 1
        if inserted == 8:
            raise RuntimeError("synthetic interruption")
        return original(*args, **kwargs)

    monkeypatch.setattr(env.store, "_insert_admission", fail_after_seven)
    assert wire(app, ROUTE, method="POST", body=body, headers=KEY).status_code == 500
    with env.store.transaction() as db:
        for table in (
            "processing_runs",
            "experiments",
            "experiment_receipts",
            "experiment_members",
        ):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)


def test_complete_grid_and_verified_mixed_progress(context, tmp_path):
    from hashlib import sha256
    from itertools import product
    from time import monotonic

    from backend.scientific_core.matching.baseline import sensitivity_grid
    from backend.scientific_core import ScientificBundle, haversine_configuration

    from backend.app.services.experiment_compute import compute
    from backend.app.services.experiment_worker import GroupWorker, WorkerIdentity
    from backend.tests.scientific.alg01_fixtures import sensitivity_points, synthetic_bundle
    from backend.tests.scientific.alg01_reference import exhaustive

    env, grouped, app, body = context
    dataset = "dataset:grouped-grid"
    fixture = synthetic_bundle(sensitivity_points())
    register(env, dataset, bundle=fixture)
    body = body | {"dataset_id": dataset, "dataset_revision": env.store.revision(dataset)}

    class OfflineCompute:
        """Exercise the durable worker transitions while the Linux manager is absent."""

        identity = WorkerIdentity("offline-test-boot", "offline-test-invocation")

        def require_drained(self):
            pass

        def execute(self, claim, inputs, deadline, bind):
            bind({"invocation": claim.claim_id})
            return compute(inputs)

    lock = tmp_path / "reservation"
    lock.touch(mode=0o600)
    info = lock.stat()
    worker = GroupWorker(grouped, StorePermit(lock, (info.st_dev, info.st_ino)), OfflineCompute())
    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202, accepted.text
    target = accepted.headers["location"]
    for _ in range(15):
        claim = worker.claim(monotonic() + 8)
        assert claim is not None
        worker.execute(claim, monotonic() + 240)
    last = worker.claim(monotonic() + 8)
    assert last is not None
    mixed = wire(app, target, timeout=32)
    assert mixed.status_code == 200, mixed.text
    states = [row["result_state"] for row in mixed.json()["members"]]
    assert states == ["VERIFIED"] * 15 + ["PENDING"]
    worker.execute(last, monotonic() + 240)
    completed = wire(app, target, timeout=32)
    assert completed.status_code == 200, completed.text
    manifest = completed.json()
    assert manifest["status"] == "COMPLETED"
    assert wire(app, ROUTE, method="POST", body=body, headers=KEY).content == accepted.content

    runs = [row["run_id"] for row in manifest["members"]]
    controls = sensitivity_grid(
        ScientificBundle(fixture.to_dict(), fixture.artifacts),
        haversine_configuration(earth_radius_m=6_371_000, algorithm_version="alg-01-v1"),
        run_ids=runs,
    )
    endpoints = {}
    for member, cell, expected in zip(
        manifest["members"], manifest["manifest"]["cells"], controls, strict=True
    ):
        run_id = member["run_id"]
        with env.store.transaction() as db:
            data = db.execute(
                "SELECT content FROM run_artifacts WHERE run_id = ? AND ref = ?",
                (run_id, member["scientific_result"]["ref"]),
            ).fetchone()[0]
        import json

        assert sha256(data).hexdigest() == member["scientific_result"]["sha256"]
        observed = json.loads(data)
        controlled = expected.to_dict()
        assert observed["candidate_associations"] == controlled["candidate_associations"]
        assert observed["dispositions"] == controlled["dispositions"]
        distance, seconds = cell["distance_m"], cell["time_s"]
        edges = {
            (row["modis_observation_id"], row["viirs_observation_id"]): row
            for row in observed["candidate_associations"]
        }
        oracle = exhaustive(fixture.data, 6_371_000, distance, seconds)
        assert edges.keys() == oracle.keys()
        for pair, (metres, delta) in oracle.items():
            assert abs(edges[pair]["centroid_distance_m"] - metres) <= 2e-8
            assert edges[pair]["acquisition_delta_s"] == delta
        endpoints[distance, seconds] = set(edges)
    comparisons = [
        (left, right)
        for left, right in product(endpoints, repeat=2)
        if left != right and left[0] <= right[0] and left[1] <= right[1]
    ]
    assert len(comparisons) == 84
    assert all(endpoints[left] <= endpoints[right] for left, right in comparisons)

    with env.store.transaction(write=True) as db:
        db.execute("DROP TRIGGER immutable_run_artifacts_update")
        db.execute(
            "UPDATE run_artifacts SET content = ? WHERE run_id = ? AND ref = ?",
            (b"{}", runs[0], manifest["members"][0]["scientific_result"]["ref"]),
        )
    corrupted = wire(app, target, timeout=32)
    assert corrupted.status_code == 500
    assert "members" not in corrupted.json()


def test_writer_exclusion_and_late_committed_admission(context, monkeypatch):
    from contextlib import contextmanager
    from threading import Event, Thread

    from backend.app.persistence.grouped_budget import CommitUncertain

    env, grouped, app, body = context
    owner_has_permit = Event()
    owner_releases = Event()

    def held_writer():
        with grouped.permit.hold():
            with env.store.transaction(write=True) as db:
                assert db.execute("SELECT count(*) FROM experiments").fetchone() == (0,)
                owner_has_permit.set()
                assert owner_releases.wait(5)

    owner = Thread(target=held_writer)
    owner.start()
    try:
        assert owner_has_permit.wait(5)
        with env.store.transaction() as db:
            assert db.execute("SELECT count(*) FROM experiments").fetchone() == (0,)
        blocked = wire(app, ROUTE, method="POST", body=body, headers=KEY)
        assert blocked.status_code == 503, blocked.text
    finally:
        owner_releases.set()
        owner.join(5)
    assert not owner.is_alive()

    writer = grouped._admission_writer
    claim_count = 0

    @contextmanager
    def commit_ack_lost(*args):
        nonlocal claim_count
        with writer(*args) as db:
            yield db
        claim_count += 1
        if claim_count == 1:
            raise CommitUncertain("Synthetic lost commit acknowledgement.")

    with monkeypatch.context() as patch:
        patch.setattr(grouped, "_admission_writer", commit_ack_lost)
        first = wire(app, ROUTE, method="POST", body=body, headers=KEY)
        assert first.status_code == 503, first.text
    replayed = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert replayed.status_code == 202, replayed.text
    with env.store.transaction() as db:
        receipt, uri = db.execute("SELECT receipt, location FROM experiment_receipts").fetchone()
        assert (replayed.content, replayed.headers["location"]) == (receipt, uri)
        assert db.execute("SELECT count(*) FROM processing_runs").fetchone() == (16,)


def test_pending_group_cap_and_replay(context):
    _, _, app, body = context
    groups = []
    key = None
    for index in range(4):
        key = {"Idempotency-Key": f"distinct-active-group-{index}"}
        accepted = wire(app, ROUTE, method="POST", body=body, headers=key)
        assert accepted.status_code == 202, accepted.text
        groups.append(accepted.json())
    assert len({row["experiment_id"] for row in groups}) == 4
    assert len({row["recipe_id"] for row in groups}) == 1
    assert wire(app, ROUTE, method="POST", body=body, headers=KEY).status_code == 503
    assert wire(app, ROUTE, method="POST", body=body, headers=key).json() == groups[-1]


def test_capture_budget_is_problem_only(context, monkeypatch):
    from backend.app.services import experiments as service

    _, _, app, body = context
    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202, accepted.text
    monkeypatch.setattr(service, "CAPTURE_SECONDS", 0)
    outcome = wire(app, accepted.headers["location"])
    assert outcome.status_code == 503
    assert "members" not in outcome.json()


@pytest.mark.parametrize("outcome", ["lost-start", "populated", "clean"])
def test_controller_requires_ordered_job_and_domain_proof(outcome):
    from time import monotonic
    from types import SimpleNamespace

    from backend.app.services.experiment_controller import Controller

    calls = []
    controller = object.__new__(Controller)
    controller._ready = False
    controller.compute_unit = "synthetic-fixed.service"
    controller._mark = lambda clean: calls.append(("durable", clean))

    def issue_stop(_deadline):
        calls.append(("stop",))
        return b"stop"

    def wait_job(job, _deadline):
        calls.append(("job", job))
        return "done"

    def check_terminal(unit, _deadline):
        calls.append(("terminal", unit))

    controller.manager = SimpleNamespace(
        stop=issue_stop,
        wait_job=wait_job,
        require_terminal=check_terminal,
    )
    controller.slice = SimpleNamespace(
        kill=lambda: calls.append(("kill",)),
        empty=lambda: calls.append(("empty",)) or outcome != "populated",
    )
    if outcome == "clean":
        controller._drain(b"start", False, monotonic() + 2, force=True)
        assert controller._ready
        assert calls == [
            ("kill",),
            ("stop",),
            ("job", b"start"),
            ("job", b"stop"),
            ("stop",),
            ("kill",),
            ("job", b"stop"),
            ("terminal", "synthetic-fixed.service"),
            ("empty",),
            ("durable", True),
        ]
    else:
        with pytest.raises(RuntimeError):
            controller._drain(
                None if outcome == "lost-start" else b"start", False, monotonic() + 2, force=True
            )
        assert not controller._ready
        assert ("durable", True) not in calls


def _test_worker(grouped, tmp_path):
    from backend.app.services.experiment_compute import compute
    from backend.app.services.experiment_worker import GroupWorker, WorkerIdentity

    class OfflineCompute:
        identity = WorkerIdentity("test-boot", "test-invocation")
        drained = True

        def require_drained(self):
            from backend.app.persistence.grouped_budget import busy

            if not self.drained:
                raise busy()

        def execute(self, claim, inputs, deadline, bind):
            bind({"invocation": claim.claim_id})
            return compute(inputs)

        def stop(self):
            self.drained = True

    lock = tmp_path / "worker-reservation"
    lock.touch(mode=0o600)
    info = lock.stat()
    return GroupWorker(grouped, StorePermit(lock, (info.st_dev, info.st_ino)), OfflineCompute())


@pytest.mark.parametrize("committed", [True, False])
def test_uncertain_publication_preserves_committed_siblings(
    context, tmp_path, monkeypatch, committed
):
    from contextlib import contextmanager
    from time import monotonic

    from backend.app.persistence.grouped_budget import CommitUncertain
    from backend.app.services.errors import ProblemError

    env, grouped, app, body = context
    worker = _test_worker(grouped, tmp_path)
    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202
    first = worker.claim(monotonic() + 8)
    worker.execute(first, monotonic() + 240)
    claim = worker.claim(monotonic() + 8)
    worker.control.drained = False
    with pytest.raises(ProblemError, match="temporarily unavailable"):
        worker.recover()
    worker.control.drained = True
    attempt_writer = worker._settlement_writer

    def evidence():
        with env.store.transaction() as db:
            return (
                db.execute("SELECT receipt, location FROM experiment_receipts").fetchone(),
                db.execute(
                    "SELECT ref, content FROM run_artifacts WHERE run_id = ? ORDER BY ref",
                    (first.run_id,),
                ).fetchall(),
            )

    before = evidence()
    with grouped.permit.hold(), env.store.transaction(write=True):
        assert env.store.run(claim.run_id)["run"]["status"] == "RUNNING"
        with pytest.raises(ProblemError, match="temporarily unavailable"):
            worker.recover()

    # The intent commits first. Inject at the first settlement writer,
    # which atomically publishes the scientific evidence.
    writer_number = 0

    class Interrupted(Exception):
        pass

    @contextmanager
    def uncertain(deadline):
        nonlocal writer_number
        writer_number += 1
        publishing = writer_number == 1
        try:
            with attempt_writer(deadline) as db:
                yield db
                if publishing and not committed:
                    raise Interrupted()
        except Interrupted:
            raise CommitUncertain() from None
        if publishing:
            raise CommitUncertain()

    with monkeypatch.context() as patch:
        patch.setattr(worker, "_settlement_writer", uncertain)
        worker.execute(claim, monotonic() + 240)

    assert env.store.run(claim.run_id)["run"]["status"] == ("COMPLETED" if committed else "ABORTED")
    assert evidence() == before
    assert wire(app, ROUTE, method="POST", body=body, headers=KEY).content == accepted.content
    worker.cancel(claim)
    assert env.store.run(claim.run_id)["run"]["status"] == ("COMPLETED" if committed else "ABORTED")


def test_cancellation_wins_and_fences_original_claim(context, tmp_path):
    from time import monotonic

    from backend.app.persistence.results import AssociationOutput

    env, grouped, app, body = context
    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    worker._bind_compute(claim, {"invocation": claim.claim_id}, monotonic() + 2)
    worker.cancel(claim)
    with pytest.raises(StateConflict):
        worker.publish(claim, AssociationOutput((), ()), monotonic() + 3)
    assert env.store.run(claim.run_id)["run"]["status"] == "ABORTED"
    worker.recover()
    next_claim = worker.claim(monotonic() + 8)
    assert next_claim.generation > claim.generation
    assert next_claim.ordinal == 2


@pytest.mark.parametrize("total", [128, 129])
def test_registered_observation_boundary(tmp_path, total):
    from backend.app.persistence.experiments import InputLimit, check_input_bounds
    from backend.tests.scientific.alg01_fixtures import SyntheticPoint, synthetic_bundle

    env = SyntheticVerification(tmp_path / "bounds.db")
    points = [
        SyntheticPoint("MODIS" if i % 2 == 0 else "VIIRS", (0.0, 0.0), i) for i in range(total)
    ]
    register(env, bundle=synthetic_bundle(points))
    with env.store.transaction() as db:
        if total == 128:
            check_input_bounds(db, DATASET)
        else:
            with pytest.raises(InputLimit):
                check_input_bounds(db, DATASET)


def test_independent_group_budget_failures(context, monkeypatch):
    from backend.app.persistence import experiments as records
    from backend.app.services import experiments as service

    _, grouped, app, body = context
    with monkeypatch.context() as patch:
        patch.setattr(grouped, "available_bytes", lambda: service.LOW_WATER - 1)
        assert wire(app, ROUTE, method="POST", body=body, headers=KEY).status_code == 503
    for field in ("MAX_INPUT_FIELD_BYTES", "MAX_INPUT_FIELDS", "MAX_INPUT_BYTES"):
        with monkeypatch.context() as patch:
            patch.setattr(records, field, 1)
            assert wire(app, ROUTE, method="POST", body=body, headers=KEY).status_code == 422
    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202
    location = accepted.headers["location"]
    for module, field, limit in (
        (service, "VERIFY_SECONDS", 0),
        (service, "INSPECTION_SECONDS", 0),
        (service, "MAX_RESPONSE_BYTES", 1),
        (records, "MAX_VERIFY_BYTES", 1),
    ):
        with monkeypatch.context() as patch:
            patch.setattr(module, field, limit)
            blocked = wire(app, location)
            assert blocked.status_code == 503 and "members" not in blocked.json()
        assert wire(app, location).status_code == 200


def test_foreign_same_recipe_assignment_fails_anchor(context):
    env, _, app, body = context
    first = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    other = wire(
        app,
        ROUTE,
        method="POST",
        body=body,
        headers={"Idempotency-Key": "foreign-assignment-control"},
    )
    assert first.status_code == other.status_code == 202
    assert first.json()["recipe_id"] == other.json()["recipe_id"]
    victim = first.json()["experiment_id"]
    foreign = other.json()["experiment_id"]
    with env.store.transaction(write=True) as db:
        db.execute("DROP TRIGGER immutable_experiments_update")
        assignment = db.execute(
            "SELECT assignment, assignment_sha256 FROM experiments WHERE id = ?", (foreign,)
        ).fetchone()
        db.execute(
            "UPDATE experiments SET assignment = ?, assignment_sha256 = ? WHERE id = ?",
            (*assignment, victim),
        )
    for attempt in (
        wire(app, first.headers["location"]),
        wire(app, ROUTE, method="POST", body=body, headers=KEY),
    ):
        assert attempt.status_code == 500
        assert "members" not in attempt.json()


def test_exact_input_bytes_and_one_over(tmp_path):
    from backend.app.persistence.experiments import InputLimit, check_input_bounds
    from backend.app.persistence.grouped_budget import MAX_INPUT_BYTES
    from backend.scientific_core import ScientificBundle
    from backend.tests.scientific.alg01_fixtures import SyntheticPoint, synthetic_bundle

    fixture = synthetic_bundle(
        [SyntheticPoint("MODIS" if i % 2 == 0 else "VIIRS", (0.0, 0.0), i) for i in range(128)]
    )
    base_env = SyntheticVerification(tmp_path / "base.db")
    register(base_env, bundle=fixture)
    with base_env.store.transaction() as db:
        fields = [
            db.execute("SELECT detail, bundle FROM datasets WHERE id = ?", (DATASET,)).fetchone(),
            db.execute(
                "SELECT algorithm, version, evidence_ref FROM qualifications WHERE dataset_id = ?",
                (DATASET,),
            ).fetchone(),
            *db.execute(
                """SELECT m.dataset_id, m.observation_id, o.payload FROM dataset_observations m
                           JOIN observations o ON o.id = m.observation_id WHERE m.dataset_id = ?""",
                (DATASET,),
            ),
            *db.execute(
                "SELECT ref, content FROM dataset_artifacts WHERE dataset_id = ?", (DATASET,)
            ),
        ]
    original = sum(
        len(value if isinstance(value, bytes) else value.encode())
        for row in fields
        for value in row
    )
    for extra in (0, 1):
        data = fixture.to_dict()
        each, remainder = divmod(MAX_INPUT_BYTES - original + extra, 128)
        for index, row in enumerate(data["observations"]):
            row["standard_position_provenance"] += "x" * (each + (index < remainder))
        environment = SyntheticVerification(tmp_path / f"padded-{extra}.db")
        register(environment, bundle=ScientificBundle(data, fixture.artifacts))
        with environment.store.transaction() as db:
            if extra:
                with pytest.raises(InputLimit):
                    check_input_bounds(db, DATASET)
            else:
                check_input_bounds(db, DATASET)


def test_retention_ceiling_is_independent_of_active_groups(context):
    env, _, app, body = context
    for index in range(8):
        last_key = {"Idempotency-Key": f"retained-group-{index:02}"}
        accepted = wire(app, ROUTE, method="POST", body=body, headers=last_key)
        assert accepted.status_code == 202, accepted.text
        group = accepted.json()["experiment_id"]
        # Terminal fixture states isolate retention from compute and active-limit tests.
        with env.store.transaction(write=True) as db:
            run_ids = db.execute(
                "SELECT run_id FROM experiment_members WHERE experiment_id = ?", (group,)
            ).fetchall()
            for (run_id,) in run_ids:
                view = env.store._current(db, run_id, "PLANNED")
                env.worker._change(view, "ABORTED")
                env.store._write_transition(db, view)
    assert wire(app, ROUTE, method="POST", body=body, headers=KEY).status_code == 503
    replay = wire(app, ROUTE, method="POST", body=body, headers=last_key)
    assert replay.content == accepted.content


def test_publication_budget_rolls_back_outputs(context, tmp_path, monkeypatch):
    from time import monotonic

    from backend.app.persistence import grouped_budget

    env, grouped, app, body = context
    assert wire(app, ROUTE, method="POST", body=body, headers=KEY).status_code == 202
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    monkeypatch.setattr(grouped_budget, "MAX_VIEW_BYTES", 1)
    worker.execute(claim, monotonic() + 240)
    run = env.store.run(claim.run_id)["run"]
    assert run["status"] == "FAILED"
    assert run["outputs"] == []
    with env.store.transaction() as db:
        assert (
            db.execute("SELECT ref FROM run_artifacts WHERE run_id = ?", (claim.run_id,))
            .fetchone()[0]
            .startswith("int01-inputs:")
        )


@pytest.mark.parametrize(
    "mutation",
    [
        ("run_results", "UPDATE run_results SET payload = '{}' WHERE run_id = ?"),
        ("run_events", "DELETE FROM run_events WHERE run_id = ? AND status = 'COMPLETED'"),
        (
            "experiment_members",
            "UPDATE experiment_members SET config_id = 'wrong' WHERE run_id = ?",
        ),
    ],
)
def test_grouped_publication_evidence_is_required(context, tmp_path, mutation):
    from time import monotonic

    env, grouped, app, body = context
    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    assert claim is not None
    worker.execute(claim, monotonic() + 240)
    location = accepted.headers["location"]
    detail = wire(app, location)
    assert detail.status_code == 200
    assert detail.json()["members"][0]["result_state"] == "VERIFIED"

    table, update = mutation
    event = "delete" if update.startswith("DELETE") else "update"
    with env.store.transaction(write=True) as db:
        db.execute(f"DROP TRIGGER immutable_{table}_{event}")
        db.execute(update, (detail.json()["members"][0]["run_id"],))
    rejected = wire(app, location)
    assert rejected.status_code == 500
    assert rejected.headers["content-type"] == "application/json"
    problem = rejected.json()
    assert set(problem) == {"code", "message", "status", "request_id", "issues"}
    assert problem["code"] == "INTERNAL_ERROR" and problem["status"] == 500


def test_grouped_inspection_uses_one_snapshot_under_concurrent_publication(
    context, tmp_path, monkeypatch
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from time import monotonic

    from backend.app.services import experiments as inspection

    _, grouped, app, body = context
    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202
    worker = _test_worker(grouped, tmp_path)
    first = worker.claim(monotonic() + 8)
    assert first is not None
    worker.execute(first, monotonic() + 240)
    sibling = worker.claim(monotonic() + 8)
    assert sibling is not None
    location = accepted.headers["location"]
    captured, resume = Event(), Event()
    capture = inspection.capture

    def hold_snapshot(*args, **kwargs):
        snapshot = capture(*args, **kwargs)
        captured.set()
        assert resume.wait(12)
        return snapshot

    with monkeypatch.context() as scope, ThreadPoolExecutor(max_workers=1) as pool:
        scope.setattr(inspection, "capture", hold_snapshot)
        request = pool.submit(wire, app, location, timeout=24)
        try:
            assert captured.wait(5)
            busy = wire(app, location)
            assert busy.status_code == 503 and "members" not in busy.json()
            worker.execute(sibling, monotonic() + 240)
        finally:
            resume.set()
        original = request.result(timeout=24)
    assert original.status_code == 200
    members = original.json()["members"]
    assert [(row["run_status"], row["result_state"]) for row in members[:2]] == [
        ("COMPLETED", "VERIFIED"),
        ("RUNNING", "PENDING"),
    ]
    current = wire(app, location)
    assert current.status_code == 200
    assert current.json()["members"][0] == members[0]
    assert current.json()["members"][1]["result_state"] == "VERIFIED"
    assert wire(app, location).content == current.content
    replay = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert replay.content == accepted.content and replay.headers["location"] == location


def test_grouped_projection_reuse_preserves_exact_read_budget(context, tmp_path, monkeypatch):
    from contextlib import contextmanager
    from time import monotonic

    from backend.app.persistence import experiments as records

    _, grouped, app, body = context
    accepted = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert accepted.status_code == 202
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    assert claim is not None
    worker.execute(claim, monotonic() + 240)
    uri = accepted.headers["location"]
    detached = records.CapturedRows.detached
    work = 0

    @contextmanager
    def measure(snapshot, deadline):
        nonlocal work
        assert snapshot.projections[claim.run_id]
        work = snapshot.bytes
        with detached(snapshot, deadline) as db:
            cursor = db.cursor()
            cursor.row_factory = None
            assert cursor.execute(
                "SELECT count(*) FROM sqlite_master WHERE name = 'run_results'"
            ).fetchone() == (0,)
            account = db.row_factory

            def count(cursor, row):
                nonlocal work
                work += sum(
                    len(value) if isinstance(value, bytes) else len(str(value).encode())
                    for value in row
                )
                return account(cursor, row)

            db.row_factory = count
            yield db

    with monkeypatch.context() as probe:
        probe.setattr(records.CapturedRows, "detached", measure)
        expected = wire(app, uri)
        assert expected.status_code == 200
        assert expected.json()["members"][0]["result_state"] == "VERIFIED"

    monkeypatch.setattr(records, "MAX_VERIFY_BYTES", work)
    assert wire(app, uri).content == expected.content
    monkeypatch.setattr(records, "MAX_VERIFY_BYTES", work - 1)
    rejected = wire(app, uri)
    assert rejected.status_code == 503 and "members" not in rejected.json()
