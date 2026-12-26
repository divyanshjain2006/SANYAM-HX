"""Independent acceptance witnesses. All writes target temporary test fixtures."""

import sqlite3
import json
from contextlib import closing, contextmanager
from threading import Event, Lock, Thread
from time import monotonic
from types import SimpleNamespace
from socket import socketpair

import pytest

from test_application_wire_target import exchange, through_server_protocol

from backend.app.services import experiment_controller as controller_module
from backend.app.services.experiment_controller import Controller
from backend.app.services.errors import ProblemError
from backend.tests.integration.test_api02 import LoopbackProtocol
from backend.tests.integration.test_api03 import KEY, ROUTE, _test_worker, wire
from backend.tests.integration.test_api03 import context as context


FRESH_KEY = {"Idempotency-Key": "independent-fresh-key"}


def _accept(app, body):
    response = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert response.status_code == 202, response.text
    return response


def _replay(app, body, accepted):
    response = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert (response.status_code, response.content, response.headers["location"]) == (
        202,
        accepted.content,
        accepted.headers["location"],
    )


def _local_controller(tmp_path):
    ctl = object.__new__(Controller)
    ctl.boot = "isolated-test-boot"
    ctl.config = SimpleNamespace(runtime=tmp_path, worker_uid=301)
    ctl.compute_unit = "fixed-compute.service"
    ctl.worker_unit = "fixed-worker.service"
    ctl._ready = False
    ctl._working = False
    ctl._lane = Lock()
    ctl._stop = Event()
    ctl._worker_owner = None
    return ctl


def test_e13_startup_blocks_fresh_admission_until_old_claim_reconciled(
    context, tmp_path, monkeypatch
):
    env, grouped, app, body = context
    accepted = _accept(app, body)
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    assert claim is not None
    # The prior invocation has ended. The old claim deliberately remains durable.
    ctl = _local_controller(tmp_path)
    ctl._mark(True)
    ctl.manager = SimpleNamespace(load=lambda *args: None, require_terminal=lambda *args: None)
    ctl.slice = SimpleNamespace(empty=lambda: True)
    ctl.initialize()
    monkeypatch.setattr(grouped, "admit_allowed", lambda: ctl._ready)
    assert wire(app, accepted.headers["location"]).status_code == 200
    _replay(app, body, accepted)
    fresh = wire(app, ROUTE, method="POST", body=body, headers=FRESH_KEY)
    assert env.store.run(claim.run_id)["run"]["status"] == "RUNNING"
    assert fresh.status_code == 503, f"Unreconciled RUNNING claim; fresh POST {fresh.status_code}"
    worker.recover()
    assert env.store.run(claim.run_id)["run"]["status"] == "ABORTED"
    assert wire(app, ROUTE, method="POST", body=body, headers=FRESH_KEY).status_code == 202
    _replay(app, body, accepted)


def test_e06_worker_disconnect_preserves_independently_proven_drain(tmp_path, monkeypatch):
    ctl = _local_controller(tmp_path)
    ctl._ready = ctl._working = True
    ctl._lane.acquire()
    trace = []
    channel, peer = socketpair()
    liveness, unused = socketpair()
    with closing(channel), closing(peer), closing(liveness), closing(unused):

        @contextmanager
        def worker_process(connection):
            yield 101, 301, liveness.fileno()

        def end_invocation(*args):
            peer.close()
            return b"/start/1"

        monkeypatch.setattr(controller_module, "peer_process", worker_process)
        monkeypatch.setattr(ctl, "_identity", lambda *args: {"boot": ctl.boot, "invocation": "old"})
        monkeypatch.setattr(ctl, "_check_claim", lambda claim: None)
        real_send = controller_module.send_control

        def reply(endpoint, control, deadline):
            assert not ctl._working and ctl._ready
            return real_send(endpoint, control, deadline)

        monkeypatch.setattr(controller_module, "send_control", reply)
        ctl.manager = SimpleNamespace(
            start=end_invocation,
            stop=lambda *args: b"/stop/2",
            wait_job=lambda path, timeout: (
                trace.append(path) or ("canceled" if path == b"/start/1" else "done")
            ),
            require_terminal=lambda *args: trace.append("terminal"),
        )
        ctl.slice = SimpleNamespace(
            kill=lambda: trace.append("kill"), empty=lambda: trace.append("empty") or True
        )
        ctl._execute(
            channel,
            {
                "claim": {"worker": {"boot": ctl.boot, "invocation": "old"}},
                "deadline": monotonic() + 1,
            },
            None,
        )
    assert b"/start/1" in trace and b"/stop/2" in trace and "kill" in trace
    assert trace[-2:] == ["terminal", "empty"], trace
    assert (tmp_path / "launch-state").read_text().strip() == f"{ctl.boot} clean"
    assert ctl._ready, "Proven empty and terminal domain lost readiness when old reply failed"


def test_recovery_authenticates_live_worker_before_reopening_healthy_admission(
    context, tmp_path, monkeypatch
):
    env, grouped, app, body = context
    _accept(app, body)
    worker = _test_worker(grouped, tmp_path)
    ctl = _local_controller(tmp_path)
    ctl.config.database = env.store.filename
    ctl._ready = True
    monkeypatch.setattr(grouped, "claim_owner_alive", ctl._owns_worker)
    channel, peer = socketpair()
    worker_id = {
        "boot": worker.control.identity.boot,
        "invocation": worker.control.identity.invocation,
    }
    with closing(channel), closing(peer):

        @contextmanager
        def worker_process(_):
            yield 301, 301, channel.fileno()

        monkeypatch.setattr(controller_module, "peer_process", worker_process)
        monkeypatch.setattr(ctl, "_identity", lambda *args: worker_id)
        claim = worker.claim(monotonic() + 8)
        with pytest.raises(RuntimeError, match="unresolved"):
            ctl._register_recovered_worker(channel, monotonic() + 1)
        worker.recover()
        assert env.store.run(claim.run_id)["run"]["status"] == "ABORTED"
        ctl._register_recovered_worker(channel, monotonic() + 1)
        try:
            healthy = worker.claim(monotonic() + 8)
            assert env.store.run(healthy.run_id)["run"]["status"] == "RUNNING"
            assert ctl._owns_worker(worker_id)
            assert not ctl._owns_worker(worker_id | {"invocation": "another"})
            assert wire(app, ROUTE, method="POST", body=body, headers=FRESH_KEY).status_code == 202
            peer.close()
            assert not ctl._owns_worker(worker_id)
            assert (
                wire(
                    app,
                    ROUTE,
                    method="POST",
                    body=body,
                    headers={"Idempotency-Key": "fenced-after-worker-exit"},
                ).status_code
                == 503
            )
            worker.recover()
            worker.register_recovery = lambda: None
            with pytest.raises(ProblemError):
                worker.claim(monotonic() + 8)
        finally:
            ctl.close()


def test_e08_missing_completed_event_is_whole_response_failure(context, tmp_path):
    env, grouped, app, body = context
    accepted = _accept(app, body)
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    worker.execute(claim, monotonic() + 240)
    good = wire(app, accepted.headers["location"])
    assert good.status_code == 200 and good.json()["members"][0]["result_state"] == "VERIFIED"
    with env.store.transaction(write=True) as db:
        # Inject a missing durable record in the disposable store after validating the control.
        db.execute("DROP TRIGGER immutable_run_events_delete")
        assert (
            db.execute(
                "DELETE FROM run_events WHERE run_id = ? AND status = 'COMPLETED'", (claim.run_id,)
            ).rowcount
            == 1
        )
    result = wire(app, accepted.headers["location"])
    assert result.status_code == 500, (
        f"Missing COMPLETED event; GET {result.status_code}, "
        f"member={result.json().get('members', [{}])[0].get('result_state')}"
    )
    assert "members" not in result.json()


def test_e13_sqlite_full_admission_preserves_prior_bytes_and_is_retryable(
    context, tmp_path, monkeypatch
):
    env, grouped, app, body = context
    accepted = _accept(app, body)
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    worker.execute(claim, monotonic() + 240)
    tables = (
        "experiments",
        "experiment_receipts",
        "experiment_members",
        "processing_runs",
        "run_events",
        "run_artifacts",
        "run_results",
    )

    def snapshot():
        with env.store.transaction() as db:
            return {
                table: sorted(db.execute(f"SELECT * FROM {table}").fetchall()) for table in tables
            }

    before = snapshot()
    orig = env.store._insert_admission
    inserts = 0
    error_codes = []

    def exhaust(db, *args, **kwargs):
        nonlocal inserts
        result = orig(db, *args, **kwargs)
        inserts += 1
        if inserts == 8:
            pages = db.execute("PRAGMA page_count").fetchone()[0]
            assert db.execute(f"PRAGMA max_page_count = {pages}").fetchone() == (pages,)
            try:
                db.execute("CREATE TABLE qualification_fault (payload BLOB)")
                db.execute("INSERT INTO qualification_fault VALUES (zeroblob(4194304))")
            except sqlite3.Error as err:
                error_codes.append(err.sqlite_errorcode)
                raise
        return result

    with monkeypatch.context() as fault:
        fault.setattr(env.store, "_insert_admission", exhaust)
        outcome = wire(app, ROUTE, method="POST", body=body, headers=FRESH_KEY)
    assert error_codes == [sqlite3.SQLITE_FULL]
    assert snapshot() == before
    _replay(app, body, accepted)
    retry = wire(app, ROUTE, method="POST", body=body, headers=FRESH_KEY)
    assert retry.status_code == 202 and retry.content != accepted.content
    assert outcome.status_code == 503, (
        f"Real SQLITE_FULL returned {outcome.status_code}: {outcome.text}"
    )


def test_e11_worker_prep_respects_cumulative_sqlite_lock_allowance(context, tmp_path):
    env, grouped, app, body = context
    _accept(app, body)
    worker = _test_worker(grouped, tmp_path)
    claim = worker.claim(monotonic() + 8)
    locked, release = Event(), Event()

    def hold_read_conflict():
        with closing(sqlite3.connect(env.store.filename, timeout=1)) as db:
            db.execute("BEGIN EXCLUSIVE")
            locked.set()
            release.wait(2)

    blocker = Thread(target=hold_read_conflict)
    blocker.start()
    try:
        assert locked.wait(1)
        started = monotonic()
        with pytest.raises(ProblemError) as failure:
            worker.execute(claim, monotonic() + 240)
        assert failure.value.code == "TEMPORARY_LIMITATION"
        assert monotonic() - started < 0.35
    finally:
        release.set()
        blocker.join(3)
    assert env.store.run(claim.run_id)["run"]["status"] == "RUNNING"
    worker.execute(claim, monotonic() + 240)
    assert env.store.run(claim.run_id)["run"]["status"] == "COMPLETED"


def test_e13_admission_can_deliver_retryable_response_while_commit_is_live(context, monkeypatch):
    env, grouped, app, body = context
    writer = grouped._admission_writer
    entered, release, received = Event(), Event(), Event()
    responses = []
    calls = 0

    def trace(statement):
        if statement == "COMMIT":
            entered.set()
            release.wait(12)

    @contextmanager
    def hold_final_commit(*args):
        nonlocal calls
        calls += 1
        number = calls
        with writer(*args) as db:
            yield db
            if number == 1:
                db.set_trace_callback(trace)

    payload = json.dumps(body).encode()
    request_bytes = (
        f"POST {ROUTE} HTTP/1.1\r\nHost: 127.0.0.1\r\nConnection: close\r\n"
        f"Idempotency-Key: {KEY['Idempotency-Key']}\r\nContent-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n\r\n"
    ).encode() + payload

    def read(client, request):
        response = exchange(client, request)
        responses.append(response)
        received.set()
        return response

    monkeypatch.setattr(grouped, "_admission_writer", hold_final_commit)
    thread = Thread(
        target=through_server_protocol,
        args=(app, request_bytes),
        kwargs={"read": read, "protocol": LoopbackProtocol, "timeout": 15},
    )
    started = monotonic()
    thread.start()
    try:
        assert entered.wait(4)
        with env.store.transaction() as db:
            assert db.execute("SELECT count(*) FROM experiment_receipts").fetchone() == (0,)
        contender = wire(app, ROUTE, method="POST", body=body, headers=KEY)
        assert contender.status_code == 503
        timely = received.wait(max(0, started + 9 - monotonic()))
        if timely:
            assert responses[0][0] == 503
            assert wire(app, ROUTE, method="POST", body=body, headers=KEY).status_code == 503
    finally:
        release.set()
        thread.join(9)
    assert not thread.is_alive() and received.is_set() and len(responses) == 1
    assert responses[0][0] == 503
    replay = wire(app, ROUTE, method="POST", body=body, headers=KEY)
    assert replay.status_code == 202
    with env.store.transaction() as db:
        assert (replay.content, replay.headers["location"]) == db.execute(
            "SELECT receipt, location FROM experiment_receipts"
        ).fetchone()
        assert db.execute("SELECT count(*) FROM processing_runs").fetchone() == (16,)
    assert timely, "HTTP did not return the 503 during COMMIT, even after the 8 s deadline"
