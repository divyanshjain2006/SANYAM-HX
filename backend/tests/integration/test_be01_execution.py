"""Durable BE-01 verification with approved fixtures and injected test adapters."""

import sqlite3
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
from threading import Barrier, Event

import pytest
from test_application_http import call

from backend.app import __main__ as launcher
from backend.app.api.application import create_app
from backend.app.persistence import sqlite
from backend.app.persistence.publication import AcquisitionPublication, AcquisitionSlot
from backend.app.persistence.repository import DurableRepository
from backend.app.persistence.sqlite import SQLiteStore, StateConflict
from backend.app.repositories.fixtures import FixtureRepository
from backend.app.services.execution import (
    AssociationOutput,
    Execution,
    Method,
    ScientificCoreAdapter,
)
from backend.scientific_core import ScientificBundle, ScientificError, load_synthetic_bundle
from backend.scientific_core.identity import canonical_bytes, disposition_id, edge_id

pytestmark = pytest.mark.integration
DATASET = "dataset:be01-test"
FIXTURE = "dataset:synthetic-006"
METHOD = ("HAVERSINE_BASELINE", "draft-1")
SOURCE = "1dbd400d108d2a466801cbd27a11e329873239ad"


class FixtureOutput:
    """A test double projects the accepted fixture outcomes onto a test attempt."""

    def execute(self, inputs, config, run_id, selected_observation_ids):
        assert tuple(sorted(selected_observation_ids)) == selected_observation_ids
        assert set(selected_observation_ids) == {
            row["observation_id"] for row in inputs.data["observations"]
        }
        bundle = inputs.to_dict()
        edges = [
            dict(row, run_id=run_id, config_id=config.data["config_id"])
            for row in bundle["candidate_associations"]
        ]
        dispositions = [dict(row, run_id=run_id) for row in bundle["dispositions"]]
        for row in edges:
            row["edge_id"] = edge_id(row)
        for row in dispositions:
            row["disposition_id"] = disposition_id(run_id, row["observation_id"])
        return AssociationOutput(edges, dispositions)


def method(adapter=None, verify_fingerprint=None):
    return Method(
        *METHOD, SOURCE, (("test-adapter", "1"),), adapter or FixtureOutput(), verify_fingerprint
    )


@pytest.fixture
def provision(tmp_path):
    file = tmp_path / "research.sqlite3"
    store = SQLiteStore(file)
    fixture = FixtureRepository()
    detail = fixture.dataset(FIXTURE).detail
    detail["item"]["id"] = DATASET
    bundle = load_synthetic_bundle()
    store.register(detail, bundle)
    config = next(
        row["configuration"]
        for row in fixture.catalog("listPresets")
        if row["configuration"]["algorithm"] == METHOD[0]
    )
    return file, store, fixture, detail, bundle, config


def qualified(provision, adapter=None, verify_fingerprint=None):
    file, store, fixture, detail, _, config = provision
    store.qualify(DATASET, METHOD, detail["item"]["manifest"])
    execution_method = method(adapter, verify_fingerprint)
    worker = Execution(DurableRepository(store, fixture, {METHOD}), [execution_method])
    return file, store, worker, execution_method, config


def submit(app, config, *, dataset=DATASET, key="be01-test-key-0001", label="trial"):
    return call(
        app,
        "POST",
        "/api/v1/runs",
        headers={"Idempotency-Key": key},
        json={"dataset_id": dataset, "configuration": config, "experiment_label": label},
    )


def test_migration_registration_integrity_and_restart(provision):
    file, store, _, detail, bundle, _ = provision
    reopened = SQLiteStore(file)
    assert reopened.dataset(DATASET, "REAL") is None
    assert reopened.dataset(DATASET, "SYNTHETIC").detail == detail
    assert set(reopened.inputs(DATASET).records) == set(bundle.records)
    assert reopened.revision(DATASET)["sha256"]
    store.register(detail, bundle)
    change = deepcopy(detail)
    change["item"]["label"] = "replacement"
    with pytest.raises(ValueError, match="immutable identity"):
        reopened.register(change, bundle)
    change["item"]["id"] = "dataset:wrong-origin"
    change["item"]["data_origin"] = "REAL"
    with pytest.raises(ValueError, match="does not match"):
        reopened.register(change, bundle)
    with pytest.raises(ScientificError):
        reopened.qualify(DATASET, METHOD, dict(detail["item"]["manifest"], sha256="0" * 64))
    with sqlite3.connect(file) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (2,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    assert reopened.qualification(DATASET, METHOD) is None


def test_migration_failure_rolls_back_and_newer_versions_fail_closed(tmp_path, monkeypatch):
    file = tmp_path / "migration.sqlite3"
    with monkeypatch.context() as patch:
        patch.setattr(sqlite, "MIGRATIONS", ((*sqlite.MIGRATIONS[0], "invalid ddl"),))
        with pytest.raises(sqlite3.OperationalError):
            SQLiteStore(file)
    with sqlite3.connect(file) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (0,)
        assert db.execute("SELECT name FROM sqlite_master").fetchall() == []
    SQLiteStore(file)
    with sqlite3.connect(file) as db:
        db.execute("PRAGMA user_version = 400")
    with pytest.raises(ValueError, match="unsupported"):
        SQLiteStore(file)


def test_database_identity_and_file_permissions(tmp_path):
    file = tmp_path / "existing.sqlite3"
    with sqlite3.connect(file) as db:
        db.execute("CREATE TABLE unrelated (id INTEGER)")
    file.chmod(0o600)
    with pytest.raises(ValueError, match="not a SANYAM-HX database"):
        SQLiteStore(file)
    file.chmod(0o644)
    with pytest.raises(ValueError, match="private"):
        SQLiteStore(file)
    created = tmp_path / "private.sqlite3"
    SQLiteStore(created)
    assert created.stat().st_mode & 0o777 == 0o600


def test_acquisition_migration_preserves_preexisting_fixture_registration(tmp_path, monkeypatch):
    file = tmp_path / "version-one.sqlite3"
    fixture = FixtureRepository()
    detail = fixture.dataset(FIXTURE).detail
    bundle = load_synthetic_bundle()
    with monkeypatch.context() as patch:
        patch.setattr(sqlite, "MIGRATIONS", sqlite.MIGRATIONS[:1])
        original = SQLiteStore(file).register(detail, bundle)
    upgraded = SQLiteStore(file)
    assert upgraded.register(detail, bundle) == original
    assert len(upgraded.dataset(FIXTURE, "SYNTHETIC").observations) == 6
    assert upgraded.publication(FIXTURE) is None


def test_storage_constraints_and_failed_import_are_atomic(provision):
    _, store, _, detail, bundle, _ = provision
    graph = bundle.to_dict()
    graph["observations"][0]["ingested_at"] = "2000-01-02T00:00:00Z"
    distinct = deepcopy(detail)
    distinct["item"]["id"] = "dataset:conflicting-copy"
    with pytest.raises(ValueError, match="immutable identity"):
        store.register(distinct, ScientificBundle(graph, bundle.artifacts))
    assert store.dataset(distinct["item"]["id"], "SYNTHETIC") is None
    with pytest.raises(sqlite3.IntegrityError), store.transaction(write=True) as db:
        db.execute("INSERT INTO dataset_observations VALUES (?, ?)", (DATASET, "unknown"))
    with pytest.raises(sqlite3.IntegrityError), store.transaction(write=True) as db:
        db.execute("UPDATE observations SET payload = '{}'")
    with store.transaction() as db:
        assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)


def test_http_admission_gate_and_replay_across_restart(provision):
    file, store, _, detail, _, config = provision
    app = create_app(store=store, methods=[method()])

    def submission_status():
        return next(
            row["status"]
            for row in call(app, "GET", "/api/v1/capabilities").json()["features"]
            if row["key"] == "run-submission"
        )

    assert submission_status() == "DISABLED"
    assert {row["id"] for row in call(app, "GET", "/api/v1/datasets").json()["items"]} == {
        DATASET,
        FIXTURE,
    }
    assert len(call(app, "GET", "/api/v1/products").json()["items"]) == 2
    assert len(call(app, "GET", "/api/v1/observations?dataset_id=" + DATASET).json()["items"]) == 6
    assert submit(app, config).json()["code"] == "CAPABILITY_UNAVAILABLE"
    assert submit(app, config, dataset="dataset:missing").status_code == 404
    assert submit(app, config, dataset=FIXTURE).status_code == 409
    assert submit(app, dict(config, config_id="config:" + "0" * 64)).status_code == 422
    store.qualify(DATASET, METHOD, detail["item"]["manifest"])
    assert submission_status() == "AVAILABLE"
    algorithms = call(app, "GET", "/api/v1/algorithms").json()["items"]
    assert {row["id"]: row["availability"] for row in algorithms} == {
        "HAVERSINE_BASELINE": "EXECUTABLE",
        "DETERMINISTIC_FOOTPRINT": "NOT_IMPLEMENTED",
    }
    check = call(
        app,
        "POST",
        "/api/v1/configurations/validate",
        json={"dataset_id": DATASET, "selection": {"configuration": config}},
    )
    assert check.json()["verdict"] == "ADMISSIBLE"
    first = submit(app, config)
    assert first.status_code == 202, first.text
    assert first.json()["status"] == "PLANNED"
    location = first.headers["location"]
    read_only = create_app(store=SQLiteStore(file))
    assert call(read_only, "GET", location).json()["run"]["status"] == "PLANNED"
    assert call(read_only, "GET", location + "/associations").json()["code"] == "RESULTS_NOT_READY"
    evidence = call(read_only, "GET", location + "/evidence").json()["items"]
    assert [row["kind"] for row in evidence] == ["INPUT_MANIFEST"]
    exports = call(read_only, "GET", location + "/exports").json()["items"]
    assert {row["format"] for row in exports} == {"CSV", "GEOPACKAGE"}
    assert all(row["artifact"] is None and row["status"] == "NOT_IMPLEMENTED" for row in exports)
    assert submit(read_only, config).json() == first.json()
    assert submit(read_only, config, label="different").json()["code"] == "IDEMPOTENCY_CONFLICT"
    assert (
        submit(read_only, config, key="fresh-key-be01-0001").json()["code"]
        == "CAPABILITY_UNAVAILABLE"
    )


def test_concurrent_duplicate_admission_and_explicit_worker(provision):
    file, store, worker, executable, config = qualified(provision)
    start = Barrier(8)

    def admit(_):
        start.wait(10)
        return worker.admit(DATASET, config, None, "same-key")

    with ThreadPoolExecutor(8) as pool:
        receipts = list(pool.map(admit, range(8)))
    assert all(receipt == receipts[0] for receipt in receipts)
    run_id = receipts[0]["run_id"]
    reopened = SQLiteStore(file)
    assert reopened.pending(1) == (run_id,)
    assert reopened.pending(1, after=run_id) == ()
    app = create_app(store=reopened, methods=[executable])
    assert call(app, "GET", "/api/v1/runs/" + run_id).json()["run"]["status"] == "PLANNED"
    run = worker.execute(run_id)
    assert run["run"]["status"] == "COMPLETED", run
    assert run["summary"] == {
        "association_count": 6,
        "eligible_association_count": 4,
        "disposition_count": 6,
        "unmatched_observation_count": 1,
        "unevaluated_observation_count": 1,
    }
    second = worker.admit(DATASET, config, None, "new-attempt")
    repeat = worker.execute(second["run_id"])
    assert repeat["run"]["recipe_id"] == run["run"]["recipe_id"]
    assert repeat["summary"] == run["summary"]
    assert reopened.pending(1) == ()
    for kind, key in (("listAssociations", "edge_id"), ("listDispositions", "disposition_id")):
        first = sorted(
            [
                {k: v for k, v in r.items() if k not in {"run_id", key}}
                for r in reopened.results(kind, run_id)
            ],
            key=str,
        )
        again = sorted(
            [
                {k: v for k, v in r.items() if k not in {"run_id", key}}
                for r in reopened.results(kind, second["run_id"])
            ],
            key=str,
        )
        assert first == again
    assert worker.admit(DATASET, config, None, "same-key") == receipts[0]
    with pytest.raises(StateConflict):
        worker.execute(run_id)
    with pytest.raises(StateConflict):
        worker.abort(run_id)
    with store.transaction() as db:
        assert [
            r[0]
            for r in db.execute(
                "SELECT status FROM run_events WHERE run_id = ? ORDER BY rowid", (run_id,)
            )
        ] == ["PLANNED", "RUNNING", "COMPLETED"]
    associations = call(app, "GET", f"/api/v1/runs/{run_id}/associations?limit=1").json()
    assert len(associations["items"]) == 1 and associations["next_cursor"]


@pytest.mark.parametrize("failure", ["engine", "partial", "db"])
def test_failed_adapter_or_publication_keeps_no_final_rows(provision, failure):
    class ErrorAdapter(FixtureOutput):
        def execute(self, *args):
            if failure == "engine":
                raise RuntimeError("untrusted exception details")
            result = super().execute(*args)
            if failure == "partial":
                return AssociationOutput(result.associations, result.dispositions[:-1])
            return result

    _, store, worker, _, config = qualified(provision, ErrorAdapter())
    planned = worker.admit(DATASET, config, "fault injection", "one")
    if failure == "db":
        with store.transaction(write=True) as db:
            db.execute("""CREATE TRIGGER test_fail BEFORE INSERT ON run_artifacts
                BEGIN SELECT RAISE(ABORT, 'injected rollback after writing result rows'); END""")
    run = worker.execute(planned["run_id"])
    assert run["run"]["status"] == "FAILED"
    assert run["failure"]["code"] == (
        "PROCESSING_FAILED" if failure == "engine" else "PUBLICATION_FAILED"
    )
    assert run["summary"] is None and run["run"]["outputs"] == []
    assert store.results("listAssociations", planned["run_id"]) == []
    assert store.results("listDispositions", planned["run_id"]) == []
    assert len(store.results("listEvidence", planned["run_id"])) == 1
    assert "untrusted" not in str(run)


def test_claim_and_abort_prevent_late_publication(provision):
    entered, release = Event(), Event()

    class Delayed(FixtureOutput):
        def execute(self, *args):
            entered.set()
            assert release.wait(10)
            return super().execute(*args)

    _, store, worker, _, config = qualified(provision, Delayed())
    run_id = worker.admit(DATASET, config, None, "abort-test")["run_id"]
    with ThreadPoolExecutor(1) as pool:
        result = pool.submit(worker.execute, run_id)
        try:
            assert entered.wait(10)
            with pytest.raises(StateConflict):
                worker.execute(run_id)
            assert worker.abort(run_id)["run"]["status"] == "ABORTED"
        finally:
            release.set()
        assert result.result(timeout=10)["run"]["status"] == "ABORTED"
    assert len(store.results("listEvidence", run_id)) == 1


def test_changed_worker_revision_fails_closed_after_restart(provision):
    file, _, worker, executable, config = qualified(provision)
    run_id = worker.admit(DATASET, config, None, "pinned-worker-version")["run_id"]
    reopened = SQLiteStore(file)
    changed = replace(executable, source_commit="0" * 40)
    worker = Execution(DurableRepository(reopened, FixtureRepository(), {METHOD}), [changed])
    result = worker.execute(run_id)
    assert result["failure"]["code"] == "INPUT_INTEGRITY_FAILED"
    assert result["run"]["status"] == "FAILED" and not result["run"]["outputs"]


def test_optional_database_launcher_keeps_loopback_security(provision, monkeypatch):
    file, _, _, _, _, _ = provision
    monkeypatch.setattr("sys.argv", ["backend.app", "--database", str(file)])

    def invoke(app, **settings):
        assert settings["host"] == "127.0.0.1" and settings["port"] == 8000
        assert settings["ws"] == "none" and not settings["proxy_headers"]
        response = call(app, "GET", "/api/v1/datasets/" + DATASET)
        assert response.status_code == 200
        assert response.headers["X-Sanyam-Data-Origin"] == "SYNTHETIC"

    monkeypatch.setattr(launcher.uvicorn, "run", invoke)
    launcher.main()


def slot_request(slot):
    return {
        "number": slot.number,
        "source": slot.source,
        "platforms": list(slot.platforms),
        "region_crs84": [73, 26, 78, 30],
        "dates_utc": [slot.days[0], slot.days[-1]] if slot.days else [],
    }


def successful_receipt(slot, asset, rows, partition):
    if partition is None:
        reason = "VALIDATED_AVAILABILITY"
    else:
        reason = "VALIDATED_CSV_WITH_ROWS" if rows else "VALIDATED_ZERO_RETURNED_ROWS"
    return {
        "request": slot_request(slot),
        "disposition": "SUCCEEDED",
        "reason": reason,
        "structurally_valid": True,
        "parsed_rows": len(rows),
        "asset": asset,
        "rows": rows,
        "row_counts": partition,
        "response": {"status": 200, "body_complete": True, "admitted_bytes": asset["size_bytes"]},
    }


def platform_receipt(slot, disposition):
    return {
        "request_number": slot.number,
        "source": slot.source,
        "platform": slot.platforms[0],
        "disposition": disposition,
        "dates": [{"date": day, "coverage": "UNVERIFIED_COVERAGE"} for day in slot.days],
    }


def track_a_handoff(provision, scope="COMPLETE_RESPONSE_SET", *, exclude_member=False):
    _, store, _, detail, inputs, _ = provision
    detail = deepcopy(detail)
    dataset_id = f"dataset:handoff-{scope.lower().replace('_', '-')}"
    detail["item"]["id"] = dataset_id
    graph = inputs.to_dict()
    artifacts = dict(inputs.artifacts)
    days = ("2024-01-01",)
    control_ref = "fixture:be01-synthetic-control"
    artifacts[control_ref] = b"synthetic control fixture bytes"
    control_hash = sqlite.checksum(artifacts[control_ref])
    control_asset = {
        "asset_id": "asset:" + control_hash,
        "sha256": control_hash,
        "size_bytes": len(artifacts[control_ref]),
        "locator": control_ref,
        "data_origin": "SYNTHETIC",
    }
    slots = [AcquisitionSlot(1, "SYNTHETIC_CONTROL", ())]
    receipts = [successful_receipt(slots[0], control_asset, [], None)]
    platforms = []
    totals = Counter()
    for number, (asset, platform) in enumerate(
        zip(graph["raw_assets"], ("TERRA", "NOAA_20"), strict=True), 2
    ):
        asset_id = asset["asset_id"]
        rows = sorted(
            row["locator"]["ordinal"]
            for row in graph["source_records"]
            if row["asset_id"] == asset_id
        )
        dispositions = [
            {
                "ordinal": ordinal,
                "platform": platform,
                "disposition": "ACCEPTED",
                "locator": {"asset_id": asset_id, "logical_record_ordinal": ordinal},
            }
            for ordinal in rows
        ]
        if exclude_member and number == 2:
            dispositions[-1]["disposition"] = "EXCLUDED"
        counts = Counter(row["disposition"].lower() for row in dispositions)
        counts = dict(
            parsed=len(rows),
            **{key: counts[key] for key in ("accepted", "quarantined", "excluded")},
        )
        totals.update(counts)
        slot = AcquisitionSlot(number, f"SYNTHETIC_{platform}", (platform,), days)
        slots.append(slot)
        receipts.append(successful_receipt(slot, asset, dispositions, counts))
        platforms.append(platform_receipt(slot, "PLATFORM_ROWS_RETURNED"))
    if scope != "COMPLETE_RESPONSE_SET":
        slot = AcquisitionSlot(4, "SYNTHETIC_AQUA", ("AQUA",), days)
        slots.append(slot)
        receipts.append(
            {
                "request": slot_request(slot),
                "disposition": "FAILED",
                "reason": "QUOTA_FAILURE",
                "row_counts": None,
                "rows": [],
                "asset": None,
                "response": {"status": 429},
            }
        )
        platforms.append(platform_receipt(slot, "QUOTA_FAILURE"))
    manifest = {
        "data_origin": "SYNTHETIC",
        "acquisition_scope": scope,
        "receipts": receipts,
        "platforms": platforms,
        "request_counts": {
            "planned": len(slots),
            "attempted": len(slots),
            "succeeded": len(slots) - int(scope != "COMPLETE_RESPONSE_SET"),
            "failed": int(scope != "COMPLETE_RESPONSE_SET"),
            "unattempted": 0,
        },
        "request_execution": "COMPLETE_REQUEST_EXECUTION"
        if scope == "COMPLETE_RESPONSE_SET"
        else "INCOMPLETE_REQUEST_EXECUTION",
        "area_row_counts": dict(totals),
    }
    manifest_ref = "fixture:be01-synthetic-acquisition"
    artifacts[manifest_ref] = canonical_bytes(manifest)
    manifest_entry = {"ref": manifest_ref, "sha256": sqlite.checksum(artifacts[manifest_ref])}
    qual_ref = "fixture:be01-synthetic-qualification"
    artifacts[qual_ref] = canonical_bytes(
        {
            "version": "1",
            "dataset_id": dataset_id,
            "data_origin": "SYNTHETIC",
            "algorithm": METHOD[0],
            "algorithm_version": METHOD[1],
            "acquisition_manifest_sha256": manifest_entry["sha256"],
            "decision": "QUALIFIED",
        }
    )
    return (
        store,
        detail,
        ScientificBundle(graph, artifacts),
        AcquisitionPublication(manifest_entry, slots=tuple(slots), region_crs84=(73, 26, 78, 30)),
        {"ref": qual_ref, "sha256": sqlite.checksum(artifacts[qual_ref])},
    )


@pytest.mark.parametrize("scope", ["COMPLETE_RESPONSE_SET", "PARTIAL_ACQUISITION"])
def test_scoped_acquisition_publication_replay_and_qualification(provision, scope):
    store, detail, bundle, acquisition, decision = track_a_handoff(provision, scope)
    dataset_id = detail["item"]["id"]
    first = store.register(detail, bundle, acquisition=acquisition)
    reopened = SQLiteStore(store.filename)
    assert first == reopened.register(detail, bundle, acquisition=acquisition)
    assert first["revision"] == reopened.revision(dataset_id)
    assert len(reopened.dataset(dataset_id, "SYNTHETIC").observations) == 6
    assert reopened.dataset(dataset_id, "REAL") is None
    assert reopened.publication(dataset_id)["row_counts"]["accepted"] == 6
    assert reopened.qualification(dataset_id, METHOD) is None
    with pytest.raises(ValueError, match="separate scientific evidence"):
        reopened.qualify(dataset_id, METHOD, dict(acquisition.manifest))
    if scope == "PARTIAL_ACQUISITION":
        with pytest.raises(ValueError, match="complete acquisition"):
            reopened.qualify(dataset_id, METHOD, decision)
        assert (
            reopened.dataset(dataset_id, "SYNTHETIC").detail["warnings"][-1]["code"]
            == "PARTIAL_EVIDENCE"
        )
        assert (
            submit(
                create_app(store=reopened, methods=[method()]), provision[-1], dataset=dataset_id
            ).status_code
            == 409
        )
    else:
        with pytest.raises(ValueError):
            reopened.qualify(dataset_id, (METHOD[0], "other-version"), decision)
        reopened.qualify(dataset_id, METHOD, decision)
        assert reopened.qualification(dataset_id, METHOD) == decision
        assert (
            submit(
                create_app(store=reopened, methods=[method()]), provision[-1], dataset=dataset_id
            ).status_code
            == 202
        )


@pytest.mark.parametrize(
    "scope,exclude,match",
    [
        ("FAILED_ACQUISITION", False, "cannot publish"),
        ("COMPLETE_RESPONSE_SET", True, "do not reconcile"),
    ],
)
def test_refused_acquisition_and_excluded_rows_cannot_publish(provision, scope, exclude, match):
    store, detail, bundle, acquisition, _ = track_a_handoff(
        provision, scope, exclude_member=exclude
    )
    with pytest.raises(ValueError, match=match):
        store.register(detail, bundle, acquisition=acquisition)
    assert store.dataset(detail["item"]["id"], "SYNTHETIC") is None


def test_acquisition_publication_rolls_back_after_membership_insert(provision):
    store, detail, bundle, acquisition, _ = track_a_handoff(provision)
    with store.transaction(write=True) as db:
        db.execute("""CREATE TRIGGER test_publication_rollback BEFORE INSERT ON dataset_publications
            BEGIN SELECT RAISE(ABORT, 'injected publication failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="injected publication failure"):
        store.register(detail, bundle, acquisition=acquisition)
    dataset = detail["item"]["id"]
    assert store.dataset(dataset, "SYNTHETIC") is None
    with store.transaction() as db:
        assert (
            db.execute(
                "SELECT 1 FROM dataset_observations WHERE dataset_id = ?", (dataset,)
            ).fetchall()
            == []
        )
        assert (
            db.execute(
                "SELECT 1 FROM dataset_artifacts WHERE dataset_id = ?", (dataset,)
            ).fetchall()
            == []
        )


def synthetic_fingerprint(bundle, _configuration):
    """Fingerprint only the synthetic graph for the detached adapter tests."""
    graph = bundle.to_dict()
    graph["observations"].sort(key=lambda row: row["observation_id"])
    return "SYNTHETIC_TEST_V1", sqlite.checksum(canonical_bytes(graph))


def test_algorithm_result_bridge_persists_canonical_provenance(provision):
    _, _, _, _, inputs, _ = provision
    fingerprint = synthetic_fingerprint(inputs, None)[1]
    emitted = {}

    class Result:
        def __init__(self, payload):
            self.payload = payload

        def to_dict(self):
            return self.payload

    def callable_fixture(bundle, config, *, run_id, qc_exclusion_ids):
        assert qc_exclusion_ids == ()
        result = FixtureOutput().execute(
            bundle,
            config,
            run_id,
            tuple(sorted(o["observation_id"] for o in bundle.data["observations"])),
        )
        emitted["associations"] = canonical_bytes(
            sorted(
                result.associations,
                key=lambda row: (row["modis_observation_id"], row["viirs_observation_id"]),
            )
        )
        emitted["dispositions"] = canonical_bytes(
            sorted(result.dispositions, key=lambda row: row["observation_id"])
        )
        return Result(
            {
                "candidate_associations": result.associations,
                "dispositions": result.dispositions,
                "provenance": {
                    "run_id": run_id,
                    "configuration": config.to_dict(),
                    "data_origin": "SYNTHETIC",
                    "input_records_sha256": fingerprint,
                    "input_records_encoding": "SYNTHETIC_TEST_V1",
                    "source_assets": [
                        {"asset_id": row["asset_id"], "sha256": row["sha256"]}
                        for row in bundle.data["raw_assets"]
                    ],
                    "selected_qc_exclusion_ids": [],
                },
            }
        )

    _, store, worker, _, config = qualified(
        provision, ScientificCoreAdapter(callable_fixture), synthetic_fingerprint
    )
    run_id = worker.admit(DATASET, config, None, "synthetic-bridge-test")["run_id"]
    result = worker.execute(run_id)["run"]
    assert result["status"] == "COMPLETED"
    manifest = next(
        item for item in result["outputs"] if item["ref"].endswith(":method-provenance")
    )
    with store.transaction() as db:
        (payload,) = db.execute(
            "SELECT content FROM run_artifacts WHERE run_id = ? AND ref = ?",
            (run_id, manifest["ref"]),
        ).fetchone()
        for kind, expected in emitted.items():
            (actual,) = db.execute(
                "SELECT content FROM run_artifacts WHERE run_id = ? AND ref = ?",
                (run_id, f"{run_id}:{kind}"),
            ).fetchone()
            assert actual == expected
    assert sqlite.checksum(payload) == manifest["sha256"] and fingerprint.encode() in payload
