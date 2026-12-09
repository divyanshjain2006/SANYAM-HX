"""Exercise all FastAPI operations through the HTTPX ASGI transport."""

import asyncio
import json
from dataclasses import replace
from uuid import UUID

import httpx
import pytest

from backend.app.api.application import Operations, create_app
from backend.app.config import MAX_JSON_BYTES, MAX_TARGET_BYTES, WIRE_TARGET_LENGTH
from backend.app.repositories import fixtures
from backend.app.repositories.fixtures import API_FIXTURES, FixtureRepository
from backend.app.schemas.contract import get_contract
from backend.app.services.pagination import Pages
from backend.scientific_core import read_json
from backend.scientific_core.identity import config_id

pytestmark = pytest.mark.integration

BASE = "/api/v1"
DATASET = "dataset:synthetic-006"
OTHER_DATASET = "dataset:unknown"
OBS = f"{BASE}/observations"
VALIDATE = f"{BASE}/configurations/validate"
RUNS = f"{BASE}/runs"
RUN = f"{RUNS}/run:00000000-0000-4000-8000-000000000004"
CONTRACT = get_contract()
APPROVED = {case["name"]: case for case in read_json(API_FIXTURES)["cases"]}
PRESETS = APPROVED["synthetic_presets"]["response"]["body"]["items"]
BASELINE, FOOTPRINT = (preset["configuration"] for preset in PRESETS)
SUBMISSION_HEADERS = {"Idempotency-Key": "synthetic-attempt-key"}


@pytest.fixture(scope="module")
def app():
    return create_app()


def call(app, method, url, **kwargs):
    async def exchange():
        async def with_test_wire_length(scope, receive, send):
            scope.setdefault("extensions", {})[WIRE_TARGET_LENGTH] = {
                "bytes": len(request.url.raw_path)
            }
            await app(scope, receive, send)

        transport = httpx.ASGITransport(app=with_test_wire_length)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            request = client.build_request(method, url, **kwargs)
            return await client.send(request)

    return asyncio.run(exchange())


def observe(app, **query):
    return call(app, "GET", OBS, params={"dataset_id": DATASET, **query})


def assert_problem(response, operation, code):
    status = CONTRACT.error_status[code]
    assert response.status_code == status
    assert response.headers["content-type"] == "application/json"
    body = response.json()
    assert body["status"] == status and body["code"] == code
    assert CONTRACT.accepts(CONTRACT.response_schema(operation, status), body)
    assert body["request_id"]
    return body


def test_route_inventory(app):
    assert {(row.name, row.path, tuple(row.methods)) for row in app.routes} == {
        (name, path, (method,)) for name, (path, method, _) in CONTRACT.operations.items()
    }
    assert call(app, "GET", "/openapi.json").status_code == 404
    assert call(app, "GET", "/").status_code == 404
    assert call(app, "GET", f"{BASE}/datasets/").status_code == 404
    wrong = call(app, "PUT", f"{BASE}/datasets")
    assert wrong.status_code == 405 and wrong.headers["allow"] == "GET"


@pytest.mark.parametrize(
    "name",
    [
        "synthetic_process_liveness",
        "synthetic_product_discovery",
        "synthetic_dataset_discovery",
        "synthetic_dataset_detail",
        "synthetic_empty_filtered_page",
        "synthetic_presets",
        "synthetic_run_completed",
        "synthetic_many_to_many",
        "synthetic_dispositions",
        "synthetic_manifest_metadata",
        "synthetic_export_metadata",
    ],
)
def test_approved_read_only_exchanges(app, name):
    case = APPROVED[name]
    query = dict(case["request"].get("query", {}))
    if "bbox" in query:
        query["bbox"] = ",".join(map(str, query["bbox"]))
    response = call(app, "GET", case["request"]["path"], params=query)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert CONTRACT.accepts(CONTRACT.response_schema(case["operation_id"], 200), response.json())
    expected = case["response"]["body"]
    if case["operation_id"] == "listProducts":
        expected = dict(expected, items=sorted(expected["items"], key=lambda r: r["descriptor_id"]))
    if case["operation_id"] == "listAssociations":
        expected = dict(expected, items=sorted(expected["items"], key=lambda r: r["edge_id"]))
    if case["operation_id"] == "listDispositions":
        expected = dict(
            expected, items=sorted(expected["items"], key=lambda r: r["disposition_id"])
        )
    assert response.json() == expected
    if name != "synthetic_process_liveness":
        assert response.headers["x-sanyam-data-origin"] == "SYNTHETIC"


def test_capabilities_and_algorithms_disclose_lack_of_execution(app):
    response = call(app, "GET", f"{BASE}/capabilities")
    assert response.status_code == 200
    body = response.json()
    assert body["environment"] == "SYNTHETIC_MOCK"
    features = {row["key"]: row["status"] for row in body["features"]}
    assert features["synthetic-fixtures"] == "AVAILABLE"
    assert features["run-submission"] == "DISABLED"
    assert (
        features["association:haversine"] == features["association:footprint"] == "NOT_IMPLEMENTED"
    )
    response = call(app, "GET", f"{BASE}/algorithms")
    assert response.status_code == 200
    algorithms = response.json()["items"]
    assert [row["id"] for row in algorithms] == ["DETERMINISTIC_FOOTPRINT", "HAVERSINE_BASELINE"]
    assert all(row["availability"] == "NOT_IMPLEMENTED" for row in algorithms)
    assert algorithms[1]["scientific_maturity"] == "EXPERIMENTAL"


@pytest.mark.parametrize(
    ("query", "count"),
    [
        ({}, 6),
        ({"instrument": "MODIS", "platform": "TERRA", "product": "FIXTURE_MODIS"}, 3),
        ({"instrument": "MODIS", "product": "FIXTURE_VIIRS"}, 0),
        ({"processing_mode": "UNKNOWN"}, 6),
        ({"processing_mode": "NRT"}, 0),
        ({"collection": "6.1"}, 0),
        ({"geometry": "FOOTPRINT_AVAILABLE"}, 1),
        ({"geometry": "POINT_ONLY"}, 4),
        ({"geometry": "NONE"}, 1),
        ({"bbox": "0,0,1,1"}, 5),
        ({"bbox": "-1,-1,0,0"}, 5),
        ({"bbox": "179,-1,-179,1"}, 0),
        ({"bbox": "-180,-90,180,90"}, 5),
        (
            {"acquired_from": "2000-01-01T00:00:00.000000Z", "acquired_to": "2000-01-01T01:00:00Z"},
            5,
        ),
        (
            {
                "acquired_from": "2000-01-01T00:00:00.000001Z",
                "acquired_to": "2000-01-01T01:00:00.000001Z",
            },
            1,
        ),
        ({"acquired_from": "2000-01-01T00:00:00Z", "acquired_to": "2001-01-01T00:00:00Z"}, 6),
    ],
)
def test_observation_filters(app, query, count):
    response = observe(app, **query)
    assert response.status_code == 200
    rows = response.json()["items"]
    assert len(rows) == count
    assert len({row["observation_id"] for row in rows}) == count
    assert all(row["data_origin"] == "SYNTHETIC" for row in rows)


@pytest.mark.parametrize(
    "query",
    [
        "",
        f"dataset_id={DATASET}&dataset_id={DATASET}",
        f"dataset_id={DATASET}&l%69mit=1&limit=1",
        f"dataset_id={DATASET}&unexpected=secret",
        f"dataset_id={DATASET}&product=%zz",
        f"dataset_id={DATASET}&product=%ff",
        f"dataset_id={DATASET}%0a",
        f"dataset_id={DATASET}&limit=0",
        f"dataset_id={DATASET}&limit=201",
        f"dataset_id={DATASET}&limit=1.0",
        f"dataset_id={DATASET}&limit=",
        f"dataset_id={DATASET}&bbox=0,-1,0,1",
        f"dataset_id={DATASET}&bbox=0,1,1,-1",
        f"dataset_id={DATASET}&bbox=0,1,1,1",
        f"dataset_id={DATASET}&bbox=0,0,NaN,1",
        f"dataset_id={DATASET}&bbox=0,0,1e400,1",
        f"dataset_id={DATASET}&bbox=0,0,181,1",
        f"dataset_id={DATASET}&bbox=0,0,,1",
        f"dataset_id={DATASET}&acquired_from=2000-01-01T00:00:00Z",
        f"dataset_id={DATASET}&acquired_from=2000-02-30T00:00:00Z&acquired_to=2001-01-01T00:00:00Z",
        f"dataset_id={DATASET}&acquired_from=2000-01-01T00:00:00.0000001Z"
        "&acquired_to=2000-01-02T00:00:00Z",
        f"dataset_id={DATASET}&acquired_from=2000-01-01T00:00:00%2B00:00"
        "&acquired_to=2000-01-02T00:00:00Z",
        f"dataset_id={DATASET}&acquired_from=2000-01-02T00:00:00Z&acquired_to=2000-01-01T00:00:00Z",
    ],
)
def test_invalid_query(app, query):
    assert_problem(call(app, "GET", f"{OBS}?{query}"), "listObservations", "INVALID_REQUEST")


def test_filter_gates_and_scientific_precision(app):
    assert_problem(
        observe(app, acquired_from="2000-01-01T00:00:00Z", acquired_to="2001-01-02T00:00:00Z"),
        "listObservations",
        "INVALID_PARAMETER",
    )
    filter_query = APPROVED["synthetic_unsupported_native_confidence_filter"]["request"]["query"]
    native = json.dumps(filter_query["native_confidence"])
    assert_problem(
        observe(app, descriptor_id=filter_query["descriptor_id"], native_confidence=native),
        "listObservations",
        "UNSUPPORTED_FILTER",
    )
    assert_problem(observe(app, native_confidence=native), "listObservations", "UNSUPPORTED_FILTER")
    assert_problem(
        observe(app, native_confidence='{"scheme":"s","scheme":"s"}'),
        "listObservations",
        "INVALID_REQUEST",
    )


def test_observation_detail_preserves_source_and_selection(app):
    expected = APPROVED["synthetic_observation_detail"]["response"]["body"]
    observation_id = expected["observation"]["observation_id"]
    response = call(app, "GET", f"{OBS}/{observation_id}", params={"dataset_id": DATASET})
    assert response.status_code == 200
    body = response.json()
    for key in ("observation", "source_record", "geometry"):
        assert body[key] == expected[key]
    assert {warning["code"] for warning in body["warnings"]} == {
        "TIMESTAMP_PRECISION",
        "COVERAGE_UNKNOWN",
    }
    none = observe(app, geometry="NONE").json()["items"][0]
    response = call(app, "GET", f"{OBS}/{none['observation_id']}", params={"dataset_id": DATASET})
    assert response.status_code == 200 and response.json()["geometry"] is None
    assert response.json()["observation"] == none
    outside = call(app, "GET", f"{OBS}/{observation_id}", params={"dataset_id": OTHER_DATASET})
    missing = call(app, "GET", f"{OBS}/obs:{'0' * 64}", params={"dataset_id": DATASET})
    assert (
        assert_problem(outside, "getObservation", "NOT_FOUND")["message"]
        == assert_problem(missing, "getObservation", "NOT_FOUND")["message"]
    )


@pytest.mark.parametrize(
    ("operation", "path"),
    [
        ("getDataset", f"{BASE}/datasets/{OTHER_DATASET}"),
        ("getRun", f"{RUNS}/run:00000000-0000-4000-8000-000000000404"),
        (
            "listAssociations",
            f"{RUNS}/run:00000000-0000-4000-8000-000000000404/associations",
        ),
    ],
)
def test_unavailable_resources(app, operation, path):
    assert_problem(call(app, "GET", path), operation, "NOT_FOUND")


def test_cursor_paging_and_scope_mismatches(app):
    first = observe(app, limit=2).json()
    cursor = first["next_cursor"]
    assert cursor
    assert_problem(observe(app, limit=3, cursor=cursor), "listObservations", "INVALID_CURSOR")
    assert_problem(
        observe(app, limit=2, instrument="MODIS", cursor=cursor),
        "listObservations",
        "INVALID_CURSOR",
    )
    assert_problem(
        call(app, "GET", f"{BASE}/products", params={"limit": 2, "cursor": cursor}),
        "listProducts",
        "INVALID_CURSOR",
    )
    assert_problem(
        observe(app, limit=2, cursor=("A" if cursor[0] != "A" else "B") + cursor[1:]),
        "listObservations",
        "INVALID_CURSOR",
    )
    assert_problem(observe(app, limit=2, cursor="="), "listObservations", "INVALID_CURSOR")
    second = observe(app, limit=2, cursor=cursor).json()
    third = observe(app, limit=2, cursor=second["next_cursor"]).json()
    assert third["next_cursor"] is None
    assert first["items"] + second["items"] + third["items"] == observe(app).json()["items"]
    names = (
        "synthetic_observations_first_page",
        "synthetic_observations_continued",
        "synthetic_observations_last_page",
    )
    query = dict(APPROVED[names[0]]["request"]["query"])
    cursor = None
    for name in names:
        params = query if cursor is None else dict(query, cursor=cursor)
        response = call(app, "GET", OBS, params=params)
        assert response.status_code == 200
        page = response.json()
        assert page["items"] == APPROVED[name]["response"]["body"]["items"]
        cursor = page["next_cursor"]
    assert cursor is None


def test_cursor_expiry_retains_original_deadline():
    now = 1000
    app = create_app(pages=Pages(10, clock=lambda: now))
    cursor = observe(app, limit=1).json()["next_cursor"]
    now += 9
    continued = observe(app, limit=1, cursor=cursor).json()["next_cursor"]
    now += 1
    assert_problem(observe(app, limit=1, cursor=continued), "listObservations", "CURSOR_EXPIRED")


def test_result_paging_by_id(app):
    path = f"{RUN}/associations"
    page = call(app, "GET", path, params={"limit": 4}).json()
    assert len(page["items"]) == 4
    last = call(app, "GET", path, params={"limit": 4, "cursor": page["next_cursor"]}).json()
    assert len(last["items"]) == 2 and last["next_cursor"] is None
    ids = [edge["edge_id"] for edge in page["items"] + last["items"]]
    assert ids == sorted(set(ids))
    assert all(edge["association_probability"] is None for edge in page["items"] + last["items"])


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"{",
        b'{"selection":{"configuration":{},"configuration":{}}}',
        b'{"x":NaN}',
        b'{"x":Infinity}',
        b'{"x":-Infinity}',
        b'{"x":1e400}',
        b'{"x":9007199254740992}',
        b'{"x":"\xff"}',
        rb'{"x":"\ud800"}',
        b"[" * 1100 + b"0" + b"]" * 1100,
    ],
)
def test_strict_json(app, content):
    response = call(
        app, "POST", VALIDATE, content=content, headers={"Content-Type": "application/json"}
    )
    assert_problem(response, "validateConfiguration", "INVALID_REQUEST")


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {},
        {"dataset_id": DATASET, "selection": None},
        {"dataset_id": DATASET, "selection": {"configuration": None}},
        {"dataset_id": DATASET, "selection": {"preset_id": "x", "overrides": {"/unknown": 1}}},
    ],
)
def test_json_transport_schema(app, body):
    response = call(
        app,
        "POST",
        VALIDATE,
        content=json.dumps(body),
        headers={"Content-Type": "application/json"},
    )
    assert_problem(response, "validateConfiguration", "INVALID_PARAMETER")


def test_transport_size_and_media_type(app):
    assert_problem(
        call(app, "POST", VALIDATE, content="{}", headers={"Content-Type": "text/plain"}),
        "validateConfiguration",
        "UNSUPPORTED_MEDIA_TYPE",
    )
    body = {"dataset_id": DATASET, "selection": {"configuration": BASELINE}}
    raw = json.dumps(body).encode().ljust(MAX_JSON_BYTES)
    header = {"Content-Type": "application/json"}
    assert call(app, "POST", VALIDATE, content=raw, headers=header).status_code == 200
    assert_problem(
        call(app, "POST", VALIDATE, content=raw + b" ", headers=header),
        "validateConfiguration",
        "REQUEST_TOO_LARGE",
    )

    async def chunks():
        yield raw[:45000]
        yield raw[45000:] + b" "

    assert_problem(
        call(app, "POST", VALIDATE, content=chunks(), headers=header),
        "validateConfiguration",
        "REQUEST_TOO_LARGE",
    )
    prefix = f"{OBS}?dataset_id={DATASET}&product="
    target = prefix.ljust(MAX_TARGET_BYTES, "a")
    assert call(app, "GET", target).status_code == 200
    assert_problem(call(app, "GET", target + "a"), "listObservations", "REQUEST_TOO_LARGE")


def test_review_resolves_identity_and_preserves_missing_distinctions(app):
    def review(selection):
        response = call(app, "POST", VALIDATE, json={"dataset_id": DATASET, "selection": selection})
        assert response.status_code == 200
        assert CONTRACT.accepts(
            CONTRACT.response_schema("validateConfiguration", 200), response.json()
        )
        return response.json()

    preset = {"preset_id": "baseline-experimental-1"}
    original = review(dict(preset, overrides={}))
    assert original["configuration"] == BASELINE and original["verdict"] == "BLOCKED"
    assert original["issues"][0]["code"] == "CAPABILITY_UNAVAILABLE"
    changed = review(dict(preset, overrides={"/max_acquisition_delta_s": 1500}))
    assert changed["configuration"]["max_acquisition_delta_s"] == 1500
    assert changed["configuration"]["config_id"] != BASELINE["config_id"]
    assert changed["configuration"]["config_id"] == config_id(changed["configuration"])
    for value in (None, {"max_centroid_distance_m": 2000}):
        invalid = review(dict(preset, overrides={"/parameters": value}))
        assert invalid["configuration"] is None and invalid["verdict"] == "INCOMPATIBLE"
    mismatched = review({"configuration": dict(BASELINE, max_acquisition_delta_s=1500)})
    assert mismatched["configuration"] is None
    assert mismatched["issues"][0]["code"] == "CONFIG_ID_MISMATCH"
    footprint = review({"configuration": FOOTPRINT})
    assert footprint["configuration"] == FOOTPRINT
    assert footprint["issues"][0]["code"] == "MISSING_REQUIRED_GEOMETRY"
    unknown_method = dict(BASELINE, algorithm_version="unknown")
    unknown_method["config_id"] = config_id(unknown_method)
    assert review({"configuration": unknown_method})["issues"][0]["code"] == "UNSUPPORTED_ALGORITHM"
    assert_problem(
        call(
            app,
            "POST",
            VALIDATE,
            json={"dataset_id": DATASET, "selection": {"preset_id": "unknown", "overrides": {}}},
        ),
        "validateConfiguration",
        "NOT_FOUND",
    )


def test_review_enforces_both_product_scopes(app):
    descriptor = observe(app, instrument="MODIS").json()["items"][0]["descriptor_id"]
    for descriptor_id, code in (
        (descriptor, "INCOMPATIBLE_PRODUCT_PAIR"),
        ("descriptor:" + "0" * 64, "UNSUPPORTED_PRODUCT"),
    ):
        response = call(
            app,
            "POST",
            VALIDATE,
            json={
                "dataset_id": DATASET,
                "selection": {
                    "preset_id": "baseline-experimental-1",
                    "overrides": {"/product_descriptor_ids": [descriptor_id]},
                },
            },
        )
        assert response.status_code == 200
        assert response.json()["issues"][0]["code"] == code


def test_submit_only_rejects_and_applies_review_again(app):
    body = {"dataset_id": DATASET, "configuration": BASELINE}
    for headers in (
        None,
        {"Idempotency-Key": "short"},
        [("Idempotency-Key", "synthetic-attempt-key"), ("Idempotency-Key", "another-attempt-key")],
    ):
        assert_problem(
            call(app, "POST", RUNS, json=body, headers=headers), "submitRun", "INVALID_REQUEST"
        )
    for _ in range(2):
        response = call(app, "POST", RUNS, json=body, headers=SUBMISSION_HEADERS)
        assert_problem(response, "submitRun", "CAPABILITY_UNAVAILABLE")
        assert "location" not in response.headers
    changed = dict(body, configuration=dict(BASELINE, max_acquisition_delta_s=1500))
    assert_problem(
        call(app, "POST", RUNS, json=changed, headers=SUBMISSION_HEADERS),
        "submitRun",
        "CONFIG_ID_MISMATCH",
    )
    assert_problem(
        call(
            app, "POST", RUNS, json=dict(body, dataset_id=OTHER_DATASET), headers=SUBMISSION_HEADERS
        ),
        "submitRun",
        "NOT_FOUND",
    )
    assert call(app, "GET", RUN).json()["run"]["status"] == "COMPLETED"


def test_cors_host_and_sanitized_failure(app, caplog):
    origin = "http://127.0.0.1:5173"
    headers = {
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type,idempotency-key",
    }
    preflight = call(app, "OPTIONS", RUNS, headers=headers)
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == origin
    assert set(preflight.headers["access-control-allow-methods"].split(", ")) == {"GET", "POST"}
    for override in (
        {"Origin": "https://other.invalid"},
        {"Access-Control-Request-Method": "PUT"},
        {"Access-Control-Request-Headers": "authorization"},
    ):
        assert call(app, "OPTIONS", RUNS, headers=headers | override).status_code == 400
    response = call(app, "GET", f"{BASE}/datasets", headers={"Origin": origin})
    assert response.headers["access-control-allow-origin"] == origin
    assert "access-control-allow-credentials" not in response.headers
    assert set(response.headers["access-control-expose-headers"].split(", ")) == {
        "Location",
        "Retry-After",
    }
    assert call(app, "GET", "/health", headers={"Host": "foreign.invalid"}).status_code == 400

    class BrokenRepository(FixtureRepository):
        def dataset(self, dataset_id):
            raise RuntimeError("/private/mock/credentials.conf private AOI token ABC")

    broken = create_app(repository=BrokenRepository())
    response = call(broken, "GET", f"{BASE}/datasets/{DATASET}", headers={"Origin": origin})
    problem = assert_problem(response, "getDataset", "INTERNAL_ERROR")
    assert response.headers["access-control-allow-origin"] == origin
    assert problem["request_id"] in caplog.text
    assert not any(
        token in response.text + caplog.text for token in ("credentials.conf", "ABC", "private AOI")
    )


def test_repository_capability_and_timestamp_sorting():
    class LimitedGeometry(FixtureRepository):
        def dataset(self, dataset_id):
            snapshot = super().dataset(dataset_id)
            snapshot.detail["item"]["geometry_index_available"] = False
            rows = list(snapshot.observations)
            # Deliberate in-memory test doubles for cases absent from the published fixture.
            rows[0]["acquisition"]["utc"] = None
            rows[0]["missing_reasons"]["/acquisition/utc"] = "UNKNOWN"
            return replace(snapshot, observations=tuple(rows))

    app = create_app(repository=LimitedGeometry())
    assert_problem(observe(app, geometry="POINT_ONLY"), "listObservations", "UNSUPPORTED_FILTER")
    assert observe(app).json()["items"][-1]["acquisition"]["utc"] is None
    timed = observe(app, acquired_from="2000-01-01T00:00:00Z", acquired_to="2000-01-02T00:00:00Z")
    assert len(timed.json()["items"]) == 5


def test_liveness_transport_responses(app):
    """The shared intake rejects malformed health requests before operation dispatch."""
    for path, code in (
        ("/health?unknown=value", "INVALID_REQUEST"),
        ("/health?unknown=" + "x" * MAX_TARGET_BYTES, "REQUEST_TOO_LARGE"),
    ):
        assert_problem(call(app, "GET", path), "getHealth", code)


@pytest.mark.parametrize(
    ("target", "body", "code"),
    [
        ("/health?utm_source=chatgpt.com", b"", "INVALID_REQUEST"),
        ("/health?probe=1&probe=2", b"", "INVALID_REQUEST"),
        ("/health?probe=%Q1", b"", "INVALID_REQUEST"),
        ("/health?probe=%ff", b"", "INVALID_REQUEST"),
        ("/health", b"x", "INVALID_REQUEST"),
        ("/health", b"x" * MAX_JSON_BYTES, "INVALID_REQUEST"),
        ("/health", b"x" * (MAX_JSON_BYTES + 1), "REQUEST_TOO_LARGE"),
        ("/health?q=".ljust(MAX_TARGET_BYTES, "x"), b"", "INVALID_REQUEST"),
        ("/health?q=".ljust(MAX_TARGET_BYTES + 1, "x"), b"", "REQUEST_TOO_LARGE"),
    ],
)
def test_health_boundary_problems(app, monkeypatch, target, body, code):
    def unexpected_dispatch(*_args):
        pytest.fail("Invalid health request reached operation dispatch.")

    monkeypatch.setattr(Operations, "dispatch", unexpected_dispatch)
    response = call(app, "GET", target, content=body, headers={"X-Request-ID": "caller-id"})
    problem = assert_problem(response, "getHealth", code)
    assert UUID(problem["request_id"]).version == 4
    assert "caller-id" not in response.text


@pytest.mark.parametrize(
    ("method", "prefix", "boundary_status"),
    [
        ("GET", f"{OBS}?dataset_id={DATASET}&product=", 200),
        ("GET", "/not-an-operation/", 404),
        ("OPTIONS", f"{RUNS}?probe=", 200),
    ],
)
def test_target_ceiling_applies_before_cors_and_routing(app, method, prefix, boundary_status):
    origin = "http://127.0.0.1:5173"
    headers = {"Origin": origin, "Access-Control-Request-Method": "POST"}
    target = prefix.ljust(MAX_TARGET_BYTES, "x")
    permitted = call(app, method, target, headers=headers)
    assert permitted.status_code == boundary_status
    assert permitted.headers["access-control-allow-origin"] == origin

    response = call(app, method, target + "x", headers=headers)
    problem = assert_problem(response, "listObservations", "REQUEST_TOO_LARGE")
    assert UUID(problem["request_id"]).version == 4
    assert "access-control-allow-origin" not in response.headers
    assert "x" * 40 not in response.text


@pytest.mark.parametrize("method", ["GET", "OPTIONS"])
def test_unapproved_host_is_rejected_before_target_and_cors(app, method):
    headers = {"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "GET"}
    allowed = call(app, method, "/health", headers=headers | {"Host": "LOCALHOST:8000"})
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == headers["Origin"]
    for target in ("/health", "/health?q=".ljust(MAX_TARGET_BYTES + 1, "x")):
        denied = call(app, method, target, headers=headers | {"Host": "foreign.invalid"})
        problem = assert_problem(denied, "getHealth", "INVALID_REQUEST")
        assert problem["message"] == "Invalid Host header."
        assert "foreign.invalid" not in denied.text
        assert "access-control-allow-origin" not in denied.headers


@pytest.mark.parametrize(
    ("path", "operation"), [(VALIDATE, "validateConfiguration"), (RUNS, "submitRun")]
)
@pytest.mark.parametrize("field", ["dataset_id", "config_id", "product_descriptor_ids"])
@pytest.mark.parametrize(
    "malformation",
    [
        lambda value: value + "\n",
        lambda value: value + "\r",
        lambda value: value + "\r\n",
        lambda value: value + "\u2028",
        lambda value: value + "\u2029",
        lambda value: value[:8] + "\n" + value[8:],
        lambda value: "bad-" + value,
        lambda value: value + "!",
    ],
    ids=[
        "lf",
        "cr",
        "crlf",
        "line-separator",
        "paragraph-separator",
        "embedded-lf",
        "prefix",
        "suffix",
    ],
)
def test_body_identifier_patterns_reject_before_dispatch(
    app, monkeypatch, path, operation, field, malformation
):
    def unexpected_dispatch(*_args):
        pytest.fail("A body with a malformed identifier reached operation dispatch.")

    monkeypatch.setattr(Operations, "dispatch", unexpected_dispatch)
    config = dict(BASELINE)
    dataset_id = DATASET
    if field == "dataset_id":
        dataset_id = malformation(dataset_id)
    elif field == "config_id":
        config[field] = malformation(config[field])
    else:
        descriptor = APPROVED["synthetic_dataset_detail"]["response"]["body"]["item"][
            "product_descriptor_ids"
        ][0]
        config[field] = [malformation(descriptor)]
    payload = {"configuration": config}
    if operation == "validateConfiguration":
        payload = {"selection": payload}
    response = call(
        app, "POST", path, headers=SUBMISSION_HEADERS, json=dict(payload, dataset_id=dataset_id)
    )
    assert_problem(response, operation, "INVALID_PARAMETER")


@pytest.mark.parametrize(
    ("path", "operation"), [(VALIDATE, "validateConfiguration"), (RUNS, "submitRun")]
)
def test_valid_body_identifiers_reach_scoped_lookup(app, path, operation):
    payload = {"configuration": BASELINE}
    if operation == "validateConfiguration":
        payload = {"selection": payload}
    response = call(
        app, "POST", path, headers=SUBMISSION_HEADERS, json=dict(payload, dataset_id=DATASET)
    )
    if operation == "submitRun":
        assert_problem(response, operation, "CAPABILITY_UNAVAILABLE")
    else:
        assert response.status_code == 200 and response.json()["verdict"] == "BLOCKED"
    response = call(
        app, "POST", path, headers=SUBMISSION_HEADERS, json=dict(payload, dataset_id=OTHER_DATASET)
    )
    assert_problem(response, operation, "NOT_FOUND")


@pytest.mark.parametrize(
    "field",
    [
        "association_count",
        "eligible_association_count",
        "disposition_count",
        "unmatched_observation_count",
        "unevaluated_observation_count",
    ],
)
def test_startup_rejects_each_inconsistent_fixture_count(tmp_path, monkeypatch, field):
    document = read_json(API_FIXTURES)
    completed = next(
        case for case in document["cases"] if case["name"] == "synthetic_run_completed"
    )
    completed["response"]["body"]["summary"][field] += 1
    api_copy = tmp_path / API_FIXTURES.name
    api_copy.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setattr(fixtures, "API_FIXTURES", api_copy)
    with pytest.raises(ValueError, match="summary disagrees"):
        create_app()


@pytest.mark.parametrize("case_name", ["synthetic_many_to_many", "synthetic_dispositions"])
def test_startup_rejects_api_fixture_membership_drift(tmp_path, monkeypatch, case_name):
    document = read_json(API_FIXTURES)
    results = next(case for case in document["cases"] if case["name"] == case_name)
    results["response"]["body"]["items"].pop()
    api_copy = tmp_path / API_FIXTURES.name
    api_copy.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setattr(fixtures, "API_FIXTURES", api_copy)
    with pytest.raises(ValueError, match="result membership disagrees"):
        create_app()


def test_startup_requires_a_disposition_for_each_dataset_member(tmp_path, monkeypatch):
    bundle_copy = tmp_path / fixtures.DEFAULT_BUNDLE.name
    document = read_json(fixtures.DEFAULT_BUNDLE)
    document["dispositions"].pop()
    bundle_copy.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setattr(fixtures, "DEFAULT_BUNDLE", bundle_copy)
    with pytest.raises(ValueError, match="one disposition per dataset observation"):
        create_app()


def test_approved_fixture_summary_and_membership_agree_over_http(app):
    body = call(app, "GET", RUN).json()
    edges = call(app, "GET", f"{RUN}/associations").json()["items"]
    dispositions = call(app, "GET", f"{RUN}/dispositions").json()["items"]
    observations = observe(app).json()["items"]
    assert len(observations) == len(edges) == len(dispositions) == 6
    assert {row["observation_id"] for row in observations} == {
        row["observation_id"] for row in dispositions
    }
    assert body["summary"] == {
        "association_count": 6,
        "eligible_association_count": 4,
        "disposition_count": 6,
        "unmatched_observation_count": 1,
        "unevaluated_observation_count": 1,
    }
    for row in observations:
        detail = call(app, "GET", f"{OBS}/{row['observation_id']}", params={"dataset_id": DATASET})
        assert detail.status_code == 200
        assert detail.json()["observation"] == row
        assert detail.json()["source_record"]["record_id"] == row["source_record_id"]
