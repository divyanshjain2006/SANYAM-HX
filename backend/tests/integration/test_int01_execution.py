"""Exercise the isolated binding through the normal admission and publication path."""

import multiprocessing as mp
import sqlite3
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest
from test_application_http import assert_problem, call

from backend.app.api.application import create_app
from backend.app.persistence.attempt_inputs import effective_configuration
from backend.app.persistence.execution_origin import (
    ALG01_COMPUTED,
    FIXTURE_SIMULATION,
    ORIGIN_FIELD,
)
from backend.app.persistence.results import AssociationOutput
from backend.app.persistence.sqlite import StateConflict
from backend.app.schemas.contract import get_contract
from backend.app.services.errors import ProblemError
from backend.app.services.execution import Execution
from backend.app.services.int01 import SyntheticVerification
from backend.scientific_core import Record, ScientificBundle, haversine_configuration
from backend.scientific_core.fixtures import load_synthetic_bundle
from backend.scientific_core.identity import canonical_bytes, recipe_id
from backend.scientific_core.matching.baseline import _prepare, prepare_input_fingerprint

_DATASET = "dataset:int01-backend-test"


def _config():
    return haversine_configuration(algorithm_version="alg-01-v1", earth_radius_m=6371000).to_dict()


def _register(env, bundle=None):
    detail = deepcopy(env.catalog.dataset("dataset:synthetic-006").detail)
    detail["item"]["id"] = _DATASET
    return env.register_fixture(detail, bundle or load_synthetic_bundle())


def _qc_bundle():
    admitted = load_synthetic_bundle()
    source = admitted.to_dict()
    qc = source["qc_results"][0]
    qc["outcome"] = "FAIL"
    return ScientificBundle(source, admitted.artifacts), qc


def _claim(env, run_id):
    env.worker._state(env.worker._attempt(run_id), "PLANNED", "RUNNING")


def _artifacts(env, run_id):
    with env.store.transaction() as db:
        return dict(db.execute("SELECT ref,content FROM run_artifacts WHERE run_id=?", (run_id,)))


def _assert_unpublished(env, run_id, status):
    assert env.store.run(run_id)["run"]["status"] == status
    assert not env.store.results("listAssociations", run_id)
    assert not env.store.results("listDispositions", run_id)
    assert set(_artifacts(env, run_id)) == {env.store.attempt_inputs(run_id).pin.artifact["ref"]}


def test_int01_explicit_environment_uses_existing_api_and_preserves_default(tmp_path):
    environment = SyntheticVerification(tmp_path / "explicit.sqlite3")
    _register(environment)
    path = "/api/v1/algorithms"
    default = call(create_app(store=environment.store), "GET", path).json()["items"]
    assert not any(row["version"] == "alg-01-v1" for row in default)
    app = environment.application()
    enabled = call(app, "GET", path).json()["items"]
    row = next(row for row in enabled if row["version"] == "alg-01-v1")
    assert row["availability"] == "EXECUTABLE"
    config = _config()
    response = call(
        app,
        "POST",
        "/api/v1/runs",
        headers={"Idempotency-Key": "int01-http-receipt"},
        json={"dataset_id": _DATASET, "configuration": config},
    )
    assert response.status_code == 202, response.text
    run_id = response.json()["run_id"]
    planned = call(app, "GET", f"/api/v1/runs/{run_id}").json()["run"]
    assert planned["execution_parameters"][ORIGIN_FIELD] == ALG01_COMPUTED
    assert planned["status"] == "PLANNED" and not planned["outputs"]
    assert call(app, "GET", f"/api/v1/runs/{run_id}/associations").status_code == 409
    published = environment.worker.execute(run_id)
    assert published["run"]["status"] == "COMPLETED"
    assert published["run"]["execution_parameters"] == planned["execution_parameters"]
    assert published["run"]["recipe_id"] == planned["recipe_id"] == recipe_id(planned)
    unmarked = deepcopy(planned)
    del unmarked["execution_parameters"][ORIGIN_FIELD]
    assert recipe_id(unmarked) != planned["recipe_id"]
    assert (
        ORIGIN_FIELD.encode() not in _artifacts(environment, run_id)[f"{run_id}:scientific-result"]
    )
    response = call(app, "GET", f"/api/v1/runs/{run_id}/dispositions")
    assert response.status_code == 200 and len(response.json()["items"]) == 6


def test_int01_pinned_qc_survives_reconfigured_admission_and_is_atomic(tmp_path):
    bundle, qc = _qc_bundle()
    db = tmp_path / "qc.sqlite3"
    first = SyntheticVerification(db, qc_exclusion_ids=(qc["qc_id"],))
    revision = _register(first, bundle)["revision"]
    cfg = _config()
    receipt = first.worker.admit(_DATASET, cfg, None, "int01-pinned-qc")
    run_id = receipt["run_id"]
    admitted = first.store.attempt_inputs(run_id)
    assert admitted.pin.revision == revision and admitted.pin.qc_ids == (qc["qc_id"],)
    assert all(
        admitted.bundle.artifacts[ref] == content for ref, content in bundle.artifacts.items()
    )
    assert first.worker.admit(_DATASET, cfg, None, "int01-pinned-qc") == receipt
    reconfigured = SyntheticVerification(db)
    with pytest.raises(ProblemError) as conflict:
        reconfigured.worker.admit(_DATASET, cfg, None, "int01-pinned-qc")
    assert conflict.value.code == "IDEMPOTENCY_CONFLICT"

    published = reconfigured.worker.execute(run_id)
    assert published["run"]["status"] == "COMPLETED"
    [excluded] = [
        row
        for row in reconfigured.store.results("listDispositions", run_id)
        if row["observation_id"] == qc["observation_id"]
    ]
    assert excluded["state"] == "NOT_EVALUATED"
    assert "SELECTED_QC_FAILURE" in excluded["reason_codes"]
    exact = reconfigured.method.adapter.execute_pinned(
        admitted.bundle,
        effective_configuration(Record("AssociationConfig", cfg)),
        run_id,
        admitted.pin.qc_ids,
    )
    assert _artifacts(reconfigured, run_id)[f"{run_id}:scientific-result"] == canonical_bytes(
        {
            "provenance": exact.provenance,
            "candidate_associations": list(exact.associations),
            "dispositions": list(exact.dispositions),
        }
    )
    with pytest.raises(StateConflict):
        reconfigured.worker.execute(run_id)


def test_int01_invalid_qc_is_rejected_before_an_attempt(tmp_path):
    bundle, qc = _qc_bundle()
    env = SyntheticVerification(tmp_path / "missing-qc.sqlite3", qc_exclusion_ids=(qc["qc_id"],))
    _register(env)
    with pytest.raises(ProblemError) as error:
        env.worker.admit(_DATASET, _config(), None, "invalid-int01-selection")
    assert error.value.code == "INVALID_PARAMETER"
    assert env.store.pending(10) == ()
    duplicated = SyntheticVerification(
        tmp_path / "duplicate.sqlite3", qc_exclusion_ids=(qc["qc_id"],) * 2
    )
    _register(duplicated, bundle)
    with pytest.raises(ProblemError) as error:
        duplicated.worker.admit(_DATASET, _config(), None, "duplicate-int01-selection")
    assert error.value.code == "INVALID_PARAMETER"
    assert duplicated.store.pending(10) == ()


@pytest.mark.parametrize("kind", ["fingerprint", "malformed-result", "fault-after-status"])
def test_int01_failed_completion_keeps_preexisting_input_pin(tmp_path, kind):
    env = SyntheticVerification(tmp_path / "failure.sqlite3")
    _register(env)
    cfg = _config()
    run_id = env.worker.admit(_DATASET, cfg, None, f"int01-complete-{kind}")["run_id"]
    _claim(env, run_id)
    view = env.store.run(run_id)
    admitted = env.store.attempt_inputs(run_id)
    config = Record("AssociationConfig", cfg)
    result = env.method.adapter.execute_pinned(admitted.bundle, config, run_id, ())
    verify = env.method.scoped_verifier
    failure = ValueError
    if kind == "fingerprint":

        def wrong(_bundle, _cfg, _qc):
            return admitted.pin.fingerprint[0], "0" * 64

        verify = wrong
    elif kind == "malformed-result":
        result = AssociationOutput(result.associations, result.dispositions[:-1], result.provenance)
    else:
        failure = sqlite3.IntegrityError
        with env.store.transaction(write=True) as db:
            db.execute("""
                CREATE TRIGGER abort_int01_publication BEFORE INSERT ON run_artifacts
                WHEN NEW.ref LIKE '%:scientific-result'
                BEGIN SELECT RAISE(ABORT, 'synthetic interruption'); END
            """)
    with pytest.raises(failure):
        env.store.complete(
            run_id, view["run"]["started_at"], result, verify_selected_fingerprint=verify
        )
    _assert_unpublished(env, run_id, "RUNNING")


def _pause_after_rows(database, attempt, conn):
    env = SyntheticVerification(Path(database))
    insert = env.store._insert_results

    def pause(db, view, rows):
        insert(db, view, rows)
        if "listAssociations" in rows:
            conn.send("terminal rows written")
            conn.recv()

    env.store._insert_results = pause
    env.worker.execute(attempt)


def test_int01_worker_exit_rolls_back_and_fresh_attempt_keeps_science_pins(tmp_path):
    db = tmp_path / "worker.sqlite3"
    env = SyntheticVerification(db)
    _register(env)
    cfg = _config()
    receipt = env.worker.admit(_DATASET, cfg, None, "int01-interrupted")
    attempt = receipt["run_id"]
    before = env.store.attempt_inputs(attempt).pin
    context = mp.get_context("spawn")
    parent, child = context.Pipe()
    process = context.Process(target=_pause_after_rows, args=(str(db), attempt, child))
    process.start()
    child.close()
    try:
        assert parent.poll(25) and parent.recv() == "terminal rows written"
        _assert_unpublished(env, attempt, "RUNNING")
    finally:
        process.kill()
        process.join(15)
        parent.close()
    assert process.exitcode == -9
    reopened = SyntheticVerification(db)
    _assert_unpublished(reopened, attempt, "RUNNING")
    assert reopened.store.attempt_inputs(attempt).pin == before
    assert reopened.worker.abort(attempt)["run"]["status"] == "ABORTED"
    assert reopened.worker.admit(_DATASET, cfg, None, "int01-interrupted") == receipt
    retry = reopened.worker.admit(_DATASET, cfg, None, "int01-reconciled")["run_id"]
    assert retry != attempt and reopened.store.attempt_inputs(retry).pin == before
    assert reopened.worker.execute(retry)["run"]["status"] == "COMPLETED"


@pytest.mark.parametrize("corruption", ["source-bytes", "missing-locator", "qc-pin"])
def test_int01_reconstruction_fails_closed_on_changed_provenance(tmp_path, corruption):
    env = SyntheticVerification(tmp_path / "corruption.sqlite3")
    _register(env)
    run_id = env.worker.admit(_DATASET, _config(), None, f"int01-provenance-{corruption}")["run_id"]
    admitted = env.store.attempt_inputs(run_id)
    source = admitted.bundle.data["raw_assets"][0]["locator"]
    with env.store.transaction(write=True) as db:
        # Test a damaged disposable database in addition to normal trigger enforcement.
        if corruption == "source-bytes":
            db.execute("DROP TRIGGER immutable_dataset_artifacts_update")
            db.execute(
                "UPDATE dataset_artifacts SET content=? WHERE dataset_id=? AND ref=?",
                (b"wrong source", _DATASET, source),
            )
        elif corruption == "missing-locator":
            db.execute("DROP TRIGGER immutable_dataset_artifacts_delete")
            db.execute(
                "DELETE FROM dataset_artifacts WHERE dataset_id=? AND ref=?", (_DATASET, source)
            )
        else:
            db.execute("DROP TRIGGER immutable_run_artifacts_update")
            db.execute(
                "UPDATE run_artifacts SET content=? WHERE run_id=? AND ref=?",
                (b"{}", run_id, admitted.pin.artifact["ref"]),
            )
    result = env.worker.execute(run_id)
    assert result["run"]["status"] == "FAILED"
    assert result["failure"]["code"] == "INPUT_INTEGRITY_FAILED"
    assert not result["run"]["outputs"] and not env.store.results("listAssociations", run_id)


def test_int01_preserves_legacy_bundle_with_similar_opaque_ref(tmp_path):
    from test_be01_execution import METHOD, method

    from backend.app.persistence.repository import DurableRepository

    environment = SyntheticVerification(tmp_path / "legacy-ref.sqlite3")
    repository = environment.catalog
    original = load_synthetic_bundle()
    detail = deepcopy(repository.dataset("dataset:synthetic-006").detail)
    item = detail["item"]
    original_ref = item["manifest"]["ref"]
    item["id"] = _DATASET
    item["manifest"] = dict(item["manifest"], ref="int01-inputs:legacy-opaque")
    bundle = ScientificBundle(
        original.to_dict(),
        dict(original.artifacts) | {item["manifest"]["ref"]: original.artifacts[original_ref]},
    )
    environment.store.register(detail, bundle)
    environment.store.qualify(_DATASET, METHOD, item["manifest"])
    worker = Execution(DurableRepository(environment.store, repository, {METHOD}), (method(),))
    config = next(
        preset["configuration"]
        for preset in repository.catalog("listPresets")
        if preset["configuration"]["algorithm"] == METHOD[0]
    )
    attempt = worker.admit(_DATASET, config, None, "int01-legacy-opaque")["run_id"]
    completed = worker.execute(attempt)["run"]
    assert completed["status"] == "COMPLETED"
    assert completed["execution_parameters"][ORIGIN_FIELD] == FIXTURE_SIMULATION
    assert completed["data_origin"] == "SYNTHETIC"
    assert environment.store.attempt_inputs(attempt).pin is None


@pytest.mark.parametrize(
    ("path", "field", "value", "problem"),
    [
        ("/api/v1/runs", ORIGIN_FIELD, ALG01_COMPUTED, "INVALID_PARAMETER"),
        (
            "/api/v1/runs",
            "execution_parameters",
            {ORIGIN_FIELD: ALG01_COMPUTED},
            "INVALID_PARAMETER",
        ),
        ("/api/v1/runs", "data_origin", "REAL", "INVALID_PARAMETER"),
        (f"/api/v1/runs?{ORIGIN_FIELD}={ALG01_COMPUTED}", None, None, "INVALID_REQUEST"),
    ],
)
def test_int01_rejects_public_origin_injection(tmp_path, path, field, value, problem):
    environment = SyntheticVerification(tmp_path / "no-client-origin.sqlite3")
    _register(environment)
    payload = {"dataset_id": _DATASET, "configuration": _config()}
    if field is not None:
        payload[field] = value
    response = call(
        environment.application(),
        "POST",
        path,
        headers={"Idempotency-Key": "int01-origin-injection"},
        json=payload,
    )
    assert_problem(response, "submitRun", problem)
    assert not environment.store.pending(10)


def test_int01_origin_persists_across_restart_and_replay(tmp_path):
    path = tmp_path / "origin.sqlite3"
    first = SyntheticVerification(path)
    _register(first)
    cfg = _config()
    receipt = first.worker.admit(_DATASET, cfg, None, "int01-origin-replay")
    assert ORIGIN_FIELD not in receipt
    run_id = receipt["run_id"]
    before = first.store.run(run_id)["run"]
    second = SyntheticVerification(path)
    assert second.worker.admit(_DATASET, cfg, None, "int01-origin-replay") == receipt
    done = second.worker.execute(run_id)["run"]
    third = SyntheticVerification(path)
    again = call(third.application(), "GET", f"/api/v1/runs/{run_id}")
    assert again.status_code == 200 and again.json()["run"] == done
    assert third.worker.admit(_DATASET, cfg, None, "int01-origin-replay") == receipt
    assert before["recipe_id"] == done["recipe_id"]
    assert again.json()["run"]["execution_parameters"][ORIGIN_FIELD] == ALG01_COMPUTED
    assert {item["ref"] for item in done["outputs"]} >= {
        f"{run_id}:scientific-result",
        f"{run_id}:method-provenance",
        f"{run_id}:output-manifest",
    }


def test_int01_unmarked_legacy_recipe_completes_and_replays_without_backfill(tmp_path, monkeypatch):
    from backend.app.services import execution

    path = tmp_path / "legacy-origin.sqlite3"
    first = SyntheticVerification(path)
    _register(first)
    with monkeypatch.context() as changes:
        changes.setattr(execution, "execution_origin", lambda *_: None)
        receipt = first.worker.admit(_DATASET, _config(), None, "int01-legacy-replay")
    run_id = receipt["run_id"]
    before = first.store.run(run_id)["run"]
    assert ORIGIN_FIELD not in before["execution_parameters"]
    restarted = SyntheticVerification(path)
    assert restarted.worker.admit(_DATASET, _config(), None, "int01-legacy-replay") == receipt
    done = restarted.worker.execute(run_id)["run"]
    response = call(restarted.application(), "GET", f"/api/v1/runs/{run_id}")
    assert response.status_code == 200 and response.json()["run"] == done
    assert done["status"] == "COMPLETED" and done["recipe_id"] == before["recipe_id"]
    assert ORIGIN_FIELD not in done["execution_parameters"]


@pytest.mark.parametrize("corruption", ["unknown-origin", "opposite-origin", "recipe"])
def test_int01_schema_valid_origin_contradictions_fail_closed(tmp_path, corruption):
    environment = SyntheticVerification(tmp_path / "corrupted-origin.sqlite3")
    _register(environment)
    run_id = environment.worker.admit(_DATASET, _config(), None, "int01-origin-corrupt")["run_id"]
    _claim(environment, run_id)
    view = environment.store.run(run_id)
    original = environment.store.attempt_inputs(run_id)
    run = view["run"]
    if corruption == "recipe":
        run["recipe_id"] = f"recipe:{'0' * 64}"
    else:
        run["execution_parameters"][ORIGIN_FIELD] = (
            "FUTURE_VALUE" if corruption == "unknown-origin" else FIXTURE_SIMULATION
        )
        run["recipe_id"] = recipe_id(run)
    contract = get_contract()
    assert contract.accepts(contract.response_schema("getRun", 200), view)
    with environment.store.transaction(write=True) as db:
        update = "UPDATE processing_runs SET view=? WHERE id=?"
        change = canonical_bytes(view).decode(), run_id
        with pytest.raises(sqlite3.IntegrityError, match="invalid run transition"):
            db.execute(update, change)
        # Simulate out-of-band damage after verifying the normal SQL guard.
        db.execute("DROP TRIGGER run_transition")
        db.execute(update, change)
    config = effective_configuration(Record("AssociationConfig", _config()))
    output = environment.method.adapter.execute_pinned(original.bundle, config, run_id, ())
    with pytest.raises(ValueError, match="Execution origin disagrees"):
        environment.store.complete(
            run_id,
            run["started_at"],
            output,
            verify_selected_fingerprint=environment.method.scoped_verifier,
        )
    _assert_unpublished(environment, run_id, "RUNNING")
    assert call(environment.application(), "GET", f"/api/v1/runs/{run_id}").status_code == 500


def test_int01_computed_identity_requires_the_accepted_registry_binding(tmp_path):
    environment = SyntheticVerification(tmp_path / "unsupported-method.sqlite3")
    _register(environment)
    substituted = replace(environment.method.adapter, method=lambda *_args, **_options: None)
    unsupported = replace(environment.method, adapter=substituted)
    worker = Execution(environment.worker.repository, (unsupported,))
    assert not worker.available(_DATASET, _config())
    with pytest.raises(ProblemError) as error:
        worker.admit(_DATASET, _config(), None, "int01-mock-computed")
    assert error.value.code == "CAPABILITY_UNAVAILABLE"
    assert not environment.store.pending(10)


@pytest.mark.parametrize("exclude", [False, True])
def test_int01_supported_fingerprint_matches_accepted_preparation_on_reloaded_inputs(
    tmp_path, exclude
):
    bundle, qc = _qc_bundle()
    qc_ids = (qc["qc_id"],) if exclude else ()
    path = tmp_path / "prepare.sqlite3"
    environment = SyntheticVerification(path, qc_exclusion_ids=qc_ids)
    _register(environment, bundle)
    run_id = environment.worker.admit(_DATASET, _config(), None, "int01-fingerprint-interface")[
        "run_id"
    ]
    restarted = SyntheticVerification(path)
    admitted = restarted.store.attempt_inputs(run_id)
    config = effective_configuration(Record("AssociationConfig", _config()))
    legacy = _prepare(admitted.bundle, config, admitted.pin.qc_ids).provenance
    expected = (legacy["input_records_encoding"], legacy["input_records_sha256"])
    assert isinstance(expected[0], str) and isinstance(expected[1], str)
    assert expected == prepare_input_fingerprint(
        admitted.bundle, config, qc_exclusion_ids=iter(qc_ids)
    )
    assert expected == admitted.pin.fingerprint
    assert restarted.worker.execute(run_id)["run"]["status"] == "COMPLETED"


def test_int01_completed_origin_requires_verified_publication_references(tmp_path):
    environment = SyntheticVerification(tmp_path / "missing-publication.sqlite3")
    _register(environment)
    run_id = environment.worker.admit(
        _DATASET, _config(), None, "int01-missing-published-evidence"
    )["run_id"]
    view = environment.worker.execute(run_id)
    assert view["run"]["status"] == "COMPLETED"
    view["run"]["outputs"] = [
        item for item in view["run"]["outputs"] if not item["ref"].endswith(":method-provenance")
    ]
    contract = get_contract()
    assert contract.accepts(contract.response_schema("getRun", 200), view)
    with environment.store.transaction(write=True) as db:
        db.execute("DROP TRIGGER run_transition")
        db.execute(
            "UPDATE processing_runs SET view=? WHERE id=?",
            (canonical_bytes(view).decode(), run_id),
        )
    assert_problem(
        call(environment.application(), "GET", f"/api/v1/runs/{run_id}"),
        "getRun",
        "INTERNAL_ERROR",
    )
