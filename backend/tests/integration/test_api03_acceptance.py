"""Offline acceptance cases for the reviewed grouped API and storage limits."""

import multiprocessing
import sqlite3
from contextlib import closing, contextmanager
from copy import deepcopy
from dataclasses import replace
from time import monotonic
from types import SimpleNamespace

import pytest

from backend.app.api.application import create_app
from backend.app.persistence import grouped_budget
from backend.app.persistence.experiments import CELLS, recipe, stored_bytes
from backend.app.persistence.grouped_budget import CommitUncertain, StorePermit, TaskBudget
from backend.app.services import experiments as experiment_service
from backend.app.services.errors import ProblemError
from backend.app.services.experiments import Experiments
from backend.app.services.int01 import SyntheticVerification
from backend.scientific_core import ScientificBundle, load_synthetic_bundle
from backend.tests.integration.test_api02 import DATASET, register
from backend.tests.integration.test_api03 import KEY, ROUTE, _test_worker, wire
from backend.tests.integration.test_api03 import context as context
from backend.tests.integration.test_int01_execution import _config
from backend.tests.scientific.alg01_fixtures import SyntheticPoint, synthetic_bundle


def _post(app, body, key=KEY):
    return wire(app, ROUTE, method="POST", body=body, headers=key)


def _new_key(name):
    return {"Idempotency-Key": "api03-acceptance-" + name}


def test_e03_recipe_order_revision_environment_and_version(context, tmp_path, monkeypatch):
    env, grouped, app, body = context
    first = _post(app, body)
    assert first.status_code == 202
    reordered = dict(reversed(list(body.items())))
    assert _post(app, reordered).content == first.content
    reference = wire(app, first.headers["location"]).json()["manifest"]
    assert recipe(reference) == first.json()["recipe_id"]
    assert recipe(dict(reversed(list(reference.items())))) == recipe(reference)
    assert [entry["ordinal"] for entry in reference["cells"]] == list(range(1, 17))
    assert recipe(reference | {"version": "test-only-v2"}) != recipe(reference)

    another = SyntheticVerification(tmp_path / "another-revision.db")
    fixture = synthetic_bundle(
        [SyntheticPoint("MODIS", (0, 0), 0), SyntheticPoint("VIIRS", (0, 0), 0)]
    )
    register(another, bundle=fixture)
    revised = body | {"dataset_revision": another.store.revision(DATASET)}
    alternate = Experiments(
        another.worker,
        grouped.permit,
        available_bytes=grouped.available_bytes,
        admit_allowed=lambda: True,
    )
    manifest, *_ = alternate._plan(revised, monotonic() + 8)
    assert manifest["dataset_id"] == reference["dataset_id"]
    assert manifest["dataset_revision"]["sha256"] != reference["dataset_revision"]["sha256"]
    assert recipe(manifest) != recipe(reference)
    for replacement in (
        replace(env.method, source_commit="b" * 40),
        replace(
            env.method,
            dependency_versions=tuple(
                (name, version + ".test") for name, version in env.method.dependency_versions
            ),
        ),
    ):
        with monkeypatch.context() as runtime:
            runtime.setitem(
                env.worker.methods, (env.method.algorithm, env.method.version), replacement
            )
            current, *_ = grouped._plan(body, monotonic() + 8)
        assert recipe(current) != recipe(reference)
        assert current["cells"] == reference["cells"]


@pytest.mark.parametrize(
    ("kind", "issue"),
    [
        ("geometry", "MISSING_REQUIRED_GEOMETRY"),
        ("product", "INCOMPATIBLE_PRODUCT_PAIR"),
    ],
)
def test_e04_incompatible_science_fails_before_group_insert(context, kind, issue):
    env, _, app, body = context
    dataset = f"dataset:api03-incompatible-{kind}"
    if kind == "geometry":
        register(
            env,
            dataset,
            bundle=synthetic_bundle(
                [
                    SyntheticPoint("MODIS", (0, 0), 0),
                    SyntheticPoint("VIIRS", None, 0),
                ]
            ),
        )
    else:
        source = load_synthetic_bundle()
        graph = source.to_dict()
        graph["products"] = [p for p in graph["products"] if p["instrument"] == "MODIS"]
        descriptors = {p["descriptor_id"] for p in graph["products"]}
        graph["observations"] = [
            o for o in graph["observations"] if o["descriptor_id"] in descriptors
        ]
        selected = {o["observation_id"] for o in graph["observations"]}
        for section in ("geometries", "qc_results"):
            graph[section] = [row for row in graph[section] if row["observation_id"] in selected]
        for section in ("candidate_associations", "dispositions", "identity_assessments"):
            graph[section] = []
        graph["runs"] = [r for r in graph["runs"] if r["purpose"] != "ASSOCIATION"]
        detail = deepcopy(env.catalog.dataset("dataset:synthetic-006").detail)
        detail["item"].update(id=dataset, product_descriptor_ids=sorted(descriptors))
        env.register_fixture(detail, ScientificBundle(graph, source.artifacts))
    result = _post(
        app, body | {"dataset_id": dataset, "dataset_revision": env.store.revision(dataset)}
    )
    assert result.json()["code"] == issue, result.text
    with env.store.transaction() as db:
        assert db.execute("SELECT count(*) FROM processing_runs").fetchone() == (0,)
    assert _post(app, body).status_code == 202


def test_e04_duplicate_cell_rejects_without_admission(context, monkeypatch):
    env, _, app, body = context
    monkeypatch.setattr(experiment_service, "CELLS", CELLS[:-1] + (CELLS[-2],))

    def must_not_insert(*args, **kwargs):
        pytest.fail("An invalid grid entered the admission writer.")

    monkeypatch.setattr(env.store, "_insert_admission", must_not_insert)
    assert _post(app, body).status_code == 500
    with env.store.transaction() as db:
        for table in (
            "processing_runs",
            "run_events",
            "run_artifacts",
            "run_results",
            "experiments",
            "experiment_members",
            "experiment_receipts",
        ):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)


def _held_admission(filename, lock, body, before_commit, release):
    env = SyntheticVerification(filename)
    info = lock.stat()
    grouped = Experiments(
        env.worker,
        StorePermit(lock, (info.st_dev, info.st_ino)),
        available_bytes=lambda: grouped_budget.PHYSICAL_QUOTA,
        admit_allowed=lambda: True,
    )
    original = grouped._admission_writer

    def pause(statement):
        if statement == "COMMIT":
            before_commit.set()
            if not release.wait(20):
                raise RuntimeError("The test did not release COMMIT.")

    @contextmanager
    def instrument(*args):
        with original(*args) as db:
            yield db
            db.set_trace_callback(pause)

    grouped._admission_writer = instrument
    grouped.admit(body, KEY["Idempotency-Key"])


def test_e04_e05_exact_writer_death_before_commit(context):
    env, grouped, app, body = context
    mp = multiprocessing.get_context("spawn")
    entered, release = mp.Event(), mp.Event()
    child = mp.Process(
        target=_held_admission,
        args=(
            env.store.filename,
            grouped.permit.path,
            body,
            entered,
            release,
        ),
    )
    child.start()
    pid = child.pid
    try:
        assert entered.wait(7), child.exitcode
        with env.store.transaction() as db:
            assert db.execute("SELECT count(*) FROM experiments").fetchone() == (0,)
            assert db.execute("SELECT count(*) FROM processing_runs").fetchone() == (0,)
        assert _post(app, body).status_code == 503
    finally:
        if child.is_alive():
            child.kill()
        child.join(5)
        assert child.exitcode == -9
        child.close()
    assert _post(app, body).status_code == 503

    def prove_exit(owner):
        assert owner["boot"] == "offline" and owner["invocation"].partition(":")[0] == str(pid)

    grouped.prove_admission_owner = prove_exit
    assert _post(app, body).status_code == 503  # Reconcile the old attempt first.
    grouped.prove_admission_owner = None  # The next attempt belongs to this live process.
    accepted = _post(app, body)
    assert accepted.status_code == 202
    reopened = create_app(
        store=env.store, repository=env.catalog, methods=(env.method,), experiments=grouped
    )
    same_key = _post(reopened, body)
    assert same_key.status_code == 202 and same_key.content == accepted.content
    assert same_key.headers["location"] == accepted.headers["location"]
    with env.store.transaction() as db:
        assert db.execute("SELECT count(*) FROM processing_runs").fetchone() == (16,)


def test_e05_cross_route_key_scope_and_capacity_reopening(context, monkeypatch):
    env, grouped, app, body = context
    size = grouped_budget.LOW_WATER
    monkeypatch.setattr(grouped, "available_bytes", lambda: size - 1)
    assert _post(app, body).status_code == 503
    size += 1
    accepted = _post(app, body)
    assert accepted.status_code == 202
    standalone = wire(
        app,
        "/api/v1/runs",
        method="POST",
        headers=KEY,
        body={
            "dataset_id": DATASET,
            "configuration": _config(),
        },
    )
    assert standalone.status_code == 202, standalone.text
    assert _post(app, body).content == accepted.content
    with env.store.transaction() as db:
        assert db.execute("SELECT count(*) FROM processing_runs").fetchone() == (17,)
        assert db.execute("SELECT count(*) FROM idempotency_records").fetchone() == (1,)


@pytest.mark.parametrize("terminal", ["FAILED", "ABORTED"])
def test_e07_all_terminal_unavailable(context, tmp_path, terminal):
    env, grouped, app, body = context
    accepted = _post(app, body)
    worker = _test_worker(grouped, tmp_path)
    for _ in CELLS:
        claim = worker.claim(monotonic() + 8)
        if terminal == "FAILED":
            worker._finish_unpublished(claim, "PROCESSING_FAILED")
        else:
            worker.cancel(claim)
    result = wire(app, accepted.headers["location"])
    assert result.status_code == 200 and result.json()["status"] == terminal
    assert len(result.json()["members"]) == 16
    assert all(
        row["run_status"] == terminal
        and row["result_state"] == "UNAVAILABLE"
        and row["scientific_result"] is None
        for row in result.json()["members"]
    )
    # Tamper only with a disposable fixture to verify an impossible publication is surfaced.
    with env.store.transaction(write=True) as db:
        db.execute(
            "INSERT INTO run_artifacts VALUES (?, ?, ?)", (claim.run_id, "invalid-result", b"{}")
        )
    corrupted = wire(app, accepted.headers["location"])
    assert corrupted.status_code == 500 and "members" not in corrupted.json()


def test_e10_stored_view_member_group_and_nonterminal_limits(context, tmp_path, monkeypatch):
    env, grouped, app, body = context
    accepted = _post(app, body)
    group = accepted.json()["experiment_id"]
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    worker.execute(claim, monotonic() + 240)
    with env.store.transaction() as db:
        member_bytes = stored_bytes(db, "processing_runs", "id", claim.run_id) + sum(
            stored_bytes(db, table, "run_id", claim.run_id)
            for table in ("run_events", "run_artifacts", "run_results")
        )
        group_bytes = stored_bytes(db, "experiments", "id", group) + sum(
            stored_bytes(db, table, "experiment_id", group)
            for table in ("experiment_members", "experiment_receipts")
        )
        view_bytes = db.execute(
            "SELECT length(CAST(view AS BLOB)) FROM processing_runs WHERE id = ?", (claim.run_id,)
        ).fetchone()[0]
        for field, used in (("MAX_VIEW_BYTES", view_bytes), ("MAX_MEMBER_BYTES", member_bytes)):
            with monkeypatch.context() as private:
                private.setattr(grouped_budget, field, used)
                worker._check_member_storage(db, claim.run_id)
                private.setattr(grouped_budget, field, used - 1)
                with pytest.raises(RuntimeError, match="budget"):
                    worker._check_member_storage(db, claim.run_id)
    assert group_bytes < grouped_budget.MAX_GROUP_BYTES
    with monkeypatch.context() as private:
        private.setattr(experiment_service, "MAX_GROUP_BYTES", group_bytes - 1)
        assert _post(app, body, _new_key("group-budget")).status_code == 503
    with monkeypatch.context() as private:
        private.setattr(experiment_service, "MAX_NONTERMINAL", 30)
        assert _post(app, body, _new_key("member-count")).status_code == 503
        private.setattr(experiment_service, "MAX_NONTERMINAL", 31)
        assert _post(app, body, _new_key("member-count")).status_code == 202
    assert _post(app, body).content == accepted.content


def test_e11_vm_boundary_sqlite_plans_and_busy_detail(context, monkeypatch):
    env, grouped, app, body = context
    accepted = _post(app, body)
    group = accepted.json()["experiment_id"]
    budget = TaskBudget(monotonic() + 8)
    assert budget.steps == 2_000_000
    for _ in range(2_000_000):
        assert budget.progress() == 0
    assert budget.progress() == 1
    with env.store.transaction() as db:
        for table, key in (
            ("experiments", "id"),
            ("experiment_receipts", "experiment_id"),
            ("experiment_members", "experiment_id"),
            ("run_results", "run_id"),
            ("run_events", "run_id"),
            ("dataset_artifacts", "dataset_id"),
        ):
            plan = db.execute(
                f"EXPLAIN QUERY PLAN SELECT * FROM {table} WHERE {key} = ?", (group,)
            ).fetchall()
            assert all("SEARCH" in row[3] and "INDEX" in row[3] for row in plan), plan
    with monkeypatch.context() as limits:
        limits.setattr(grouped_budget, "SQL_VM_STEPS", 1)
        response = wire(app, accepted.headers["location"])
        assert response.status_code == 503 and "members" not in response.json()
    with closing(sqlite3.connect(env.store.filename)) as db:
        db.execute("BEGIN EXCLUSIVE")
        response = wire(app, accepted.headers["location"])
        assert response.status_code == 503 and "members" not in response.json()
    assert wire(app, accepted.headers["location"]).status_code == 200


def test_e11_capture_detached_and_response_boundaries(context, monkeypatch):
    from backend.app.persistence import experiments as records

    env, _, app, body = context
    accepted = _post(app, body)
    group = accepted.json()["experiment_id"]
    uri = accepted.headers["location"]
    expected = wire(app, uri)
    assert expected.status_code == 200
    row_bytes = records.capture(env.store, group, monotonic() + 2, publications=True).bytes
    with monkeypatch.context() as bounds:
        bounds.setattr(records, "MAX_CAPTURE_BYTES", row_bytes)
        assert wire(app, uri).content == expected.content
        bounds.setattr(records, "MAX_CAPTURE_BYTES", row_bytes - 1)
        assert wire(app, uri).status_code == 500
    with monkeypatch.context() as bounds:
        bounds.setattr(experiment_service, "MAX_RESPONSE_BYTES", len(expected.content))
        assert wire(app, uri).content == expected.content
        bounds.setattr(experiment_service, "MAX_RESPONSE_BYTES", len(expected.content) - 1)
        assert wire(app, uri).status_code == 503
    # A detached row adds the full encoded ID to work already counted during capture.
    sample = records.CapturedRows({"experiments": [("example", None, None, None, None, None)]}, 7)
    monkeypatch.setattr(records, "MAX_VERIFY_BYTES", 14)
    with sample.detached(monotonic() + 1) as db:
        assert db.execute("SELECT id FROM experiments").fetchone() == ("example",)
    monkeypatch.setattr(records, "MAX_VERIFY_BYTES", 13)
    with sample.detached(monotonic() + 1) as db, pytest.raises(ProblemError):
        db.execute("SELECT id FROM experiments").fetchone()


def test_e12_hidden_and_real_origins_precede_grouped_idempotency(context):
    env, _, app, body = context
    accepted = _post(app, body)
    assert accepted.status_code == 202
    hidden = body | {"dataset_id": "dataset:synthetic-006"}
    assert _post(app, hidden).status_code == 404
    with env.store.transaction(write=True) as db:
        db.execute("DROP TRIGGER immutable_datasets_update")
        db.execute("UPDATE datasets SET origin = 'REAL' WHERE id = ?", (DATASET,))
    for key in (KEY, _new_key("real-origin")):
        assert _post(app, body, key).status_code == 404
    with env.store.transaction() as db:
        assert db.execute("SELECT count(*) FROM experiments").fetchone() == (1,)


def test_e13_actual_busy_commit_closes_active_writer(context, monkeypatch):
    env, grouped, app, body = context
    accepted = _post(app, body)
    failures = []

    class BusyWitness(sqlite3.Connection):
        def commit(self):
            try:
                super().commit()
            except sqlite3.OperationalError as error:
                failures.append((error.sqlite_errorcode, self.in_transaction))
                raise

    def connect(*args, **kwargs):
        return sqlite3.connect(*args, **kwargs, factory=BusyWitness)

    original = grouped._admission_writer

    @contextmanager
    def block_commit(budget):
        with monkeypatch.context() as fault:
            fault.setattr(
                grouped_budget, "sqlite3", SimpleNamespace(connect=connect, Error=sqlite3.Error)
            )
            with closing(sqlite3.connect(env.store.filename)) as reader, original(budget) as db:
                yield db
                reader.execute("BEGIN")
                reader.execute("SELECT count(*) FROM experiments").fetchone()

    with monkeypatch.context() as fault:
        fault.setattr(grouped, "_admission_writer", block_commit)
        fresh = _post(app, body, _new_key("busy"))
        assert fresh.status_code == 503 and failures == [(sqlite3.SQLITE_BUSY, True)]
    assert _post(app, body).content == accepted.content
    assert _post(app, body, _new_key("busy")).status_code == 503
    assert _post(app, body, _new_key("busy")).status_code == 202


@pytest.mark.parametrize("committed", [True, False])
def test_e13_uncertain_recovery_commit_keeps_exact_claim(context, tmp_path, monkeypatch, committed):
    env, grouped, app, body = context
    accepted = _post(app, body)
    worker = _test_worker(grouped, tmp_path)
    prior = worker.claim(monotonic() + 8)
    worker.execute(prior, monotonic() + 240)
    old = worker.claim(monotonic() + 8)
    before = wire(app, accepted.headers["location"]).json()["members"][0]
    original = worker._transition_writer
    calls = 0

    @contextmanager
    def ambiguous(deadline):
        nonlocal calls
        calls += 1
        first = calls == 1
        with original(deadline) as db:
            yield db
            if first and not committed:
                raise CommitUncertain()
        if first:
            raise CommitUncertain()

    with monkeypatch.context() as faults:
        faults.setattr(worker, "_transition_writer", ambiguous)
        with pytest.raises(ProblemError):
            worker.recover()
    assert env.store.run(old.run_id)["run"]["status"] == ("ABORTED" if committed else "RUNNING")
    worker.recover()
    assert env.store.run(old.run_id)["run"]["status"] == "ABORTED"
    assert wire(app, accepted.headers["location"]).json()["members"][0] == before
    assert _post(app, body).content == accepted.content
    with env.store.transaction() as db:
        assert db.execute(
            "SELECT count(*) FROM run_events WHERE run_id = ? AND status = 'ABORTED'", (old.run_id,)
        ).fetchone() == (1,)
