"""Exercise the grouped publication fence with independently opened SQLite connections."""

import sqlite3
from contextlib import closing, contextmanager
from socket import socketpair
from threading import Event, Thread
from time import monotonic
from types import SimpleNamespace

import pytest

from backend.app.persistence import grouped_budget
from backend.app.persistence import sqlite as store_module
from backend.app.persistence.grouped_budget import busy
from backend.app.services import experiment_controller as controller_module
from backend.app.services.errors import ProblemError
from backend.tests.integration.test_api03 import KEY, ROUTE, _test_worker, wire
from backend.tests.integration.test_api03 import context as context
from backend.tests.integration.test_api03_corrections import _local_controller


FRESH = {"Idempotency-Key": "fresh-while-publication-unreconciled"}


def _post(app, body, key=KEY):
    return wire(app, ROUTE, method="POST", body=body, headers=key)


def test_publication_reuses_verified_revision_under_same_writer_barrier(
    context, tmp_path, monkeypatch
):
    env, grouped, app, body = context
    receipt = _post(app, body)
    assert receipt.status_code == 202
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    load = env.store._inputs
    revision_reads = []

    def record_revision(db, dataset_id):
        if db.in_transaction:
            revision_reads.append(db)
        return load(db, dataset_id)

    monkeypatch.setattr(env.store, "_inputs", record_revision)
    worker.execute(claim, monotonic() + 60)
    # One preparation snapshot and one publication writer each verify the
    # immutable dataset revision once. Completion uses the writer's own bundle.
    assert len(revision_reads) == 2
    assert revision_reads[0] is not revision_reads[1]
    assert env.store.run(claim.run_id)["run"]["status"] == "COMPLETED"
    detail = wire(app, receipt.headers["location"])
    assert detail.status_code == 200 and detail.json()["members"][0]["result_state"] == "VERIFIED"


def _assert_fenced(context, receipt, worker, claim):
    env, _, app, body = context
    assert _post(app, body, FRESH).status_code == 503
    replay = _post(app, body)
    assert (replay.status_code, replay.content, replay.headers["location"]) == (
        202,
        receipt.content,
        receipt.headers["location"],
    )
    with pytest.raises(ProblemError, match="temporarily unavailable"):
        worker.claim(monotonic() + 3)
    with pytest.raises(ProblemError, match="temporarily unavailable"):
        worker.cancel(claim)
    with env.store.transaction() as db:
        assert db.execute("SELECT count(*) FROM experiments").fetchone() == (1,)
        assert db.execute(
            "SELECT pending_publication IS NOT NULL FROM experiment_control"
        ).fetchone() == (1,)


@pytest.mark.parametrize("committed", [True, False])
def test_late_publication_keeps_the_fence_through_outcome_selection(
    context, tmp_path, monkeypatch, committed
):
    env, grouped, app, body = context
    receipt = _post(app, body)
    assert receipt.status_code == 202
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    old_writer = worker._settlement_writer
    original_recovery = worker.recover
    publication, release = Event(), Event()
    commits, errors = [], []
    connect = sqlite3.connect

    class TimedCommit(sqlite3.Connection):
        def commit(self):
            def trace(statement):
                if statement == "COMMIT":
                    commits.append("COMMIT")

            self.set_trace_callback(trace)
            with closing(connect(env.store.filename)) as reader:
                if not committed:
                    reader.execute("BEGIN")
                    reader.execute("SELECT count(*) FROM run_artifacts").fetchone()
                try:
                    super().commit()
                except sqlite3.OperationalError as error:
                    commits.append((error.sqlite_errorcode, self.in_transaction))
                    raise

    @contextmanager
    def cross_deadline(budget):
        if commits:
            with old_writer(budget) as db:
                yield db
            return
        with monkeypatch.context() as fault:
            fault.setattr(
                grouped_budget,
                "sqlite3",
                SimpleNamespace(
                    connect=lambda *args, **kwargs: connect(*args, **kwargs, factory=TimedCommit),
                    Error=sqlite3.Error,
                ),
            )
            fault.setattr(
                grouped_budget,
                "monotonic",
                lambda: budget.deadline + 1 if commits else monotonic(),
            )
            with old_writer(budget) as db:
                yield db

    def pause_reconciliation(*, verify_completed=None):
        assert verify_completed == claim
        publication.set()
        assert release.wait(12)
        original_recovery(verify_completed=verify_completed)

    def complete():
        try:
            worker.execute(claim, monotonic() + 60)
        except Exception as error:
            errors.append(error)

    monkeypatch.setattr(worker, "_settlement_writer", cross_deadline)
    monkeypatch.setattr(worker, "recover", pause_reconciliation)
    thread = Thread(target=complete)
    thread.start()
    try:
        assert publication.wait(8)
        assert commits == (["COMMIT"] if committed else ["COMMIT", (sqlite3.SQLITE_BUSY, True)])
        assert env.store.run(claim.run_id)["run"]["status"] == (
            "COMPLETED" if committed else "RUNNING"
        )
        result = wire(app, receipt.headers["location"])
        assert result.status_code == 200
        assert result.json()["members"][0]["result_state"] == (
            "VERIFIED" if committed else "PENDING"
        )
        _assert_fenced(context, receipt, worker, claim)
    finally:
        release.set()
        thread.join(12)
    assert not thread.is_alive() and not errors
    assert env.store.run(claim.run_id)["run"]["status"] == ("COMPLETED" if committed else "ABORTED")
    assert _post(app, body, FRESH).status_code == 202


def test_replacement_cannot_clear_committed_intent_without_exact_owner_proof(
    context, tmp_path, monkeypatch
):
    env, grouped, app, body = context
    receipt = _post(app, body)
    old_worker = _test_worker(grouped, tmp_path)
    claim = old_worker.claim(monotonic() + 8)
    writer = old_worker._settlement_writer
    calls = 0

    @contextmanager
    def lose_clearance(deadline):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise busy()
        with writer(deadline) as db:
            yield db

    monkeypatch.setattr(old_worker, "_settlement_writer", lose_clearance)
    with pytest.raises(ProblemError, match="temporarily unavailable"):
        old_worker.execute(claim, monotonic() + 60)
    before = wire(app, receipt.headers["location"])
    assert before.json()["members"][0]["result_state"] == "VERIFIED"

    replacement = _test_worker(grouped, tmp_path)
    _assert_fenced(context, receipt, replacement, claim)
    seen = []

    def unavailable(owner):
        seen.append(owner)
        raise busy()

    replacement.prove_publication_owner = unavailable
    with pytest.raises(ProblemError, match="temporarily unavailable"):
        replacement.recover()
    assert seen == [claim.worker]
    _assert_fenced(context, receipt, replacement, claim)
    replacement.prove_publication_owner = seen.append
    replacement.recover()
    assert seen == [claim.worker, claim.worker]
    assert wire(app, receipt.headers["location"]).content == before.content
    assert env.store.run(claim.run_id)["run"]["status"] == "COMPLETED"
    assert _post(app, body, FRESH).status_code == 202


def test_manager_proof_requires_exact_live_or_exited_publication_owner(tmp_path, monkeypatch):
    controller = _local_controller(tmp_path)
    controller._ready = True
    controller.manager = SimpleNamespace(require_epoch=lambda deadline: None)
    peer, channel = socketpair()
    previous, old_peer = socketpair()
    old = {"boot": controller.boot, "invocation": "old"}
    current = {"boot": controller.boot, "invocation": "current"}
    with peer, channel, previous, old_peer:

        @contextmanager
        def peer_process(_channel):
            yield 10, controller.config.worker_uid, peer.fileno()

        monkeypatch.setattr(controller_module, "peer_process", peer_process)
        monkeypatch.setattr(controller, "_identity", lambda *args: current)
        assert controller._publication_owner_settled(channel, current, monotonic() + 1)
        assert not controller._publication_owner_settled(channel, old, monotonic() + 1)
        controller._worker_owner = (old, 9, previous.fileno())
        assert not controller._publication_owner_settled(channel, old, monotonic() + 1)
        old_peer.close()
        assert controller._publication_owner_settled(channel, old, monotonic() + 1)
        assert not controller._publication_owner_settled(
            channel, old | {"invocation": "unknown"}, monotonic() + 1
        )
        assert controller._publication_owner_settled(
            channel, old | {"boot": "previous-boot"}, monotonic() + 1
        )


@pytest.mark.parametrize("version", [3, 4])
def test_migration_preserves_existing_grouped_control_row(tmp_path, monkeypatch, version):
    filename = tmp_path / "prior-grouped.db"
    with monkeypatch.context() as previous:
        previous.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:version])
        store = store_module.SQLiteStore(filename)
        with store.transaction(write=True) as db:
            assert db.execute("PRAGMA user_version").fetchone() == (version,)
            db.execute("UPDATE experiment_control SET generation = 5, active_claim = ?", (b"{}",))
            if version == 4:
                db.execute("UPDATE experiment_control SET pending_publication = ?", (b"{}",))
    upgraded = store_module.SQLiteStore(filename)
    with upgraded.transaction() as db:
        assert db.execute("PRAGMA user_version").fetchone() == (5,)
        assert db.execute(
            "SELECT generation, active_claim, pending_publication, pending_admission, "
            "pending_transition FROM experiment_control"
        ).fetchone() == (5, b"{}", b"{}" if version == 4 else None, None, None)
