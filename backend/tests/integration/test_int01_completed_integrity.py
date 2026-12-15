"""Read published INT-01 results only when their durable evidence agrees."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Event

import pytest
from test_application_http import assert_problem, call
from test_int01_execution import _DATASET, _config, _register

from backend.app.services.int01 import SyntheticVerification
from backend.scientific_core import parse_json
from backend.scientific_core.identity import canonical_bytes

_ROUTES = {
    "": "getRun",
    "/evidence": "listEvidence",
    "/associations": "listAssociations",
    "/dispositions": "listDispositions",
    "/exports": "listExports",
}


@pytest.fixture
def registered(tmp_path):
    environment = SyntheticVerification(tmp_path / "integrity.sqlite3")
    _register(environment)
    receipt = environment.worker.admit(_DATASET, _config(), None, "int01-read-integrity")
    return environment, receipt


def _path(receipt):
    return f"/api/v1/runs/{receipt['run_id']}"


def _damage(db, trigger, query, bindings):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(query, bindings)
    # Model storage damage in this disposable DB after proving the normal guard.
    db.execute(f"DROP TRIGGER {trigger}")
    db.execute(query, bindings)


def _assert_closed(app, path):
    for suffix, operation in _ROUTES.items():
        response = call(app, "GET", path + suffix)
        body = assert_problem(response, operation, "INTERNAL_ERROR")
        assert "run" not in body and "items" not in body
        assert body["message"] == "The service could not handle the request."


def test_intact_completed_publication_and_replay_after_restart(registered):
    environment, receipt = registered
    run_id = receipt["run_id"]
    completed = environment.worker.execute(run_id)
    reopened = SyntheticVerification(environment.store.filename)
    app = reopened.application()
    assert call(app, "GET", _path(receipt)).json() == completed
    for suffix in list(_ROUTES)[1:]:
        assert call(app, "GET", _path(receipt) + suffix).status_code == 200
    assert reopened.worker.admit(_DATASET, _config(), None, "int01-read-integrity") == receipt


@pytest.mark.parametrize(
    "damage",
    [
        "declared-checksum",
        "missing-artifact",
        "replaced-bytes",
        "valid-unrelated-hash",
        "other-attempt",
        "output-manifest",
        "method-provenance",
        "public-evidence",
        "summary",
    ],
)
def test_damaged_completion_fails_closed_on_all_read_routes(registered, damage):
    environment, receipt = registered
    run_id = receipt["run_id"]
    view = environment.worker.execute(run_id)
    scientific_ref = run_id + ":scientific-result"

    with environment.store.transaction(write=True) as db:
        artifacts = dict(
            db.execute("SELECT ref, content FROM run_artifacts WHERE run_id = ?", (run_id,))
        )
        declared = {item["ref"]: item for item in view["run"]["outputs"]}
        assert sha256(artifacts[scientific_ref]).hexdigest() == declared[scientific_ref]["sha256"]
        if damage == "declared-checksum":
            declared[scientific_ref]["sha256"] = "0" * 64
        elif damage == "summary":
            view["summary"]["association_count"] += 1

        update = "UPDATE run_artifacts SET content=? WHERE run_id=? AND ref=?"
        if damage == "missing-artifact":
            _damage(
                db,
                "immutable_run_artifacts_delete",
                "DELETE FROM run_artifacts WHERE run_id=? AND ref=?",
                (run_id, scientific_ref),
            )
        elif damage == "replaced-bytes":
            _damage(db, "immutable_run_artifacts_update", update, (b"{}", run_id, scientific_ref))
        elif damage in {
            "valid-unrelated-hash",
            "other-attempt",
            "output-manifest",
            "method-provenance",
        }:
            ref = scientific_ref
            content = parse_json(artifacts[ref])
            if damage == "valid-unrelated-hash":
                content = {"other": "scientific evidence"}
            elif damage == "other-attempt":
                content["provenance"]["run_id"] = "run:00000000-0000-4000-8000-000000000001"
            elif damage == "output-manifest":
                ref = run_id + ":output-manifest"
                content = []
            else:
                ref = run_id + ":method-provenance"
                content = content["provenance"]
                content["input_records_sha256"] = "0" * 64
            raw = canonical_bytes(content)
            _damage(db, "immutable_run_artifacts_update", update, (raw, run_id, ref))
            declared[ref]["sha256"] = sha256(raw).hexdigest()
        elif damage == "public-evidence":
            row = parse_json(
                db.execute(
                    "SELECT payload FROM run_results WHERE run_id=? AND id='output-manifest'",
                    (run_id,),
                ).fetchone()[0]
            )
            row["artifact"]["sha256"] = "0" * 64
            _damage(
                db,
                "immutable_run_results_update",
                "UPDATE run_results SET payload=? WHERE run_id=? AND id='output-manifest'",
                (canonical_bytes(row).decode(), run_id),
            )

        if damage in {
            "declared-checksum",
            "summary",
            "valid-unrelated-hash",
            "other-attempt",
            "output-manifest",
            "method-provenance",
        }:
            _damage(
                db,
                "run_transition",
                "UPDATE processing_runs SET view=? WHERE id=?",
                (canonical_bytes(view).decode(), run_id),
            )

    reopened = SyntheticVerification(environment.store.filename)
    _assert_closed(reopened.application(), _path(receipt))
    persisted = reopened.store.run(run_id)["run"]
    assert persisted["status"] == "COMPLETED"
    assert persisted["execution_parameters"]["execution_origin_v1"] == "ALG01_COMPUTED"
    assert reopened.worker.admit(_DATASET, _config(), None, "int01-read-integrity") == receipt


def test_reads_during_publication_observe_the_previous_committed_state(registered, monkeypatch):
    environment, receipt = registered
    written, release = Event(), Event()
    original = environment.store._insert_results

    def pause(db, view, rows):
        original(db, view, rows)
        written.set()
        assert release.wait(20)

    monkeypatch.setattr(environment.store, "_insert_results", pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        worker = pool.submit(environment.worker.execute, receipt["run_id"])
        try:
            assert written.wait(20)
            app = environment.application()
            assert call(app, "GET", _path(receipt)).json()["run"]["status"] == "RUNNING"
            evidence = call(app, "GET", _path(receipt) + "/evidence").json()["items"]
            assert [row["kind"] for row in evidence] == ["INPUT_MANIFEST"]
            assert call(app, "GET", _path(receipt) + "/associations").status_code == 409
        finally:
            release.set()
        assert worker.result(timeout=20)["run"]["status"] == "COMPLETED"
    assert call(app, "GET", _path(receipt) + "/associations").status_code == 200


def test_evidence_read_uses_one_snapshot_and_rechecks_cached_cursor(registered, monkeypatch):
    environment, receipt = registered
    run_id = receipt["run_id"]
    environment.worker.execute(run_id)
    with sqlite3.connect(environment.store.filename) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
    app = environment.application()
    path = _path(receipt) + "/evidence"
    first = call(app, "GET", path, params={"limit": 1})
    assert first.status_code == 200
    cursor = first.json()["next_cursor"]
    assert cursor
    observed_view, release = Event(), Event()
    original = type(environment.store)._verify_completed_publication

    def pause(store, db, view):
        observed_view.set()
        assert release.wait(20)
        return original(store, db, view)

    with monkeypatch.context() as patch:
        patch.setattr(type(environment.store), "_verify_completed_publication", pause)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(call, app, "GET", path, params={"limit": 1, "cursor": cursor})
            try:
                assert observed_view.wait(20)
                with environment.store.transaction(write=True) as db:
                    _damage(
                        db,
                        "immutable_run_artifacts_delete",
                        "DELETE FROM run_artifacts WHERE run_id=? AND ref=?",
                        (run_id, run_id + ":scientific-result"),
                    )
            finally:
                release.set()
            response = pending.result(timeout=20)
            assert response.status_code == 200
            assert response.json()["items"][0]["kind"] == "OUTPUT_MANIFEST"
    assert_problem(
        call(app, "GET", path, params={"limit": 1, "cursor": cursor}),
        "listEvidence",
        "INTERNAL_ERROR",
    )
