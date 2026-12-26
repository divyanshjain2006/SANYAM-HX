"""F2/F3 acceptance against the v1 application and temporary SQLite stores."""

import json
import os
import subprocess
import sys
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from threading import Event
from time import monotonic
from unittest.mock import patch
from urllib.parse import urlencode

import httpx
import pytest
from test_application_http import assert_problem
from test_application_wire_target import through_server_protocol
from test_int01_execution import _claim, _config, _qc_bundle

from backend.app.api.application import create_app
from backend.app.api.uvicorn_protocol import WireTargetHTTPProtocol
from backend.app.config import Settings
from backend.app.persistence.attempt_inputs import ALG01_METHOD
from backend.app.persistence.execution_origin import ORIGIN_FIELD
from backend.app.persistence.sqlite import _admission_rows, checksum
from backend.app.services.errors import ProblemError
from backend.app.services.int01 import SyntheticVerification
from backend.app.services.run_discovery import RunDiscovery
from backend.scientific_core import ScientificBundle, ScientificError, validate_configuration
from backend.scientific_core.fixtures import load_synthetic_bundle
from backend.scientific_core.identity import canonical_bytes, recipe_id
from backend.tests.scientific.alg01_fixtures import SyntheticPoint, synthetic_bundle

pytestmark = pytest.mark.integration
RUNS = "/api/v1/runs"
RESOLVE = "/api/v1/configurations/resolve"
CAPABILITIES = "/api/v1/capabilities"
DATASET = "dataset:a"
PRESET = {"dataset_id": DATASET, "preset": {"id": "alg01-research-baseline", "version": "1"}}
NOW = "2000-01-01T00:00:00Z"
CONTROL = "dataset:control"
KEY = {"Idempotency-Key": "api02-acceptance-test"}


class LoopbackProtocol(WireTargetHTTPProtocol):
    """Give the offline socketpair the IPv4 endpoint facts of the supported launcher."""

    def connection_made(self, transport):
        super().connection_made(transport)
        self.server = ("127.0.0.1", 8000)
        self.client = ("127.0.0.1", 60000)


def wire(app, target, *, method="GET", body=None, headers=None, trusted=True, timeout=5):
    if isinstance(body, dict):
        body = json.dumps(body).encode()
    fields = {"Host": "127.0.0.1", "Connection": "close"} | (headers or {})
    if body is not None:
        fields.setdefault("Content-Type", "application/json")
        fields["Content-Length"] = str(len(body))
    head = [f"{method} {target} HTTP/1.1", *(f"{k}: {v}" for k, v in fields.items()), "", ""]
    status, received, raw = through_server_protocol(
        app,
        "\r\n".join(head).encode("ascii") + (body or b""),
        protocol=LoopbackProtocol if trusted else WireTargetHTTPProtocol,
        timeout=timeout,
    )
    return httpx.Response(status, headers=dict(received.items()), content=raw)


def resolve(app, body=PRESET, **options):
    return wire(app, RESOLVE, method="POST", body=body, **options)


def application(env, *, bound=True, resolution=True, discovery=True):
    return create_app(
        store=env.store,
        repository=env.catalog,
        methods=(env.method,) if bound else (),
        settings=Settings(configuration_resolution=resolution, run_discovery=discovery),
    )


def register(env, dataset=DATASET, *, qualified=True, bundle=None):
    detail = deepcopy(env.catalog.dataset("dataset:synthetic-006").detail)
    detail["item"]["id"] = dataset
    if bundle is not None and "alg01-synthetic:manifest" in bundle.artifacts:
        graph = bundle.to_dict()
        detail["item"].update(
            manifest=graph["runs"][0]["manifest"],
            geometry_index_available=False,
        )
    if qualified:
        return env.register_fixture(detail, bundle or load_synthetic_bundle())
    return env.store.register(detail, bundle or load_synthetic_bundle())


def qualify(env, dataset=DATASET):
    evidence = env.store.dataset(dataset, "SYNTHETIC").detail["item"]["manifest"]
    env.store.qualify(dataset, ALG01_METHOD, evidence)


def run_id(number):
    return f"run:00000000-0000-4000-8000-{number:012x}"


def seed(env, groups, *, first=1):
    """Build bulk attempts from admissions using their complete durable records."""
    rows = []
    for group, (dataset, count, created_at) in enumerate(groups):
        if env.store.dataset(dataset, "SYNTHETIC") is None:
            register(env, dataset)
        key = f"api02-seed-{first}-{group}"
        with (
            patch("backend.app.services.execution.new_run_id", return_value=run_id(first)),
            patch.object(env.worker, "clock", return_value=created_at),
        ):
            receipt = env.worker.admit(dataset, _config(), None, key)
        original = env.store.run(receipt["run_id"])
        with env.store.transaction(write=True) as db:
            artifacts = db.execute(
                "SELECT ref, content FROM run_artifacts WHERE run_id = ?", (receipt["run_id"],)
            ).fetchall()
            digest = db.execute(
                "SELECT request_digest FROM idempotency_records WHERE run_id = ?",
                (receipt["run_id"],),
            ).fetchone()[0]
            for number in range(first, first + count):
                view = deepcopy(original)
                run = view["run"]
                identifier = run_id(number)
                if number != first:
                    run["run_id"] = identifier
                    run["recipe_id"] = recipe_id(run)
                    submitted = dict(receipt, run_id=identifier)
                    db.execute(
                        "INSERT INTO processing_runs VALUES (?, ?, 'PLANNED', ?, NULL)",
                        (identifier, dataset, canonical_bytes(view).decode()),
                    )
                    db.executemany(
                        "INSERT INTO run_artifacts VALUES (?, ?, ?)",
                        [(identifier, ref, content) for ref, content in artifacts],
                    )
                    db.execute(
                        "INSERT INTO run_events VALUES (?, 'PLANNED', ?)", (identifier, created_at)
                    )
                    db.execute(
                        "INSERT INTO idempotency_records VALUES ('local-synthetic','submitRun',?,?,?,?)",
                        (
                            checksum(identifier.encode()),
                            digest,
                            identifier,
                            canonical_bytes(submitted).decode(),
                        ),
                    )
                    env.store._insert_results(db, view, _admission_rows(run))
                rows.append(
                    {
                        "run_id": identifier,
                        "dataset_id": dataset,
                        "config_id": run["config_id"],
                        "algorithm": "HAVERSINE_BASELINE",
                        "algorithm_version": "alg-01-v1",
                        "data_origin": "SYNTHETIC",
                        "execution_origin": "ALG01_COMPUTED",
                        "status": "PLANNED",
                        "created_at": created_at,
                    }
                )
        first += count
    return rows


def read_page(app, target=RUNS):
    response = wire(app, target)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/json"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-sanyam-data-origin"] == "SYNTHETIC"
    return response.json()


def read_all(app, target, **query):
    page = read_page(app, target + "?" + urlencode(query))
    items = list(page["items"])
    while page["next_cursor"] is not None:
        page = read_page(app, target + "?" + urlencode(dict(query, cursor=page["next_cursor"])))
        items.extend(page["items"])
    return items


def discover(app, code, query=None):
    return assert_problem(
        wire(app, RUNS + ("?" + urlencode(query) if query else "")), "listRuns", code
    )


def counts(env):
    tables = (
        "processing_runs",
        "run_artifacts",
        "run_events",
        "run_results",
        "idempotency_records",
    )
    with env.store.transaction() as db:
        return tuple(db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in tables)


def test_resolution_snapshot_and_append_only_qualification(tmp_path, monkeypatch):
    env = SyntheticVerification(tmp_path / "resolve.db")
    a = register(env, qualified=False)
    b = register(env, "dataset:b")
    app = application(env)
    with sqlite3.connect(env.store.filename) as db:
        assert db.execute("PRAGMA journal_mode = WAL").fetchone()[0] == "wal"
    real_inputs = env.store._inputs
    entered = Event()
    release = Event()

    def pause_reader(db, dataset):
        graph = real_inputs(db, dataset)
        if dataset == DATASET and not entered.is_set():
            entered.set()
            assert release.wait(5)
        return graph

    monkeypatch.setattr(env.store, "_inputs", pause_reader)
    with ThreadPoolExecutor() as pool:
        pending = pool.submit(resolve, app)
        try:
            assert entered.wait(5)
            qualify(env)
        finally:
            release.set()
        before = pending.result().json()
    after = resolve(app).json()
    other = resolve(app, dict(PRESET, dataset_id="dataset:b")).json()
    assert before["review"]["verdict"] == "BLOCKED"
    assert before["review"]["issues"][0]["code"] == "UNVERIFIED_METHOD"
    assert after["review"]["verdict"] == other["review"]["verdict"] == "ADMISSIBLE"
    assert after["review"]["issues"] == []
    assert before["dataset_revision"] == after["dataset_revision"] == a["revision"]
    assert other["dataset_revision"] == b["revision"] != a["revision"]
    assert (
        before["review"]["configuration"]["config_id"]
        == other["review"]["configuration"]["config_id"]
    )
    assert counts(env) == (0, 0, 0, 0, 0)
    with env.store.transaction(write=True) as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE qualifications SET evidence_ref = evidence_ref")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM qualifications")
    with sqlite3.connect(env.store.filename) as db:
        assert db.execute("PRAGMA journal_mode = DELETE").fetchone()[0] == "delete"
    assert resolve(app).json() == after
    with env.store.transaction(write=True) as db:
        db.execute("DROP TRIGGER immutable_dataset_artifacts_delete")
        db.execute("DELETE FROM dataset_artifacts WHERE ref = ?", (a["revision"]["ref"],))
    assert_problem(resolve(app), "resolveConfiguration", "INTERNAL_ERROR")


def test_resolver_and_unchanged_admission_identity(tmp_path):
    bundle, qc = _qc_bundle()
    env = SyntheticVerification(tmp_path / "replay.db")
    registered = register(env, bundle=bundle)
    app = application(env)
    baseline = resolve(app)
    assert baseline.headers["cache-control"] == "no-store"
    assert baseline.headers["x-sanyam-data-origin"] == "SYNTHETIC"
    preview = baseline.json()
    reviewed = preview["review"]["configuration"]
    assert reviewed == _config()
    defaults = {"max_centroid_distance_m": 2000.0, "max_acquisition_delta_s": 1800.0}
    assert resolve(app, dict(PRESET, overrides=defaults)).json() == preview
    different = resolve(app, dict(PRESET, overrides={"max_centroid_distance_m": 0})).json()
    assert different["review"]["configuration"]["config_id"] != reviewed["config_id"]
    assert different["review"]["configuration"]["parameters"]["max_centroid_distance_m"] == 0
    stale = deepcopy(reviewed)
    stale["parameters"]["max_centroid_distance_m"] = 5
    assert_problem(
        wire(
            app,
            RUNS,
            method="POST",
            body={"dataset_id": DATASET, "configuration": stale},
            headers=KEY,
        ),
        "submitRun",
        "CONFIG_ID_MISMATCH",
    )
    request = {"dataset_id": DATASET, "configuration": reviewed}
    accepted = wire(app, RUNS, method="POST", body=request, headers=KEY)
    assert accepted.status_code == 202
    pin = env.store.attempt_inputs(accepted.json()["run_id"]).pin
    assert pin.revision == registered["revision"] and pin.qc_ids == ()
    assert pin.fingerprint[1]
    fixed = counts(env)
    assert wire(app, RUNS, method="POST", body=request, headers=KEY).json() == accepted.json()
    no_method = application(env, bound=False)
    blocked = resolve(no_method).json()["review"]
    assert (
        blocked["verdict"] == "BLOCKED" and blocked["issues"][0]["code"] == "CAPABILITY_UNAVAILABLE"
    )
    assert_problem(
        wire(no_method, RUNS, method="POST", body=request, headers=KEY),
        "submitRun",
        "IDEMPOTENCY_CONFLICT",
    )
    assert_problem(
        wire(
            no_method,
            RUNS,
            method="POST",
            body=request,
            headers={"Idempotency-Key": "api02-unused-key"},
        ),
        "submitRun",
        "CAPABILITY_UNAVAILABLE",
    )
    changed = SyntheticVerification(env.store.filename, qc_exclusion_ids=(qc["qc_id"],))
    assert_problem(
        wire(application(changed), RUNS, method="POST", body=request, headers=KEY),
        "submitRun",
        "IDEMPOTENCY_CONFLICT",
    )
    assert_problem(
        wire(
            app,
            RUNS,
            method="POST",
            body=dict(request, configuration=different["review"]["configuration"]),
            headers=KEY,
        ),
        "submitRun",
        "IDEMPOTENCY_CONFLICT",
    )
    assert counts(env) == fixed


def test_resolution_and_admission_agree_on_selected_qc(tmp_path):
    bundle, qc = _qc_bundle()
    selected = (qc["qc_id"],)
    env = SyntheticVerification(tmp_path / "selected-qc.db", qc_exclusion_ids=selected)
    rejected_revision = register(env)
    control_revision = register(env, CONTROL, bundle=bundle)
    app = application(env)
    rejected = resolve(app)
    accepted = resolve(app, dict(PRESET, dataset_id=CONTROL))
    assert rejected.status_code == accepted.status_code == 200
    blocked, control = rejected.json(), accepted.json()
    assert blocked["dataset_revision"] == rejected_revision["revision"]
    assert control["dataset_revision"] == control_revision["revision"]
    assert blocked["review"]["verdict"] == "BLOCKED"
    assert [row["code"] for row in blocked["review"]["issues"]] == ["CAPABILITY_UNAVAILABLE"]
    assert control["review"]["verdict"] == "ADMISSIBLE" and not control["review"]["issues"]
    config = blocked["review"]["configuration"]
    assert config == control["review"]["configuration"] == _config()
    empty = counts(env)
    assert empty == (0, 0, 0, 0, 0)
    assert_problem(
        wire(
            app,
            RUNS,
            method="POST",
            body={"dataset_id": DATASET, "configuration": config},
            headers=KEY,
        ),
        "submitRun",
        "INVALID_PARAMETER",
    )
    assert counts(env) == empty

    request = {"dataset_id": CONTROL, "configuration": config}
    changed = SyntheticVerification(env.store.filename, qc_exclusion_ids=selected * 2)
    assert_problem(
        wire(application(changed), RUNS, method="POST", body=request, headers=KEY),
        "submitRun",
        "INVALID_PARAMETER",
    )
    assert counts(env) == empty

    receipt = wire(app, RUNS, method="POST", body=request, headers=KEY)
    assert receipt.status_code == 202
    pin = env.store.attempt_inputs(receipt.json()["run_id"]).pin
    assert pin.revision == control_revision["revision"] and pin.qc_ids == selected


@pytest.mark.parametrize("trusted", (True, False))
def test_independent_opt_in_and_spoofing(tmp_path, trusted):
    env = SyntheticVerification(tmp_path / "gates.db")
    register(env, qualified=False)
    app = application(env, bound=False, discovery=False)
    headers = {
        "Forwarded": "for=127.0.0.1;host=localhost",
        "X-Forwarded-For": "127.0.0.1",
        "X-Sanyam-Visibility": "local-synthetic-v1",
        "Origin": "http://localhost:5173",
    }
    capabilities = wire(app, CAPABILITIES, trusted=trusted, headers=headers).json()["features"]
    states = {feature["key"]: feature["status"] for feature in capabilities}
    assert states["configuration-resolution"] == ("AVAILABLE" if trusted else "DISABLED")
    assert states["run-discovery"] == "DISABLED"
    assert states["run-submission"] == "DISABLED"
    response = resolve(app, trusted=trusted, headers=headers)
    if trusted:
        assert response.json()["review"]["issues"][0]["code"] == "UNVERIFIED_METHOD"
    else:
        assert_problem(response, "resolveConfiguration", "CAPABILITY_UNAVAILABLE")
    discover(app, "CAPABILITY_UNAVAILABLE")
    assert_problem(
        wire(application(env), RUNS, trusted=False, headers=headers),
        "listRuns",
        "CAPABILITY_UNAVAILABLE",
    )
    assert_problem(
        wire(application(env), RUNS + "?scope=local-synthetic", headers=headers),
        "listRuns",
        "INVALID_REQUEST",
    )


@pytest.mark.parametrize("bad", [None, True, "42", -1, {"unexpected": 0}])
def test_closed_numeric_overrides(tmp_path, bad):
    env = SyntheticVerification(tmp_path / "body.db")
    register(env)
    app = application(env)
    for key in ("max_centroid_distance_m", "max_acquisition_delta_s"):
        assert_problem(
            resolve(app, dict(PRESET, overrides={key: bad})),
            "resolveConfiguration",
            "INVALID_PARAMETER",
        )


def test_transport_schemas_hidden_datasets_and_empty(tmp_path):
    env = SyntheticVerification(tmp_path / "schema.db")
    register(env)
    app = application(env)
    with env.store.transaction(write=True) as db:
        db.execute("INSERT INTO datasets VALUES ('dataset:hidden-real', 'REAL', '{}', '{}')")
    for bad in (
        dict(PRESET, overrides={"earth_radius_m": 1}),
        dict(PRESET, preset={"id": PRESET["preset"]["id"]}),
        dict(PRESET, preset=dict(PRESET["preset"], unexpected=1)),
        dict(PRESET, other=2),
        dict(PRESET, dataset_id="dataset:line\n"),
    ):
        assert_problem(resolve(app, bad), "resolveConfiguration", "INVALID_PARAMETER")
    problems = [
        assert_problem(
            resolve(app, dict(PRESET, dataset_id=value)), "resolveConfiguration", "NOT_FOUND"
        )
        for value in ("dataset:missing", "dataset:hidden-real", "dataset:synthetic-006")
    ]
    assert len({problem["message"] for problem in problems}) == 1
    assert_problem(
        resolve(app, dict(PRESET, preset=dict(PRESET["preset"], version="2"))),
        "resolveConfiguration",
        "NOT_FOUND",
    )
    for bad in (
        b"{",
        b'{"overrides":{"max_centroid_distance_m":NaN}}',
        b'{"overrides":{"max_centroid_distance_m":1e600}}',
    ):
        assert_problem(resolve(app, bad), "resolveConfiguration", "INVALID_REQUEST")
    assert_problem(
        resolve(app, headers={"Content-Type": "text/plain"}),
        "resolveConfiguration",
        "UNSUPPORTED_MEDIA_TYPE",
    )
    for query in (
        "limit=0",
        "limit=201",
        "status=WAITING",
        "status=RUNNING&status=PLANNED",
        "dataset_id=dataset:a%0A",
        "unknown=1",
        "status=%GG",
    ):
        assert_problem(wire(app, RUNS + "?" + query), "listRuns", "INVALID_REQUEST")
    assert_problem(wire(app, RUNS, body=b"{}"), "listRuns", "INVALID_REQUEST")
    assert (
        read_page(app)
        == read_page(app, RUNS + "?dataset_id=dataset:missing")
        == {
            "items": [],
            "next_cursor": None,
        }
    )


def test_wrong_product_is_incompatible_without_binding(tmp_path):
    env = SyntheticVerification(tmp_path / "geometry.db")
    source = load_synthetic_bundle()
    graph = source.to_dict()
    with env.store.transaction() as db:
        assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
    # Retain a legal MODIS-only subset and its exact referenced evidence.
    descriptors = {p["descriptor_id"] for p in graph["products"] if p["instrument"] == "MODIS"}
    selected = {
        o["observation_id"] for o in graph["observations"] if o["descriptor_id"] in descriptors
    }
    for name in ("candidate_associations", "dispositions", "identity_assessments"):
        graph[name] = []
    graph["runs"] = [r for r in graph["runs"] if r["purpose"] != "ASSOCIATION"]
    graph["products"] = [p for p in graph["products"] if p["descriptor_id"] in descriptors]
    graph["observations"] = [o for o in graph["observations"] if o["observation_id"] in selected]
    graph["geometries"] = [g for g in graph["geometries"] if g["observation_id"] in selected]
    graph["qc_results"] = [q for q in graph["qc_results"] if q["observation_id"] in selected]
    detail = deepcopy(env.catalog.dataset("dataset:synthetic-006").detail)
    detail["item"].update(id=DATASET, product_descriptor_ids=sorted(descriptors))
    env.store.register(detail, ScientificBundle(graph, source.artifacts))
    verdict = resolve(application(env, bound=False)).json()["review"]
    assert verdict["verdict"] == "INCOMPATIBLE"
    assert verdict["issues"][0]["code"] == "INCOMPATIBLE_PRODUCT_PAIR"


@pytest.mark.parametrize("qualified", (True, False))
@pytest.mark.parametrize("bound", (True, False))
def test_missing_geometry_takes_precedence(tmp_path, qualified, bound):
    env = SyntheticVerification(tmp_path / "geometry.db")
    bundle = synthetic_bundle(
        [SyntheticPoint("MODIS", (0, 0), 0), SyntheticPoint("VIIRS", None, 0)]
    )
    register(env, bundle=bundle, qualified=qualified)
    review = resolve(application(env, bound=bound)).json()["review"]
    assert review["verdict"] == "INCOMPATIBLE"
    assert review["issues"][0]["code"] == "MISSING_REQUIRED_GEOMETRY"


def _without_tracer(request):
    """Run wall-clock acceptance with the production clock and no instrumentation."""
    if not request.config.getoption("--cov", default=[]):
        return False
    environment = {
        key: value for key, value in os.environ.items() if not key.startswith("COV_CORE_")
    }
    completed = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "pytest",
            "--require-offline-tests",
            "-q",
            "-s",
            f"{Path(__file__).resolve()}::{request.node.name}",
        ],
        env=environment,
        check=False,
        capture_output=True,
        text=True,
        timeout=90,
    )
    print(completed.stdout, end="")
    assert completed.returncode == 0, completed.stdout + completed.stderr
    return True


def test_canonical_byte_boundary_on_http(tmp_path, request):
    if _without_tracer(request):
        return

    for ambiguous_byte in (0, 1):
        env = SyntheticVerification(tmp_path / f"byte-{ambiguous_byte}.db")
        seed(env, [(CONTROL, 2, NOW)])
        app = application(env)
        control_scope = {"dataset_id": CONTROL, "limit": 1}
        control_target = RUNS + "?" + urlencode(control_scope)
        controls = [
            read_page(app, control_target)["next_cursor"] for _ in range(8 if ambiguous_byte else 1)
        ]
        expected = seed(
            env,
            [
                (DATASET, 1507, NOW),
                ("dataset:" + "b" * 128, 1, NOW),
                ("dataset:" + "c" * 128, 1, NOW),
                ("dataset:" + "d" * (64 + ambiguous_byte), 1, NOW),
            ],
            first=3,
        )
        # The control rows leave the target scope via the lifecycle filter.
        env.worker.abort(run_id(1))
        env.worker.abort(run_id(2))
        reference = json.dumps(
            expected, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
        assert reference == canonical_bytes(expected)
        actual_bytes = len(reference)
        assert actual_bytes == 524_288 + ambiguous_byte
        started = monotonic()
        if ambiguous_byte:
            problem = discover(app, "TEMPORARY_LIMITATION", {"status": "PLANNED", "limit": 200})
            assert {"items", "next_cursor"}.isdisjoint(problem)
        else:
            actual = read_all(app, RUNS, status="PLANNED", limit=200)
            assert actual == expected and canonical_bytes(actual) == reference
        print(f"HTTP {actual_bytes} canonical bytes in {monotonic() - started:.6f}s")
        for control in controls:
            assert (
                read_page(app, control_target + "&cursor=" + control)["items"][0]["status"]
                == "PLANNED"
            )


def test_private_row_counter(tmp_path):
    env = SyntheticVerification(tmp_path / "row.db")
    expected = seed(env, [(DATASET, 2000, NOW)])
    discovery = RunDiscovery(env.worker.repository, byte_limit=1024 * 1024, clock=lambda: 1.0)

    def scope():
        return "trusted"

    started = monotonic()
    initial = discovery.page(200, None, None, None, scope)
    assert initial["items"] == expected[:200]
    page = initial
    actual = page["items"].copy()
    while page["next_cursor"] is not None:
        page = discovery.page(200, page["next_cursor"], None, None, scope)
        actual.extend(page["items"])
    assert actual == expected
    snapshot = next(iter(discovery._snapshots.values()))
    encoded_size = len(canonical_bytes(expected))
    retained_size = (
        sys.getsizeof(snapshot)
        + sys.getsizeof(snapshot.rows)
        + sum(
            sys.getsizeof(entry)
            + sys.getsizeof(entry[0])
            + sum(sys.getsizeof(part) for part in entry[0])
            + sys.getsizeof(entry[1])
            for entry in snapshot.rows
        )
    )
    print(
        f"Private 2000-row build {monotonic() - started:.6f}s, "
        f"{encoded_size} canonical bytes, {retained_size} bytes retained Python rows/keys"
    )
    new = seed(env, [(DATASET, 1, NOW)], first=2001)
    assert len(canonical_bytes(expected + new)) < 1024 * 1024
    snapshot_ids = tuple(discovery._snapshots)
    with pytest.raises(ProblemError) as failure:
        discovery.page(200, None, None, None, scope)
    assert failure.value.code == "TEMPORARY_LIMITATION"
    assert tuple(discovery._snapshots) == snapshot_ids
    assert (
        discovery.page(200, initial["next_cursor"], None, None, scope)["items"] == expected[200:400]
    )


def test_production_row_overflow_page_limits_and_restart(tmp_path, request):
    if _without_tracer(request):
        return

    env = SyntheticVerification(tmp_path / "production-rows.db")
    seed(env, [(DATASET, 2001, NOW)])
    controls = seed(env, [(CONTROL, 202, NOW)], first=2002)
    app = application(env)
    scope = {"dataset_id": CONTROL, "limit": 1}
    cursor = read_page(app, RUNS + "?" + urlencode(scope))["next_cursor"]
    for parameter in ("byte_limit", "clock"):
        discover(app, "INVALID_REQUEST", {parameter: "1048576"})
    assert {"items", "next_cursor"}.isdisjoint(discover(app, "TEMPORARY_LIMITATION"))
    assert (
        read_page(app, RUNS + "?" + urlencode(dict(scope, cursor=cursor)))["items"] == controls[1:2]
    )
    for limit in (1, 200, None):
        query = {"dataset_id": CONTROL}
        if limit is not None:
            query["limit"] = limit
        assert len(read_page(app, RUNS + "?" + urlencode(query))["items"]) == (limit or 50)
    options = {"dataset_id": CONTROL, "limit": 1}
    cursor = read_page(app, RUNS + "?" + urlencode(options))["next_cursor"]
    restarted = application(SyntheticVerification(env.store.filename))
    discover(restarted, "INVALID_CURSOR", dict(options, cursor=cursor))
    assert read_page(restarted, RUNS + "?" + urlencode(options))["items"] == controls[:1]


def test_discovery_rejects_stale_config_identity_without_eviction(tmp_path):
    env = SyntheticVerification(tmp_path / "config-integrity.db")
    rows = seed(env, [(DATASET, 3, NOW), (CONTROL, 2, NOW)])
    app = application(env)
    scope = {"dataset_id": DATASET, "limit": 1}
    target = RUNS + "?" + urlencode(scope)
    first = read_page(app, target)
    assert first["items"] == rows[:1]
    controls = [first["next_cursor"]]
    controls.extend(read_page(app, target)["next_cursor"] for _ in range(7))
    assert len(set(controls)) == 8

    view = env.store.run(rows[2]["run_id"])
    config = view["configuration"]
    config["parameters"]["max_centroid_distance_m"] += 1
    with pytest.raises(ScientificError) as mismatch:
        validate_configuration(config)
    assert mismatch.value.diagnostic.code == "IDENTITY_MISMATCH"
    with env.store.transaction(write=True) as db:
        # Model persisted damage in this isolated fixture.
        db.execute("DROP TRIGGER run_transition")
        db.execute(
            "UPDATE processing_runs SET view = ? WHERE id = ?",
            (canonical_bytes(view).decode(), rows[2]["run_id"]),
        )

    problem = discover(app, "INTERNAL_ERROR", scope)
    assert {"items", "next_cursor"}.isdisjoint(problem)
    for cursor in controls:
        assert read_page(app, target + "&cursor=" + cursor)["items"] == rows[1:2]
    assert read_all(app, RUNS, dataset_id=CONTROL, limit=1) == rows[3:]


def test_utc_order_and_frozen_lifecycle(tmp_path):
    env = SyntheticVerification(tmp_path / "sort.db")
    expected = seed(
        env,
        [
            (DATASET, 1, NOW),
            (DATASET, 1, "2000-01-01T00:00:00.100000Z"),
            (DATASET, 1, "2000-01-01T00:00:00.100001Z"),
            (DATASET, 1, "2000-01-01T00:00:00.1Z"),
        ],
    )
    _claim(env, run_id(1))
    _claim(env, run_id(2))
    _claim(env, run_id(4))
    app = application(env)
    url = RUNS + "?status=RUNNING&limit=1"
    before = read_page(app, url)
    assert before["items"] == [dict(expected[1], status="RUNNING")]
    _claim(env, run_id(3))
    env.worker.abort(run_id(2))
    seed(env, [(DATASET, 1, "2001-01-01T00:00:00Z")], first=5)
    _claim(env, run_id(5))
    middle = read_page(app, url + "&cursor=" + before["next_cursor"])
    assert middle["items"] == [dict(expected[3], status="RUNNING")]
    last = read_page(app, url + "&cursor=" + middle["next_cursor"])
    assert last == {"items": [dict(expected[0], status="RUNNING")], "next_cursor": None}
    assert read_page(app, url + "&cursor=" + before["next_cursor"]) == middle
    fresh = read_all(app, RUNS, status="RUNNING", limit=1)
    assert [item["run_id"] for item in fresh] == [run_id(i) for i in (5, 3, 4, 1)]


def test_cache_ttl_eviction_and_cursor_bindings(tmp_path, monkeypatch):
    from backend.app.services import run_discovery

    env = SyntheticVerification(tmp_path / "cache.db")
    seed(env, [(DATASET, 4, NOW)])
    clock = [100.0]
    generation = ["generation-a"]
    service = RunDiscovery(env.worker.repository, clock=lambda: clock[0])

    def visibility():
        return generation[0]

    def page(cursor=None, *, limit=1, dataset=None, status=None):
        return service.page(limit, cursor, dataset, status, visibility)

    old = page()["next_cursor"]
    same = page(old)
    clock[0] = 999.99
    assert page(old) == same
    clock[0] = 1000
    with pytest.raises(ProblemError) as expired:
        page(old)
    assert expired.value.code == "CURSOR_EXPIRED"
    with pytest.raises(ProblemError) as wrong:
        page(old, limit=2)
    assert wrong.value.code == "INVALID_CURSOR"
    cursors = []
    for index in range(8):
        clock[0] = 1100 + index
        cursors.append(page()["next_cursor"])
    assert len(service._snapshots) == 8
    assert page(cursors[0]) == page(cursors[0])
    assert page(limit=200)["next_cursor"] is None
    snapshot_ids = tuple(service._snapshots)
    with pytest.raises(ProblemError):
        service.page(1, None, None, None, visibility, cancelled=lambda: True)
    assert tuple(service._snapshots) == snapshot_ids
    page()
    with pytest.raises(ProblemError) as evicted:
        page(cursors[0])
    assert evicted.value.code == "CURSOR_EXPIRED"
    current = cursors[1]
    for cursor, params in (
        (current + "=", {}),
        (("A" if current[0] != "A" else "B") + current[1:], {}),
        (current, {"limit": 2}),
        (current, {"dataset": DATASET}),
        (current, {"status": "PLANNED"}),
    ):
        with pytest.raises(ProblemError) as error:
            page(cursor, **params)
        assert error.value.code == "INVALID_CURSOR"
    with monkeypatch.context() as context:
        context.setattr(run_discovery, "_SORT", "next-sort-version")
        with pytest.raises(ProblemError) as error:
            page(current)
        assert error.value.code == "INVALID_CURSOR"
    generation[0] = "generation-b"
    with pytest.raises(ProblemError) as error:
        page(current)
    assert error.value.code == "INVALID_CURSOR"
    assert len(service._snapshots) == 8

    app = application(env)
    legacy = read_page(app, "/api/v1/observations?dataset_id=dataset:synthetic-006&limit=1")[
        "next_cursor"
    ]
    discover(app, "INVALID_CURSOR", {"limit": 1, "cursor": legacy})
    assert read_page(
        app, "/api/v1/observations?dataset_id=dataset:synthetic-006&limit=1&cursor=" + legacy
    )["items"]
    foreign = read_page(app, RUNS + "?limit=1")["next_cursor"]
    assert_problem(
        wire(
            app, "/api/v1/observations?dataset_id=dataset:synthetic-006&limit=1&cursor=" + foreign
        ),
        "listObservations",
        "INVALID_CURSOR",
    )
    discover(application(env), "INVALID_CURSOR", {"limit": 1, "cursor": foreign})


def test_builder_contention_and_writer_progress_in_rollback_mode(tmp_path, monkeypatch):
    from backend.app.services import run_discovery

    env = SyntheticVerification(tmp_path / "contention.db")
    seed(env, [(DATASET, 4, NOW)])
    original = run_discovery.read_projections
    entered, release, writer_entered = Event(), Event(), Event()

    def paused(*args, **kwargs):
        projections = original(*args, **kwargs)
        try:
            first = next(projections)
            entered.set()
            assert release.wait(5)
            yield first
            yield from projections
        finally:
            projections.close()

    def competing_write():
        started = monotonic()
        with env.store.transaction(write=True) as db:
            assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
            writer_entered.set()
            db.execute("CREATE TABLE writer_probe (value INTEGER)")
        return monotonic() - started

    app = application(env)
    with monkeypatch.context() as context:
        context.setattr(run_discovery, "read_projections", paused)
        with ThreadPoolExecutor() as pool:
            pending = pool.submit(read_page, app, RUNS + "?limit=1")
            try:
                assert entered.wait(5)
                writer = pool.submit(competing_write)
                assert writer_entered.wait(5)
                started = monotonic()
                discover(app, "TEMPORARY_LIMITATION", {"limit": 1})
                assert monotonic() - started < 1
                assert not writer.done()
            finally:
                release.set()
            assert pending.result()["next_cursor"]
            delay = writer.result()
            print(f"rollback-journal writer delay {delay:.6f}s")
            assert delay < 1
    assert len(read_page(app)["items"]) == 4


def test_transient_lock_and_readonly_missing_store(tmp_path):
    env = SyntheticVerification(tmp_path / "lock.db")
    seed(env, [(DATASET, 2, NOW)])
    app = application(env)
    connection = sqlite3.connect(env.store.filename, isolation_level=None)
    try:
        connection.execute("BEGIN EXCLUSIVE")
        started = monotonic()
        discover(app, "TEMPORARY_LIMITATION")
        assert monotonic() - started < 1
        assert_problem(resolve(app), "resolveConfiguration", "TEMPORARY_LIMITATION")
    finally:
        connection.close()
    assert read_page(app)["items"]
    env.store.filename.rename(tmp_path / "moved.db")
    discover(app, "TEMPORARY_LIMITATION")
    assert_problem(resolve(app), "resolveConfiguration", "TEMPORARY_LIMITATION")
    assert not env.store.filename.exists()


def test_raw_input_scan_vm_deadline_and_visibility_cleanup(tmp_path, monkeypatch):
    from backend.app.persistence import run_discovery as persistence
    from backend.app.services import run_discovery as service

    env = SyntheticVerification(tmp_path / "budgets.db")
    expected = seed(env, [(DATASET, 150, NOW)])
    app = application(env)
    cursor = read_page(app, RUNS + "?limit=1")["next_cursor"]
    for attribute, value in (
        ("_MAX_CANDIDATES", 128),
        ("_MAX_VIEW_BYTES", 1024),
        ("_MAX_INPUT_BYTES", 1024),
        ("_MAX_VM_STEPS", 200),
    ):
        with monkeypatch.context() as context:
            context.setattr(persistence, attribute, value)
            discover(app, "TEMPORARY_LIMITATION")
            if attribute == "_MAX_CANDIDATES":
                discover(app, "TEMPORARY_LIMITATION", {"dataset_id": "dataset:absent"})
        assert read_page(app, RUNS + "?limit=1&cursor=" + cursor)["items"] == expected[1:2]
        assert read_page(app, RUNS + "?limit=1")["next_cursor"]
    original = service.read_projections
    now = [1.0]
    generation = ["local"]

    def visibility():
        return generation[0]

    deterministic = RunDiscovery(env.worker.repository, clock=lambda: now[0])

    def deadline(*args, **kwargs):
        yield from original(*args, **kwargs)
        now[0] += 1

    def changed(*args, **kwargs):
        yield from original(*args, **kwargs)
        generation[0] = "revoked"

    for hook, reason in ((deadline, "TEMPORARY_LIMITATION"), (changed, "INVALID_CURSOR")):
        with monkeypatch.context() as context:
            context.setattr(service, "read_projections", hook)
            with pytest.raises(ProblemError) as failure:
                deterministic.page(1, None, None, None, visibility)
            assert failure.value.code == reason
            assert not deterministic._snapshots
    assert deterministic.page(1, None, None, None, visibility)["items"] == expected[:1]


def test_origin_visibility_and_verified_empty_results(tmp_path):
    env = SyntheticVerification(tmp_path / "visibility.db")
    bundle = synthetic_bundle(
        [SyntheticPoint("MODIS", (0, 0), 0), SyntheticPoint("VIIRS", (1, 0), 0)]
    )
    register(env, bundle=bundle)
    app = application(env)
    # A pair threshold of zero and zero elapsed time admits a verified empty result.
    preview = resolve(
        app,
        dict(
            PRESET,
            overrides={
                "max_centroid_distance_m": 0,
                "max_acquisition_delta_s": 0,
            },
        ),
    ).json()
    receipt = env.worker.admit(DATASET, preview["review"]["configuration"], None, "api02-verified")
    attempt = receipt["run_id"]
    _claim(env, attempt)
    assert read_page(app)["items"][0]["status"] == "RUNNING"
    assert_problem(
        wire(app, f"{RUNS}/{attempt}/associations"), "listAssociations", "RESULTS_NOT_READY"
    )
    # Persist a separate, genuinely executed completion via the existing worker.
    completed_id = env.worker.admit(
        DATASET, preview["review"]["configuration"], None, "api02-empty"
    )["run_id"]
    completed = env.worker.execute(completed_id)
    assert completed["summary"]["association_count"] == 0
    assert read_page(app, f"{RUNS}/{completed_id}/associations")["items"] == []
    legacy = deepcopy(env.store.run(attempt))
    legacy["run"]["run_id"] = run_id(6)
    legacy["run"]["status"] = "PLANNED"
    del legacy["run"]["execution_parameters"][ORIGIN_FIELD]
    legacy["run"]["recipe_id"] = recipe_id(legacy["run"])
    from test_application_http import BASELINE

    simulated = deepcopy(legacy)
    simulated["configuration"] = BASELINE
    simulated["run"].update(
        run_id=run_id(7),
        config_id=BASELINE["config_id"],
        algorithm_versions={BASELINE["algorithm"]: BASELINE["algorithm_version"]},
        execution_parameters={
            "publication_profile": "synthetic",
            ORIGIN_FIELD: "FIXTURE_SIMULATION",
        },
    )
    simulated["run"]["recipe_id"] = recipe_id(simulated["run"])
    with env.store.transaction(write=True) as db:
        db.execute("INSERT INTO datasets VALUES ('dataset:private', 'REAL', '{}', '{}')")
        db.execute("INSERT INTO datasets VALUES ('dataset:synthetic-006', 'SYNTHETIC', '{}', '{}')")
        for hidden in ("dataset:private", "dataset:synthetic-006"):
            db.execute(
                "INSERT INTO processing_runs VALUES (?, ?, 'PLANNED', '{bad', NULL)",
                (run_id(8 if hidden.endswith("private") else 9), hidden),
            )
        for view in (legacy, simulated):
            db.execute(
                "INSERT INTO processing_runs VALUES (?, ?, 'PLANNED', ?, NULL)",
                (view["run"]["run_id"], DATASET, canonical_bytes(view).decode()),
            )
        db.execute("DROP TRIGGER immutable_run_artifacts_update")
        db.execute(
            "UPDATE run_artifacts SET content = X'00' WHERE run_id = ? AND ref = ?",
            (completed_id, completed_id + ":scientific-result"),
        )
    assert read_page(app, RUNS + "?dataset_id=dataset:private")["items"] == []
    assert read_page(app, RUNS + "?dataset_id=dataset:synthetic-006")["items"] == []
    rows = {row["run_id"]: row for row in read_page(app)["items"]}
    assert set(rows) == {attempt, completed_id, run_id(6), run_id(7)}
    assert rows[run_id(6)]["execution_origin"] is None
    assert rows[run_id(7)]["execution_origin"] == "FIXTURE_SIMULATION"
    assert rows[completed_id]["execution_origin"] == "ALG01_COMPUTED"
    assert rows[completed_id]["status"] == "COMPLETED"
    assert_problem(
        wire(app, f"{RUNS}/{completed_id}/associations"), "listAssociations", "INTERNAL_ERROR"
    )
    with env.store.transaction(write=True) as db:
        db.execute("DROP TRIGGER run_transition")
        simulated["run"]["execution_parameters"][ORIGIN_FIELD] = "NOT_A_VALID_ORIGIN"
        db.execute(
            "UPDATE processing_runs SET view = ? WHERE id = ?",
            (canonical_bytes(simulated).decode(), run_id(7)),
        )
    discover(app, "INTERNAL_ERROR")


def test_production_scan_limit_and_sqlite_plan(tmp_path, request, monkeypatch):
    if _without_tracer(request):
        return
    from backend.app.persistence import run_discovery as persistence
    from backend.app.services import run_discovery as service

    env = SyntheticVerification(tmp_path / "scan.db")
    register(env)
    budget_log = []

    def tracked(*args, **kwargs):
        projections = persistence.read_projections(*args, **kwargs)
        started = monotonic()
        budget = args[4]
        try:
            yield from projections
        finally:
            budget_log.append(
                (budget.examined, budget.input_bytes, budget.vm_steps, monotonic() - started)
            )
            projections.close()

    monkeypatch.setattr(service, "read_projections", tracked)
    with env.store.transaction(write=True) as db:
        # Large catalog with intentionally non-association rows. The scan must
        # still count them and a broad query must never return them as attempts.
        ingestion = load_synthetic_bundle().to_dict()["runs"][0]
        records = (
            (
                identifier,
                DATASET,
                ingestion["status"],
                canonical_bytes(
                    {"run": dict(ingestion, run_id=identifier), "dataset_id": DATASET}
                ).decode(),
            )
            for identifier in map(run_id, range(1, 10_001))
        )
        db.executemany("INSERT INTO processing_runs VALUES (?, ?, ?, ?, NULL)", records)
        plans = [
            db.execute("EXPLAIN QUERY PLAN " + query, parameters).fetchall()
            for query, parameters in (
                (persistence._FIRST_BATCH, (128,)),
                (persistence._NEXT_BATCH, (128, 128)),
                ("SELECT rowid FROM datasets WHERE id = ?", (DATASET,)),
            )
        ]
        plan_text = " / ".join(str(item[3]) for plan in plans for item in plan).upper()
        print(plan_text)
        assert "INTEGER PRIMARY KEY (ROWID>?)" in plan_text and "TEMP B-TREE" not in plan_text
    app = application(env)
    assert read_page(app, RUNS + "?dataset_id=dataset:absent") == {"items": [], "next_cursor": None}
    assert budget_log[-1][0] == 10_000
    print(f"sparse 10000 rows {budget_log[-1]}")
    with env.store.transaction(write=True) as db:
        identifier = run_id(10_001)
        db.execute(
            "INSERT INTO processing_runs VALUES (?, ?, ?, ?, NULL)",
            (
                identifier,
                DATASET,
                ingestion["status"],
                canonical_bytes(
                    {"run": dict(ingestion, run_id=identifier), "dataset_id": DATASET}
                ).decode(),
            ),
        )
    for query in ({"dataset_id": "dataset:absent"}, {}):
        discover(app, "TEMPORARY_LIMITATION", query)
        candidates, raw_bytes, vm_steps, wall_seconds = budget_log[-1]
        print(f"overflow {'sparse' if query else 'broad'} {budget_log[-1]}")
        assert 0 < candidates <= 10_000
        assert raw_bytes <= 16 * 1024 * 1024 and vm_steps <= 2_000_000
        assert wall_seconds < 1.2
    assert budget_log[-2][0] == 10_000
