"""E13 interleavings for admission and worker control COMMIT recovery."""

import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict
from socket import socketpair
from threading import Event, Thread
from time import monotonic
from types import SimpleNamespace

import pytest

from backend.app.persistence import grouped_budget
from backend.app.persistence.grouped_budget import busy, read_intent
from backend.app.services import experiment_controller as controller_module
from backend.app.services.errors import ProblemError
from backend.app.services.experiment_worker import WorkerIdentity
from backend.tests.integration.test_api03 import KEY, ROUTE, _test_worker, wire
from backend.tests.integration.test_api03 import context as context
from backend.tests.integration.test_api03_corrections import _local_controller


FRESH = {"Idempotency-Key": "e13-fresh-contender"}
LATE = {"Idempotency-Key": "e13-original-admission"}


def post(app, body, key=KEY):
    return wire(app, ROUTE, method="POST", body=body, headers=key)


def exact_replay(app, body, receipt, key=KEY):
    replay = post(app, body, key)
    assert (replay.status_code, replay.content, replay.headers["location"]) == (
        202,
        receipt.content,
        receipt.headers["location"],
    )


def late_commit(monkeypatch, target, method, filename, committed):
    original = getattr(target, method)
    connect = sqlite3.connect
    commits = []

    class Boundary(sqlite3.Connection):
        def commit(self):
            self.set_trace_callback(
                lambda statement: commits.append(statement) if statement == "COMMIT" else None
            )
            with closing(connect(filename)) as reader:
                if not committed:
                    reader.execute("BEGIN")
                    reader.execute("SELECT count(*) FROM experiments").fetchone()
                try:
                    super().commit()
                except sqlite3.OperationalError as err:
                    commits.append((err.sqlite_errorcode, self.in_transaction))
                    raise

    @contextmanager
    def writer(cutoff):
        deadline = cutoff.deadline if isinstance(cutoff, grouped_budget.TaskBudget) else cutoff
        with monkeypatch.context() as proof:
            proof.setattr(
                grouped_budget,
                "sqlite3",
                SimpleNamespace(
                    connect=lambda *args, **kwargs: connect(*args, **kwargs, factory=Boundary),
                    Error=sqlite3.Error,
                ),
            )
            proof.setattr(
                grouped_budget, "monotonic", lambda: deadline + 1 if commits else monotonic()
            )
            with original(cutoff) as db:
                yield db

    monkeypatch.setattr(target, method, writer)
    return commits


@pytest.mark.parametrize("committed", [True, False])
def test_e13_http_admission_fenced_until_verified_outcome(
    context, tmp_path, monkeypatch, committed
):
    env, grouped, app, body = context
    earlier = post(app, body)
    assert earlier.status_code == 202
    with monkeypatch.context() as fault:
        commits = late_commit(fault, grouped, "_admission_writer", env.store.filename, committed)
        assert post(app, body, LATE).status_code == 503
    assert commits == (["COMMIT"] if committed else ["COMMIT", (sqlite3.SQLITE_BUSY, True)])
    with env.store.transaction() as db:
        intent = read_intent(db, "admission")
        assert intent["owner"] == grouped.admission_owner
        receipt = db.execute(
            "SELECT receipt, location FROM experiment_receipts WHERE experiment_id = ?",
            (intent["group"],),
        ).fetchone()
        assert (receipt is not None) == committed
    exact_replay(app, body, earlier)
    if committed:
        replay = post(app, body, LATE)
        assert (replay.status_code, replay.content, replay.headers["location"]) == (202, *receipt)

    worker = _test_worker(grouped, tmp_path)
    offered = []

    def unavailable(owner):
        offered.append(owner)
        raise busy()

    grouped.prove_admission_owner = unavailable
    assert post(app, body, FRESH).status_code == 503
    assert offered == [intent["owner"]]
    with pytest.raises(ProblemError):
        worker.claim(monotonic() + 3)
    with pytest.raises(ProblemError):
        worker.recover()

    entered, release = Event(), Event()
    responses = []

    def held_proof(owner):
        assert owner == intent["owner"]
        entered.set()
        assert release.wait(8)

    grouped.prove_admission_owner = held_proof
    contender = Thread(target=lambda: responses.append(post(app, body, FRESH)), daemon=True)
    contender.start()
    try:
        assert entered.wait(4)
        assert post(app, body, FRESH).status_code == 503
        exact_replay(app, body, earlier)
        with env.store.transaction() as db:
            assert read_intent(db, "admission") == intent
            assert db.execute("SELECT count(*) FROM experiments").fetchone() == (1 + committed,)
    finally:
        release.set()
        contender.join(8)
    assert not contender.is_alive() and [resp.status_code for resp in responses] == [503]
    with env.store.transaction() as db:
        assert read_intent(db, "admission") is None
    grouped.prove_admission_owner = None
    if not committed:
        retried = post(app, body, LATE)
        assert retried.status_code == 202 and retried.json()["experiment_id"] != intent["group"]
    assert post(app, body, FRESH).status_code == 202


@pytest.mark.parametrize("operation", ["claim", "bind", "cancel", "terminal", "recover"])
@pytest.mark.parametrize("committed", [True, False])
def test_e13_worker_control_outcomes_hold_fence(
    context, tmp_path, monkeypatch, operation, committed
):
    env, grouped, app, body = context
    receipt = post(app, body)
    assert receipt.status_code == 202
    worker = _test_worker(grouped, tmp_path)
    claim = None if operation == "claim" else worker.claim(monotonic() + 8)

    with monkeypatch.context() as fault:
        commits = late_commit(fault, worker, "_transition_writer", env.store.filename, committed)
        with pytest.raises(ProblemError):
            if operation == "claim":
                worker.claim(monotonic() + 8)
            elif operation == "bind":
                worker._bind_compute(claim, {"invocation": "offline-compute"}, monotonic() + 3)
            elif operation == "cancel":
                worker.cancel(claim)
            elif operation == "terminal":
                worker._finish_unpublished(claim, "PROCESSING_FAILED")
            else:
                worker.recover()
    assert commits == (["COMMIT"] if committed else ["COMMIT", (sqlite3.SQLITE_BUSY, True)])
    with env.store.transaction() as db:
        intent = read_intent(db, "transition")
        assert intent["operation"] == operation
        assert intent["owner"] == asdict(worker.control.identity)
        wanted = intent["after" if committed else "before"]
        assert db.execute(
            "SELECT status FROM processing_runs WHERE id = ?", (intent["claim"]["run_id"],)
        ).fetchone() == (wanted[2],)
    assert post(app, body, FRESH).status_code == 503
    exact_replay(app, body, receipt)
    with pytest.raises(ProblemError):
        worker.claim(monotonic() + 3)

    replacement = _test_worker(grouped, tmp_path)
    replacement.control.identity = WorkerIdentity("offline", "different-invocation")
    with pytest.raises(ProblemError):
        replacement.recover()
    assert post(app, body, FRESH).status_code == 503
    proofs = []
    replacement.prove_publication_owner = proofs.append
    replacement.recover()
    assert asdict(proofs[0]) == intent["owner"]
    with env.store.transaction() as db:
        assert read_intent(db, "transition") is None
        run_id = intent["claim"]["run_id"]
        finals = db.execute(
            "SELECT status FROM run_events WHERE run_id = ? AND status IN ('ABORTED','FAILED')",
            (run_id,),
        ).fetchall()
        assert finals == (
            [("FAILED",)]
            if committed and operation == "terminal"
            else []
            if not committed and operation == "claim"
            else [("ABORTED",)]
        )
    exact_replay(app, body, receipt)
    assert post(app, body, FRESH).status_code == 202


def test_e13_http_controller_retains_exact_owner_through_settlement(context, tmp_path, monkeypatch):
    env, _, _, _ = context
    ctl = _local_controller(tmp_path)
    ctl.config.database = env.store.filename
    ctl.config.http_uid = 302
    ctl._http_owner = None
    prior = {"boot": ctl.boot, "invocation": "original-http-process"}
    successor = prior | {"invocation": "replacement-http-process"}
    current, original_fd = socketpair()
    replacement, new_fd = socketpair()
    with current, original_fd, replacement, new_fd:

        @contextmanager
        def peer_process(channel):
            yield (1 if channel is current else 2), ctl.config.http_uid, channel.fileno()

        monkeypatch.setattr(controller_module, "peer_process", peer_process)
        deadline = monotonic() + 5
        try:
            assert not ctl._http_authority(replacement, "admission-owner", prior, deadline)
            assert ctl._http_authority(current, "register-admission", prior, deadline)
            with env.store.transaction(write=True) as db:
                grouped_budget.arm_intent(db, "admission", {"owner": prior})
            assert ctl._http_authority(current, "admission-owner", prior, deadline)
            assert not ctl._http_authority(replacement, "admission-owner", prior, deadline)
            original_fd.close()
            assert ctl._http_authority(replacement, "admission-owner", prior, deadline)
            assert not ctl._http_authority(replacement, "admission-owner", successor, deadline)
            assert not ctl._http_authority(replacement, "register-admission", successor, deadline)
            with env.store.transaction(write=True) as db:
                grouped_budget.clear_intent(db, "admission", {"owner": prior})
            assert ctl._http_authority(replacement, "register-admission", successor, deadline)
        finally:
            ctl.close()


def test_e13_corrupt_admission_outcome_keeps_intent(context, monkeypatch):
    env, grouped, app, body = context
    earlier = post(app, body)
    with monkeypatch.context() as fault:
        late_commit(fault, grouped, "_admission_writer", env.store.filename, True)
        assert post(app, body, LATE).status_code == 503
    with env.store.transaction(write=True) as db:
        intent = read_intent(db, "admission")
        db.execute("DROP TRIGGER immutable_experiment_receipts_update")
        db.execute(
            "UPDATE experiment_receipts SET receipt = ? WHERE experiment_id = ?",
            (b"{}", intent["group"]),
        )
    assert post(app, body, FRESH).status_code == 500
    with env.store.transaction() as db:
        assert read_intent(db, "admission") == intent
        assert db.execute("SELECT count(*) FROM experiments").fetchone() == (2,)
    exact_replay(app, body, earlier)
