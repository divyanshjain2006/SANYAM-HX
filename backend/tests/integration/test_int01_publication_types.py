"""Check JSON types across the entire synthetic publication before pagination."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Event

import pytest
from test_application_http import assert_problem, call
from test_int01_completed_integrity import _ROUTES, _assert_closed, _damage, _path
from test_int01_execution import _DATASET, _config

from backend.app.services.int01 import SyntheticVerification
from backend.scientific_core import ScientificBundle, parse_json
from backend.scientific_core.identity import canonical_bytes, recipe_id
from backend.tests.scientific.alg01_fixtures import SyntheticPoint, synthetic_payload

_REMOVE = object()
_MUTATIONS = [
    ("summary-one-to-true", "view", ("summary", "unmatched_observation_count"), 1, True),
    ("summary-zero-to-false", "view", ("summary", "unevaluated_observation_count"), 0, False),
    ("summary-numeric-string", "view", ("summary", "association_count"), 4, "4"),
    ("association-one-to-true", "association", ("acquisition_delta_s",), 1, True),
    ("association-reasons-object-to-array", "association", ("missing_reasons",), dict, []),
    ("boolean-flag-to-number", "view", ("run", "execution_parameters", "test_flag"), True, 1),
    ("export-null-to-missing", "export", ("artifact",), None, _REMOVE),
    ("evidence-checksum-string-to-number", "evidence", ("artifact", "sha256"), str, 1),
    ("disposition-reasons-array-to-object", "disposition", ("reason_codes",), list, {}),
    ("declared-output-array-order", "view", ("run", "outputs"), list, "reverse"),
    (
        "method-provenance-qc-array-to-object",
        "provenance",
        ("selected_qc_exclusion_ids",),
        [],
        {},
    ),
]
_KIND = {
    "association": "listAssociations",
    "disposition": "listDispositions",
    "evidence": "listEvidence",
    "export": "listExports",
}


def _completed(tmp_path, monkeypatch, *, boolean_flag=False):
    env = SyntheticVerification(tmp_path / "types.sqlite3")
    graph, artifacts = synthetic_payload(
        [
            SyntheticPoint("MODIS", (0, 0), 0),
            SyntheticPoint("MODIS", (0, 0), 2),
            SyntheticPoint("VIIRS", (0, 0), 0),
            SyntheticPoint("VIIRS", (0, 0), 1),
            SyntheticPoint("VIIRS", (25, 25), 1),
        ]
    )
    detail = env.catalog.dataset("dataset:synthetic-006").detail
    detail["item"].update(id=_DATASET, manifest=graph["runs"][0]["manifest"])
    env.register_fixture(detail, ScientificBundle(graph, artifacts))
    if boolean_flag:
        admit = env.store.admit

        def add_server_flag(scope, key, digest, view, label, *, input_pin):
            run = view["run"]
            run["execution_parameters"]["test_flag"] = True
            run["recipe_id"] = recipe_id(run)
            return admit(scope, key, digest, view, label, input_pin=input_pin)

        monkeypatch.setattr(env.store, "admit", add_server_flag)
    receipt = env.worker.admit(_DATASET, _config(), None, "int01-publication-types")
    assert env.worker.execute(receipt["run_id"])["run"]["status"] == "COMPLETED"
    return env, receipt


def _cursor_requests(app, receipt):
    return [
        (suffix, call(app, "GET", _path(receipt) + suffix, params={"limit": 1}))
        for suffix in list(_ROUTES)[1:]
    ]


def _projection(db, run_id, target):
    kind = _KIND[target]
    records = [
        (ident, parse_json(raw))
        for ident, raw in db.execute(
            "SELECT id, payload FROM run_results WHERE run_id=? AND kind=? ORDER BY id",
            (run_id, kind),
        )
    ]
    if target == "association":
        # The corrupted row must be outside the first page.
        return next((ident, row) for ident, row in records[1:] if row["acquisition_delta_s"] == 1)
    return records[-1]


def _replace(document, path, old, new):
    target = document
    for key in path[:-1]:
        target = target[key]
    field = path[-1]
    previous = target[field]
    if isinstance(old, type):
        assert type(previous) is old
    else:
        assert type(previous) is type(old) and previous == old
    if new is _REMOVE:
        del target[field]
    elif new == "reverse":
        target[field] = previous[::-1]
    else:
        target[field] = new


def _mutate(env, run_id, target, path, old, new):
    with env.store.transaction(write=True) as db:
        if target in _KIND:
            ident, row = _projection(db, run_id, target)
            _replace(row, path, old, new)
            _damage(
                db,
                "immutable_run_results_update",
                "UPDATE run_results SET payload=? WHERE run_id=? AND kind=? AND id=?",
                (canonical_bytes(row).decode(), run_id, _KIND[target], ident),
            )
            return
        view = parse_json(
            db.execute("SELECT view FROM processing_runs WHERE id=?", (run_id,)).fetchone()[0]
        )
        if target == "provenance":
            ref = run_id + ":method-provenance"
            row = parse_json(
                db.execute(
                    "SELECT content FROM run_artifacts WHERE run_id=? AND ref=?", (run_id, ref)
                ).fetchone()[0]
            )
            _replace(row, path, old, new)
            payload = canonical_bytes(row)
            _damage(
                db,
                "immutable_run_artifacts_update",
                "UPDATE run_artifacts SET content=? WHERE run_id=? AND ref=?",
                (payload, run_id, ref),
            )
            next(item for item in view["run"]["outputs"] if item["ref"] == ref)["sha256"] = sha256(
                payload
            ).hexdigest()
        else:
            _replace(view, path, old, new)
        _damage(
            db,
            "run_transition",
            "UPDATE processing_runs SET view=? WHERE id=?",
            (canonical_bytes(view).decode(), run_id),
        )


@pytest.mark.parametrize(
    ("name", "target", "field", "original", "replacement"),
    _MUTATIONS,
    ids=[case[0] for case in _MUTATIONS],
)
def test_type_mutations_fail_before_every_page(
    tmp_path, monkeypatch, name, target, field, original, replacement
):
    environment, receipt = _completed(
        tmp_path, monkeypatch, boolean_flag=name == "boolean-flag-to-number"
    )
    original_app = environment.application()
    continuations = _cursor_requests(original_app, receipt)
    assert all(item.status_code == 200 and item.json()["next_cursor"] for _, item in continuations)
    _mutate(environment, receipt["run_id"], target, field, original, replacement)
    restarted = SyntheticVerification(environment.store.filename)
    for app in (original_app, restarted.application()):
        _assert_closed(app, _path(receipt))
        for suffix, first in continuations:
            response = call(
                app,
                "GET",
                _path(receipt) + suffix,
                params={"limit": 1, "cursor": first.json()["next_cursor"]},
            )
            assert_problem(response, _ROUTES[suffix], "INTERNAL_ERROR")
    assert restarted.worker.admit(_DATASET, _config(), None, "int01-publication-types") == receipt
    stored = restarted.store.run(receipt["run_id"])["run"]
    assert stored["status"] == "COMPLETED"
    assert stored["execution_parameters"]["execution_origin_v1"] == "ALG01_COMPUTED"


def test_equivalent_numbers_object_order_and_whitespace_remain_readable(tmp_path, monkeypatch):
    env, receipt = _completed(tmp_path, monkeypatch)
    app = env.application()
    snapshots = {suffix: call(app, "GET", _path(receipt) + suffix).json() for suffix in _ROUTES}
    run_id = receipt["run_id"]
    view = env.store.run(run_id)
    view["summary"]["unmatched_observation_count"] = 1.0
    view["summary"]["unevaluated_observation_count"] = -0.0
    with env.store.transaction(write=True) as db:
        _damage(
            db,
            "run_transition",
            "UPDATE processing_runs SET view=? WHERE id=?",
            (json.dumps(view, indent=2), run_id),
        )
        ident, row = _projection(db, run_id, "association")
        row["acquisition_delta_s"] = 1.0
        _damage(
            db,
            "immutable_run_results_update",
            "UPDATE run_results SET payload=? WHERE run_id=? AND kind='listAssociations' AND id=?",
            (json.dumps(dict(reversed(list(row.items()))), indent=2), run_id, ident),
        )
    for suffix in _ROUTES:
        actual = call(app, "GET", _path(receipt) + suffix)
        assert actual.status_code == 200
        assert canonical_bytes(actual.json()) == canonical_bytes(snapshots[suffix])


def test_type_mutation_during_cursor_read_respects_sqlite_snapshot(tmp_path, monkeypatch):
    env, receipt = _completed(tmp_path, monkeypatch)
    with sqlite3.connect(env.store.filename) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
    app = env.application()
    path = _path(receipt) + "/evidence"
    response = call(app, "GET", path, params={"limit": 1})
    assert response.status_code == 200
    params = {"limit": 1, "cursor": response.json()["next_cursor"]}
    acquired, release = Event(), Event()
    store_type = type(env.store)
    verify = store_type._verify_completed_publication

    def pause(store, db, view):
        acquired.set()
        assert release.wait(20)
        return verify(store, db, view)

    with monkeypatch.context() as patches:
        patches.setattr(store_type, "_verify_completed_publication", pause)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(call, app, "GET", path, params=params)
            try:
                assert acquired.wait(20)
                _mutate(env, receipt["run_id"], "association", ("acquisition_delta_s",), 1, True)
            finally:
                release.set()
            assert pending.result(timeout=20).status_code == 200
    assert_problem(call(app, "GET", path, params=params), "listEvidence", "INTERNAL_ERROR")
