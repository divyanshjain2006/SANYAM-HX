"""Synthetic integration evidence for the owner-reviewed FIRMS pilot."""

import csv
import hashlib
import json
import os
import socket
import ssl
from dataclasses import dataclass, fields, replace
from datetime import date
from io import BytesIO
from pathlib import Path

import pytest

from scientific_core.acquisition import __main__ as cli
from scientific_core.acquisition import transport
from scientific_core.acquisition.csv_profiles import AREA_HEADER, AVAILABILITY_HEADER
from scientific_core.acquisition.manifest import CoverageNotice
from scientific_core.acquisition.runner import run_pilot
from scientific_core.acquisition.scope import PILOT, REQUESTS, Execution
from scientific_core.acquisition.storage import StorageFailure, SyntheticAssetStore
from scientific_core.acquisition.transport import (
    AdmittedBody,
    IncompleteBody,
    Response,
    ResponseFailure,
    ResponseMetadata,
    SyntheticCredential,
    SyntheticTransport,
    receive,
)
from scientific_core.identity import asset_id

ARTIFICIAL = b"SYNTHETIC_INTEGRATION_FIXTURE"
REVISION = "9ea314d1a1e0b2a39ae9d6fb72a45f96a261da20"
DATE = date(2024, 1, 1)
COMPLETE = ("COMPLETE_REQUEST_EXECUTION", "COMPLETE_RESPONSE_SET")
PARTIAL = ("INCOMPLETE_REQUEST_EXECUTION", "PARTIAL_ACQUISITION")
FAILED = ("FAILED_REQUEST_EXECUTION", "FAILED_ACQUISITION")
COMPLETE_PARTIAL = ("COMPLETE_REQUEST_EXECUTION", "PARTIAL_ACQUISITION")


def synthetic_csv(header, rows=(), newline="\n"):
    return (newline.join([",".join(header), *rows]) + newline).encode()


def bounds(overrides=None):
    observations = {
        request.source: f"{request.source},2024-01-01,2024-01-05" for request in REQUESTS[1:]
    }
    observations.update(overrides or {})
    return synthetic_csv(AVAILABILITY_HEADER, (row for row in observations.values() if row))


def area(*platform_tokens, newline="\n"):
    return synthetic_csv(
        AREA_HEADER,
        (
            f"28,75,2024-01-01,{token},{'6.1' if token in {'T', 'A'} else '2.0'}"
            for token in platform_tokens
        ),
        newline,
    )


def response(data=b"", *, status=200, headers=()):
    reader = BytesIO(data)
    return Response(status, headers, lambda size, _: reader.read(size))


def fail(error):
    def raise_failure(*_):
        raise error

    return raise_failure


@pytest.fixture
def root(tmp_path):
    folder = tmp_path.resolve() / "private-assets"
    folder.mkdir(mode=0o700)
    return folder


def run(root, overrides=None, *, notices=(), clock=None):
    script = {1: bounds(), 2: area("T", "A"), 3: area("N"), 4: area("N20"), 5: area("N21")}
    script.update(overrides or {})
    attempts = []

    def exchange(request, credential, deadline):
        assert request is REQUESTS[request.number - 1]
        assert credential.value == ARTIFICIAL
        assert deadline > 0
        attempts.append(request.number)
        item = script[request.number]
        if isinstance(item, bytes):
            return response(item)
        return item if isinstance(item, Response) else item()

    result = run_pilot(
        SyntheticTransport(exchange),
        lambda: SyntheticCredential(ARTIFICIAL),
        SyntheticAssetStore(root),
        execution=Execution.SYNTHETIC,
        notices=notices,
        source_revision=REVISION,
        **({"clock": clock} if clock is not None else {}),
    )
    assert ARTIFICIAL.decode() not in json.dumps(result)
    assert result["data_origin"] == "SYNTHETIC"
    assert result["observation_opportunity"] == result["scientific_coverage"] == "UNVERIFIED"
    assert result["scientific_sample_qualification"] == "PENDING_TASK_011B2"
    assert len(result["receipts"]) == len(result["platforms"]) == 5
    assert all(len(platform["dates"]) == 5 for platform in result["platforms"])
    assert result["request_counts"]["attempted"] == len(attempts)
    assert result["request_counts"]["succeeded"] + result["request_counts"]["failed"] == len(
        attempts
    )
    assert result["request_counts"]["unattempted"] + len(attempts) == 5
    assert result["bytes"]["received"] == result["bytes"]["admitted"] + result["bytes"]["rejected"]
    return result, attempts


def receipt(manifest, number):
    return manifest["receipts"][number - 1]


def platform(manifest, name):
    return next(item for item in manifest["platforms"] if item["platform"] == name)


def outcome(manifest):
    return manifest["request_execution"], manifest["acquisition_scope"]


def test_fixed_scope_and_order(root):
    manifest, attempts = run(root)
    prefix = "/api/area/csv/{MAP_KEY}/"
    suffix = "/73,26,78,30/5/2024-01-01"
    assert [request.route_template for request in PILOT.requests] == [
        "/api/data_availability/csv/{MAP_KEY}/ALL",
        prefix + "MODIS_SP" + suffix,
        prefix + "VIIRS_SNPP_SP" + suffix,
        prefix + "VIIRS_NOAA20_SP" + suffix,
        prefix + "VIIRS_NOAA21_SP" + suffix,
    ]
    assert attempts == [1, 2, 3, 4, 5]
    assert (PILOT.scheme, PILOT.host, PILOT.port, PILOT.method, PILOT.accept_encoding) == (
        "https",
        "firms.modaps.eosdis.nasa.gov",
        443,
        "GET",
        "identity",
    )
    assert PILOT.max_body_bytes == sum(request.byte_limit for request in REQUESTS) == 8_454_144
    assert PILOT.max_logical_rows == sum(request.row_limit for request in REQUESTS) == 40_100
    assert PILOT.max_requests == 5 and PILOT.deadline_seconds == 30
    assert not any([PILOT.retries, PILOT.redirects, PILOT.substitutions])
    assert outcome(manifest) == COMPLETE
    assert manifest["source_revision"] == REVISION and manifest["run_id"]


@pytest.mark.parametrize(
    "scope",
    [
        replace(PILOT, host="firms.invalid"),
        replace(PILOT, scheme="http"),
        replace(PILOT, port=80),
        replace(PILOT, method="POST"),
        replace(PILOT, requests=(REQUESTS[0], replace(REQUESTS[1], route_template="/other"))),
        replace(PILOT, requests=(REQUESTS[0], replace(REQUESTS[1], source="MODIS_NRT"))),
        replace(PILOT, requests=REQUESTS + (REQUESTS[-1],)),
        replace(PILOT, requests=(REQUESTS[0], replace(REQUESTS[1], byte_limit=1), *REQUESTS[2:])),
        replace(PILOT, box=(0, 0, 1, 1)),
        replace(PILOT, first_day=date(2023, 1, 1)),
        replace(PILOT, deadline_seconds=31),
        replace(PILOT, max_in_flight=2),
        replace(PILOT, redirects=1),
        replace(PILOT, retries=1),
        replace(PILOT, substitutions=1),
    ],
)
def test_scope_refuses_before_credentials_or_transport(root, scope):
    def unexpected(*_):
        pytest.fail("An invalid scope must not dispatch or obtain a credential.")

    with pytest.raises(PermissionError, match="differs from"):
        run_pilot(
            SyntheticTransport(unexpected),
            unexpected,
            SyntheticAssetStore(root),
            execution=Execution.SYNTHETIC,
            scope=scope,
        )


@pytest.mark.parametrize("mode", [Execution.LIVE, "SYNTHETIC", True])
def test_live_and_implicit_authorization_refused(root, mode):
    def unexpected(*_):
        pytest.fail("A denied execution must not dispatch or read credentials.")

    with pytest.raises(PermissionError, match="disabled"):
        run_pilot(
            SyntheticTransport(unexpected),
            unexpected,
            SyntheticAssetStore(root),
            execution=mode,
        )


def test_transport_sequence_and_single_use():
    transport = SyntheticTransport(lambda *_: response())
    key = SyntheticCredential(ARTIFICIAL)
    with pytest.raises(PermissionError):
        transport.get(REQUESTS[0], key, 30)
    transport.begin()
    with pytest.raises(PermissionError):
        transport.get(REQUESTS[1], key, 30)
    transport.get(REQUESTS[0], key, 30)
    with pytest.raises(PermissionError):
        transport.get(REQUESTS[0], key, 30)
    transport.get(REQUESTS[4], key, 30)
    with pytest.raises(PermissionError):
        transport.get(REQUESTS[3], key, 30)
    with pytest.raises(PermissionError):
        transport.begin()


@pytest.mark.parametrize(
    ("override", "number", "reason", "expected"),
    [
        ({"VIIRS_NOAA21_SP": None}, 5, "UNAVAILABLE_STREAM", COMPLETE_PARTIAL),
        ({"MODIS_SP": None}, 2, "UNAVAILABLE_STREAM", COMPLETE_PARTIAL),
        (
            {"VIIRS_NOAA21_SP": "VIIRS_NOAA21_NRT,2020-01-01,2024-01-05"},
            5,
            "UNAVAILABLE_STREAM",
            COMPLETE_PARTIAL,
        ),
        (
            {"VIIRS_NOAA21_SP": "VIIRS_NOAA21_SP,2024-01-02,2024-01-05"},
            5,
            "WINDOW_OUTSIDE_REPORTED_BOUNDS",
            COMPLETE_PARTIAL,
        ),
        (
            {"VIIRS_NOAA21_SP": "VIIRS_NOAA21_SP,2024-01-01,2024-01-04"},
            5,
            "WINDOW_OUTSIDE_REPORTED_BOUNDS",
            COMPLETE_PARTIAL,
        ),
        (
            {"VIIRS_NOAA21_SP": "VIIRS_NOAA21_SP,2024-02-30,2024-04-05"},
            5,
            "AVAILABILITY_UNVERIFIED",
            PARTIAL,
        ),
        (
            {"VIIRS_NOAA21_SP": "VIIRS_NOAA21_SP,2024-01-05,2024-01-01"},
            5,
            "AVAILABILITY_UNVERIFIED",
            PARTIAL,
        ),
        (
            {
                "VIIRS_NOAA21_SP": "VIIRS_NOAA21_SP,2024-01-01,2024-01-05\nVIIRS_NOAA21_SP,2024-01-02,2024-01-05"
            },
            5,
            "AVAILABILITY_UNVERIFIED",
            PARTIAL,
        ),
    ],
)
def test_exact_stream_eligibility(root, override, number, reason, expected):
    manifest, attempts = run(root, {1: bounds(override)})
    assert number not in attempts
    assert receipt(manifest, number)["reason"] == reason
    assert outcome(manifest) == expected


@pytest.mark.parametrize(
    "data",
    [
        b"",
        synthetic_csv(AVAILABILITY_HEADER),
        b"bad\n",
        b"data_id,min_date,max_date\nMODIS_SP,2024-01-01\n",
        b'data_id,min_date,max_date\n"open',
    ],
)
def test_failed_availability_does_not_dispatch_area(root, data):
    manifest, attempts = run(root, {1: data})
    assert attempts == [1] and outcome(manifest) == FAILED
    assert receipt(manifest, 1)["reason"] == "MALFORMED_RESPONSE"
    assert {receipt(manifest, n)["reason"] for n in range(2, 6)} == {"AVAILABILITY_GATE_FAILED"}
    assert not list(root.iterdir())


def test_metadata_only_no_eligible_stream(root):
    manifest, attempts = run(
        root, {1: synthetic_csv(AVAILABILITY_HEADER, ["OTHER,2024-01-01,2024-01-05"])}
    )
    assert attempts == [1] and outcome(manifest) == FAILED
    assert manifest["area_row_counts"] is None
    assert {receipt(manifest, n)["reason"] for n in range(2, 6)} == {"UNAVAILABLE_STREAM"}


@pytest.mark.parametrize(
    ("number", "payload", "reason", "expected"),
    [
        (3, b"this is malformed\n", "MALFORMED_RESPONSE", PARTIAL),
        (2, area("T"), "VALIDATED_CSV_WITH_ROWS", COMPLETE_PARTIAL),
        (4, area(), "VALIDATED_ZERO_RETURNED_ROWS", COMPLETE),
        (1, lambda: response(status=401), "AUTHENTICATION_FAILURE", FAILED),
        (
            3,
            lambda: response(headers=(("Content-Length", "2097153"),)),
            "OVERSIZED_RESPONSE",
            PARTIAL,
        ),
    ],
)
def test_documented_failure_and_empty_scenarios(root, number, payload, reason, expected):
    manifest, attempts = run(root, {number: payload})
    assert outcome(manifest) == expected
    assert receipt(manifest, number)["reason"] == reason
    if number == 1:
        assert attempts == [1]
        assert receipt(manifest, 5)["reason"] == "BATCH_STOPPED_AUTHENTICATION"
    if number == 2:
        assert platform(manifest, "AQUA")["disposition"] == "EXPECTED_PLATFORM_NOT_RETURNED"
        assert platform(manifest, "TERRA")["attributed_counts"]["parsed"] == 1
    if number == 4:
        dates = platform(manifest, "NOAA_20")["dates"]
        assert all(
            day["coverage"] == "UNVERIFIED_COVERAGE" and day["counts"]["parsed"] == 0
            for day in dates
        )
    if expected == PARTIAL:
        assert any(item["asset"] for item in manifest["receipts"][1:])


def test_mixed_unavailable_and_unverified_bounds(root):
    inputs = {
        "VIIRS_NOAA20_SP": None,
        "VIIRS_NOAA21_SP": "VIIRS_NOAA21_SP,bad,2024-01-05",
    }
    manifest, attempts = run(root, {1: bounds(inputs)})
    assert attempts == [1, 2, 3] and outcome(manifest) == PARTIAL
    assert receipt(manifest, 4)["reason"] == "UNAVAILABLE_STREAM"
    assert receipt(manifest, 5)["reason"] == "AVAILABILITY_UNVERIFIED"


@pytest.mark.parametrize(
    ("date_number", "notices", "reason"),
    [
        (2, [True], "KNOWN_MISSING_DAY"),
        (2, [False, True], "COVERAGE_EVIDENCE_CONFLICT"),
        (1, [True], "COVERAGE_EVIDENCE_CONFLICT"),
    ],
)
def test_coverage_evidence_independent_of_request_execution(root, date_number, notices, reason):
    day = date(2024, 1, date_number)
    manifest, _ = run(
        root, notices=tuple(CoverageNotice("AQUA", day, signal) for signal in notices)
    )
    assert outcome(manifest) == COMPLETE_PARTIAL
    assert platform(manifest, "AQUA")["dates"][date_number - 1]["coverage"] == reason
    assert (
        platform(manifest, "TERRA")["dates"][date_number - 1]["coverage"] == "UNVERIFIED_COVERAGE"
    )


def test_excluded_rapid_row_cannot_contradict_standard_stream_gap(root):
    payload = synthetic_csv(AREA_HEADER, ["27,77,2024-01-03,N,2.0NRT"])
    notice = CoverageNotice("SUOMI_NPP", date(2024, 1, 3), True)
    manifest, _ = run(root, {3: payload}, notices=(notice,))
    snpp = receipt(manifest, 3)
    day = platform(manifest, "SUOMI_NPP")["dates"][2]
    assert snpp["rows"][0]["reason"] == "NON_STANDARD_MODE"
    assert day["coverage"] == "KNOWN_MISSING_DAY"
    assert day["counts"]["excluded"] == 1 and day["row_ordinals"] == [1]
    assert (root / snpp["asset"]["locator"]).read_bytes() == payload
    assert outcome(manifest) == COMPLETE_PARTIAL


def test_logical_row_accounting_and_scope(root):
    payload = synthetic_csv(
        AREA_HEADER,
        [
            "28,75,2024-01-01,T,6.1",
            '28,75,2024-01-01,T,"line one\nline two"',
            "wrong-width",
            "",
            "28,75,2024-01-01,A,6.1NRT",
            "28,75,2024-01-07,A,6.1",
            "28,79,2024-01-01,A,6.1",
            "28,75,2024-01-01,N,6.1",
            "28,75,2024-01-01,A,5.0",
            "unparseable,75,2024-01-01,A,6.1",
        ],
        "\r\n",
    )
    manifest, _ = run(root, {2: payload})
    modis = receipt(manifest, 2)
    assert modis["row_counts"] == {"parsed": 10, "accepted": 1, "quarantined": 4, "excluded": 5}
    assert [row["ordinal"] for row in modis["rows"]] == list(range(1, 11))
    assert modis["rows"][1]["reason"] == "MODE_UNVERIFIED"
    assert modis["rows"][3]["reason"] == "FIELD_COUNT_MISMATCH"
    assert {row["reason"] for row in modis["rows"] if row["disposition"] == "EXCLUDED"} == {
        "NON_STANDARD_MODE",
        "OUTSIDE_DATES",
        "OUTSIDE_BOX",
        "UNEXPECTED_PLATFORM",
        "UNEXPECTED_COLLECTION",
    }
    assert modis["rows"][0]["locator"]["asset_id"] == modis["asset"]["asset_id"]
    assert (root / modis["asset"]["locator"]).read_bytes() == payload
    assert platform(manifest, "AQUA")["dates"][0]["counts"] is None
    assert platform(manifest, "AQUA")["unresolved_platform_attribution"] == 2


def test_nonempty_unknown_platform_can_account_for_aqua(root):
    manifest, _ = run(root, {2: area("T", "UNKNOWN")})
    aqua = platform(manifest, "AQUA")
    assert outcome(manifest) == COMPLETE_PARTIAL and aqua["disposition"] == "PLATFORM_UNRESOLVED"
    assert aqua["dates"][0]["counts"] is None
    assert aqua["dates"][1]["counts"]["parsed"] == 0


@pytest.mark.parametrize(
    ("payload", "reason", "prefix"),
    [
        (area("N") + b'"open', "MALFORMED_RESPONSE", 1),
        (area("N") + area(), "MALFORMED_RESPONSE", 1),
        (area() + b"wrong-width\n" * 10_001, "ROW_LIMIT_EXCEEDED", 10_001),
        (area() + b"\xff\n", "MALFORMED_RESPONSE", 0),
    ],
)
def test_invalid_area_body_receipt_uses_diagnostic_counts(root, payload, reason, prefix):
    manifest, _ = run(root, {3: payload})
    area_receipt = receipt(manifest, 3)
    assert area_receipt["reason"] == reason
    assert area_receipt["diagnostic_logical_records"] == prefix
    assert area_receipt["parsed_rows"] is None and area_receipt["asset"] is None
    assert area_receipt["response"]["rejected_bytes"] == len(payload)
    assert platform(manifest, "SUOMI_NPP")["dates"][0]["counts"] is None


@pytest.mark.parametrize("field_size", [131_071, 131_072, 131_073, None])
def test_well_framed_large_field_retains_unchanged_asset(root, field_size):
    prefix = area() + b'27,77,2024-01-03,N,"'
    suffix = b'"\n'
    if field_size is None:
        size = REQUESTS[2].byte_limit - len(prefix) - len(suffix)
        field = b"x" * (size - 2) + b"\r\n"
    else:
        field = b"x" * field_size
    payload = prefix + field + suffix
    old_limit = csv.field_size_limit()
    manifest, _ = run(root, {3: payload})
    assert csv.field_size_limit() == old_limit
    snpp = receipt(manifest, 3)
    assert snpp["reason"] == "VALIDATED_CSV_WITH_ROWS"
    assert snpp["row_counts"] == {"parsed": 1, "accepted": 0, "quarantined": 1, "excluded": 0}
    assert snpp["rows"][0]["reason"] == "MODE_UNVERIFIED"
    assert snpp["asset"]["sha256"] == hashlib.sha256(payload).hexdigest()
    assert (root / snpp["asset"]["locator"]).read_bytes() == payload


@pytest.mark.parametrize(
    ("suffix", "reason"),
    [
        (b"", "MALFORMED_RESPONSE"),
        (b'\xff"\n', "MALFORMED_RESPONSE"),
        (b'"\n', "OVERSIZED_RESPONSE"),
    ],
)
def test_large_fields_do_not_bypass_framing_or_body_cap(root, suffix, reason):
    prefix = area() + b'27,77,2024-01-03,N,"'
    size = REQUESTS[2].byte_limit - len(prefix) - 1 if reason == "OVERSIZED_RESPONSE" else 131_073
    old_limit = csv.field_size_limit()
    manifest, _ = run(root, {3: prefix + b"x" * size + suffix})
    assert csv.field_size_limit() == old_limit
    snpp = receipt(manifest, 3)
    assert snpp["reason"] == reason
    assert snpp["rows"] == [] and snpp["asset"] is None


def test_large_field_storage_failure_leaves_no_admitted_asset(root):
    payload = area() + b'27,77,2024-01-03,N,"' + b"x" * 131_073 + b'"\n'
    path = root / f"synthetic-{hashlib.sha256(payload).hexdigest()}.csv"
    path.write_bytes(b"artificial conflict")
    path.chmod(0o400)
    old_limit = csv.field_size_limit()
    manifest, attempts = run(root, {3: payload})
    assert csv.field_size_limit() == old_limit
    assert attempts == [1, 2, 3, 4, 5]
    item = receipt(manifest, 3)
    assert item["reason"] == "RAW_ASSET_CONFLICT" and item["asset"] is None
    assert item["rows"] == [] and item["diagnostic_logical_records"] == 1
    assert item["response"]["admitted_bytes"] == 0
    assert path.read_bytes() == b"artificial conflict"


def test_exact_aggregate_logical_row_budget(root):
    metadata = bounds() + b"".join(
        f"UNTRACKED_{index},2024-01-01,2024-01-05\n".encode() for index in range(96)
    )
    inputs = {1: metadata}
    for request, token in zip(REQUESTS[1:], ("T", "N", "N20", "N21"), strict=True):
        header, line = area(token).splitlines(keepends=True)
        inputs[request.number] = header + line * request.row_limit
    _, line = area("A").splitlines(keepends=True)
    inputs[2] = inputs[2][: -len(line)] + line
    manifest, _ = run(root, inputs)
    assert manifest["budgets"]["logical_data_rows_charged"] == 40_100
    assert manifest["area_row_counts"]["parsed"] == 40_000
    assert receipt(manifest, 1)["parsed_rows"] == 100
    assert outcome(manifest) == COMPLETE


@pytest.mark.parametrize(
    ("provider", "reason", "diagnostic"),
    [
        (lambda: fail(ConnectionError("key-bearing exception"))(), "TRANSPORT_FAILURE", None),
        (
            lambda: fail(ssl.SSLCertVerificationError("key-bearing exception"))(),
            "TRANSPORT_FAILURE",
            "TLS_FAILURE",
        ),
        (
            lambda: fail(TimeoutError("key-bearing exception"))(),
            "TRANSPORT_FAILURE",
            "DEADLINE_EXCEEDED",
        ),
        (lambda: Response(200, (), fail(IncompleteBody())), "TRUNCATED_RESPONSE", None),
        (
            lambda: response(area("N"), headers=(("Content-Length", "12345"),)),
            "TRUNCATED_RESPONSE",
            None,
        ),
        (lambda: response(area("N"), status=206), "TRUNCATED_RESPONSE", None),
        (
            lambda: response(area("N"), headers=(("Content-Encoding", "gzip"),)),
            "UNEXPECTED_CONTENT_ENCODING",
            None,
        ),
        (
            lambda: response(area("N"), headers=(("Content-Type", "text/html"),)),
            "MALFORMED_RESPONSE",
            None,
        ),
        (
            lambda: response(status=302, headers=(("Location", "https://example.invalid"),)),
            "HTTP_FAILURE",
            None,
        ),
        (lambda: response(status=500), "HTTP_FAILURE", None),
    ],
)
def test_transport_failures_continue_other_eligible_routes(root, provider, reason, diagnostic):
    manifest, attempts = run(root, {3: provider})
    assert attempts == [1, 2, 3, 4, 5]
    assert outcome(manifest) == PARTIAL
    item = receipt(manifest, 3)
    assert (item["reason"], item["response"]["diagnostic"], item["asset"]) == (
        reason,
        diagnostic,
        None,
    )


@pytest.mark.parametrize(
    ("status", "data", "stop"),
    [
        (429, b"", "BATCH_STOPPED_QUOTA"),
        (403, b"", "BATCH_STOPPED_AUTH_OR_QUOTA_UNRESOLVED"),
        (400, b"Invalid MAP_KEY\n", "BATCH_STOPPED_AUTHENTICATION"),
        (200, b"Transaction limit exceeded", "BATCH_STOPPED_QUOTA"),
    ],
)
def test_refusal_stops_batch_after_prior_success(root, status, data, stop):
    manifest, attempts = run(root, {3: response(data, status=status)})
    assert attempts == [1, 2, 3] and outcome(manifest) == PARTIAL
    assert receipt(manifest, 2)["asset"]
    assert receipt(manifest, 4)["reason"] == receipt(manifest, 5)["reason"] == stop


@pytest.mark.parametrize(
    ("status", "failure", "stop"),
    [
        (401, "AUTHENTICATION_FAILURE", "BATCH_STOPPED_AUTHENTICATION"),
        (429, "QUOTA_FAILURE", "BATCH_STOPPED_QUOTA"),
        (403, "AUTH_OR_QUOTA_UNRESOLVED", "BATCH_STOPPED_AUTH_OR_QUOTA_UNRESOLVED"),
    ],
)
@pytest.mark.parametrize(
    ("headers", "diagnostic"),
    [
        ((("X-Malformed", "\udcff"),), "MALFORMED_RESPONSE"),
        ((("Content-Length", "invalid-test-length"),), "MALFORMED_RESPONSE"),
        ((("Content-Encoding", "gzip"),), "UNEXPECTED_CONTENT_ENCODING"),
        ((("Content-Length", "1"), ("content-length", "2")), "MALFORMED_RESPONSE"),
        ((("Content-Range", "bytes 0-7/10"),), "TRUNCATED_RESPONSE"),
    ],
)
def test_stop_status_survives_invalid_response_metadata(
    root, status, failure, stop, headers, diagnostic
):
    def unexpected_read(*_):
        pytest.fail("A recognized refusal must skip the body.")

    manifest, attempts = run(root, {3: Response(status, headers, unexpected_read)})
    assert attempts == [1, 2, 3] and outcome(manifest) == PARTIAL
    item = receipt(manifest, 3)
    assert (item["reason"], item["asset"]) == (failure, None)
    assert item["response"]["status"] == status
    assert item["response"]["diagnostic"] == diagnostic
    assert item["response"]["received_bytes"] == 0
    assert "invalid-test-length" not in json.dumps(manifest)
    assert all(receipt(manifest, slot)["reason"] == stop for slot in (4, 5))


@pytest.mark.parametrize(
    ("status", "refusal"), [(401, "AUTHENTICATION_FAILURE"), (429, "QUOTA_FAILURE")]
)
def test_stop_status_with_detected_credential_exposure(root, status, refusal):
    reflected = ("X-Reflection", ARTIFICIAL.decode())
    reply = response(ARTIFICIAL, status=status, headers=(("X-Malformed", "\udcff"), reflected))
    manifest, attempts = run(root, {3: reply})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3]
    assert item["reason"] == "CREDENTIAL_EXPOSURE" and item["asset"] is None
    assert item["response"]["diagnostic"] == refusal and item["response"]["status"] is None
    assert not item["response"]["body_started"]
    assert (
        receipt(manifest, 4)["reason"]
        == receipt(manifest, 5)["reason"]
        == ("BATCH_STOPPED_CREDENTIAL_EXPOSURE")
    )


def test_ordinary_malformed_header_does_not_stop_remaining_requests(root):
    reply = response(area("N"), headers=(("X-Malformed", "\udcff"),))
    manifest, attempts = run(root, {3: reply})
    assert attempts == [1, 2, 3, 4, 5] and outcome(manifest) == PARTIAL
    item = receipt(manifest, 3)
    assert item["reason"] == "MALFORMED_RESPONSE" and item["asset"] is None
    assert "\\udcff" not in json.dumps(manifest)


@pytest.mark.parametrize("stage", ["connection", "stream", "eof"])
def test_one_total_deadline_includes_exchange_slow_reads_and_eof(root, stage):
    now = [0.0]

    def late():
        if stage == "connection":
            now[0] = 30
        chunks = iter((b"first", b"second", b""))

        def slow_read(_, deadline):
            assert deadline == 30.0
            data = next(chunks)
            now[0] += {"stream": 16, "eof": 10}.get(stage, 0)
            return data

        return Response(200, (), slow_read)

    manifest, attempts = run(root, {3: late}, clock=lambda: now[0])
    assert attempts == [1, 2, 3, 4, 5]
    item = receipt(manifest, 3)
    assert item["reason"] == "TRANSPORT_FAILURE"
    assert item["response"]["diagnostic"] == "DEADLINE_EXCEEDED"
    assert item["response"]["body_started"] == (stage != "connection")
    assert not item["response"]["body_complete"] and item["asset"] is None


@pytest.mark.parametrize(
    ("cap", "payload", "success"),
    [
        (65_536, b"x" * 65_536, True),
        (65_536, b"x" * 100_000, False),
        (0, b"", True),
        (0, b"x", False),
    ],
)
def test_exact_byte_boundary_overflow_probe_and_exhausted_aggregate(cap, payload, success):
    metadata = ResponseMetadata()
    body = BytesIO(payload)
    reads = []

    def read(size, _):
        reads.append(size)
        return body.read(size)

    def admit():
        return receive(
            lambda: Response(200, (), read),
            SyntheticCredential(ARTIFICIAL),
            metadata,
            deadline=30,
            clock=lambda: 0,
            cap=cap,
        )

    if success:
        assert admit().data == payload and metadata.body_complete
    else:
        with pytest.raises(ResponseFailure, match="^OVERSIZED_RESPONSE$"):
            admit()
        assert metadata.rejected_bytes == cap + 1 and metadata.admitted_bytes == 0
        assert not metadata.body_complete
    assert metadata.received_bytes == (len(payload) if success else cap + 1)
    assert reads[-1] == 1 and body.tell() == min(len(payload), cap + 1)


def test_declared_overflow_skips_the_body(root):
    def unexpected(*_):
        pytest.fail("Declared oversize should fail before a body read.")

    manifest, _ = run(root, {3: Response(200, (("Content-Length", "2097153"),), unexpected)})
    item = receipt(manifest, 3)
    assert item["reason"] == "OVERSIZED_RESPONSE" and item["response"]["received_bytes"] == 0


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("success", "VALIDATED_CSV_WITH_ROWS"),
        ("bad_headers", "MALFORMED_RESPONSE"),
        ("http", "HTTP_FAILURE"),
        ("redirect", "CREDENTIAL_EXPOSURE"),
        ("exception", "TRANSPORT_FAILURE"),
        ("timeout", "TRANSPORT_FAILURE"),
        ("reflected_body", "CREDENTIAL_EXPOSURE"),
        ("reflected_header", "CREDENTIAL_EXPOSURE"),
        ("assignment", "CREDENTIAL_EXPOSURE"),
        ("malicious_classification", "TRANSPORT_FAILURE"),
    ],
)
def test_credentials_do_not_enter_receipts_or_assets(root, kind, expected):
    key = ARTIFICIAL.decode()
    options = {
        "success": lambda: response(
            area("N"),
            headers=(
                ("Content-Type", "text/csv; charset=utf-8"),
                ("Set-Cookie", "session=discard"),
                ("Date", "Mon, 01 Jan 2024 12:00:00 GMT"),
            ),
        ),
        "bad_headers": lambda: response(area("N"), headers=(("Content-Length", "oops"),)),
        "http": lambda: response(b"Error page with internal notes", status=500),
        "redirect": lambda: response(
            status=302, headers=(("Location", f"https://example.invalid/{key}"),)
        ),
        "exception": fail(ConnectionError(f"detail: {key}")),
        "timeout": fail(TimeoutError(f"detail: {key}")),
        "reflected_body": lambda: response(area("N") + ARTIFICIAL),
        "reflected_header": lambda: response(area("N"), headers=(("Retry-After", key),)),
        "assignment": lambda: response(area("N") + b"MAP_KEY: synthetic-unknown-marker"),
        "malicious_classification": fail(ResponseFailure(key)),
    }
    manifest, attempts = run(root, {3: options[kind]})
    text = json.dumps(manifest)
    assert not any(
        term in text
        for term in (key, "session=discard", "internal notes", "example.invalid", "oops")
    )
    assert receipt(manifest, 3)["reason"] == expected
    assert all(ARTIFICIAL not in path.read_bytes() for path in root.iterdir())
    assert key not in repr(SyntheticCredential(ARTIFICIAL))
    assert key not in repr(response(ARTIFICIAL, headers=(("Custom", key),)))
    if expected == "CREDENTIAL_EXPOSURE":
        assert (
            attempts == [1, 2, 3]
            and receipt(manifest, 4)["reason"] == "BATCH_STOPPED_CREDENTIAL_EXPOSURE"
        )
        assert receipt(manifest, 3)["asset"] is None
        assert receipt(manifest, 3)["response"]["status"] is None
    if kind == "success":
        assert receipt(manifest, 3)["response"]["date"] == "2024-01-01T12:00:00+00:00"


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        ("original-cookie", 200),
        ("split-cookie", 200),
        ("reflected-cookie", 200),
        ("reflected-authorization", 200),
        ("cookie-error", 500),
        ("reflected-redirect", 302),
    ],
)
def test_cookie_and_authorization_material_cannot_reach_assets(root, kind, status):
    cookie = b"ARTIFICIAL_REVIEW_COOKIE"
    auth = b"ARTIFICIAL_REVIEW_AUTH"
    cookie_row = b'27,77,2024-01-03,N,"Cookie: fixture_session=' + cookie + b'"\n'
    headers = (
        ("sEt-CoOkIe", "first=ARTIFICIAL_UNUSED_COOKIE; Secure"),
        ("SET-COOKIE", "fixture_session=" + cookie.decode() + "; HttpOnly"),
    )
    if kind == "original-cookie":
        reply = response(area() + cookie_row)
    elif kind == "split-cookie":
        chunks = iter((area() + cookie_row[:28], cookie_row[28:51], cookie_row[51:], b""))
        reply = Response(status, (), lambda *_: next(chunks))
    elif kind == "reflected-cookie":
        reply = response(area() + b"27,77,2024-01-03,N," + cookie + b"\n", headers=headers)
    elif kind == "reflected-authorization":
        reply = response(
            area() + b"27,77,2024-01-03,N," + auth + b"\n",
            headers=(("aUtHoRiZaTiOn", "Bearer " + auth.decode()),),
        )
    elif kind == "cookie-error":
        reply = response(b"sEt-CoOkIe: fixture_session=" + cookie, status=status)
    else:
        location = ("Location", "https://example.invalid/" + cookie.decode())
        reply = response(status=status, headers=(location, *headers))
    manifest, attempts = run(root, {3: reply})
    assert attempts == [1, 2, 3] and outcome(manifest) == PARTIAL
    item = receipt(manifest, 3)
    assert item["reason"] == "CREDENTIAL_EXPOSURE" and item["asset"] is None
    assert item["response"]["rejected_bytes"] == item["response"]["received_bytes"]
    assert all(
        receipt(manifest, n)["reason"] == "BATCH_STOPPED_CREDENTIAL_EXPOSURE" for n in (4, 5)
    )
    serialized = json.dumps(manifest).encode()
    for value in (cookie, auth, b"ARTIFICIAL_UNUSED_COOKIE", b"example.invalid"):
        assert value not in serialized
        assert all(value not in path.read_bytes() for path in root.iterdir())


@pytest.mark.parametrize(
    ("header", "declaration", "literal"),
    [
        ("sEt-CoOkIe", "sid=Z4k9Jx2; HttpOnly", b"Z4k9Jx2"),
        ("Authorization", "Bearer Z4k9Jx2", b"Z4k9Jx2"),
        ("Proxy-Authorization", "Basic ~", b"~"),
        ("Cookie", 'other=; sid="Q"', b"Q"),
        ("Set-Cookie", "sid=ARTIFICIAL_LONG_REFLECTION", b"ARTIFICIAL_LONG_REFLECTION"),
    ],
)
def test_declared_credentials_stop_before_raw_publication(root, header, declaration, literal):
    prefix = area() + b'27,77,2024-01-03,N,"prefix'
    payload = prefix + literal + b'suffix"\n'
    chunks = iter((prefix + literal[:1], literal[1:] + b'suffix"\n', b""))
    reply = Response(200, ((header, declaration),), lambda *_: next(chunks))
    manifest, attempts = run(root, {3: reply})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3] and outcome(manifest) == PARTIAL
    assert item["reason"] == "CREDENTIAL_EXPOSURE" and item["asset"] is None
    assert item["response"]["rejected_bytes"] == len(payload)
    assert item["response"]["admitted_bytes"] == 0
    assert len(list(root.iterdir())) == 2
    assert all(
        receipt(manifest, slot)["reason"] == "BATCH_STOPPED_CREDENTIAL_EXPOSURE" for slot in (4, 5)
    )


@pytest.mark.parametrize(
    ("cookie", "field", "value"),
    [
        ("6519283", "Retry-After", "6519283"),
        ("2024-04-05T00:00:00+00:00", "Date", "Fri, 05 Apr 2024 00:00:00 GMT"),
        ("2024-04-05T00:00:00+00:00", "Last-Modified", "Fri, 05 Apr 2024 00:00:00 GMT"),
        ("2024-04-05T00:00:00+00:00", "Retry-After", "Fri, 05 Apr 2024 00:00:00 GMT"),
    ],
)
def test_declared_credentials_are_excluded_from_receipt_metadata(root, cookie, field, value):
    headers = ((field, value), ("Set-Cookie", f"sid={cookie}; HttpOnly"))
    manifest, attempts = run(root, {3: response(area("N"), headers=headers)})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3] and item["reason"] == "CREDENTIAL_EXPOSURE"
    assert item["asset"] is None and not item["response"]["body_started"]
    assert cookie not in json.dumps(manifest)
    assert all(
        receipt(manifest, slot)["reason"] == "BATCH_STOPPED_CREDENTIAL_EXPOSURE" for slot in (4, 5)
    )


@pytest.mark.parametrize("declare", [False, True], ids=["clean", "declared"])
@pytest.mark.parametrize(
    ("receipt_field", "wire_headers", "normalized"),
    [
        ("status", (), 200),
        ("media_type", (("Content-Type", " \tTEXT/CSV "),), "text/csv"),
        ("charset", (("Content-Type", 'text/csv; charset="UTF-8"'),), "utf-8"),
        ("content_encoding", (("Content-Encoding", " IDENTITY\t"),), "identity"),
        ("declared_bytes", (("Content-Length", f" 00{len(area('N'))}\t"),), len(area("N"))),
        ("date", (("Date", "Fri, 05 Apr 2024 00:00:00 GMT"),), "2024-04-05T00:00:00+00:00"),
        (
            "last_modified",
            (("Last-Modified", "Fri, 05 Apr 2024 00:00:00 GMT"),),
            "2024-04-05T00:00:00+00:00",
        ),
        ("retry_after_seconds", (("Retry-After", " 006519283\t"),), 6519283),
        (
            "retry_after_date",
            (("Retry-After", " Fri, 05 Apr 2024 00:00:00 GMT"),),
            "2024-04-05T00:00:00+00:00",
        ),
    ],
)
def test_response_evidence_fields_require_containment(
    root, declare, receipt_field, wire_headers, normalized
):
    payload = area("N")
    headers = wire_headers
    if declare:
        headers += (("Set-Cookie", f'sid="{normalized}"; HttpOnly'), ("Cookie", "other=~"))
    manifest, attempts = run(root, {3: response(payload, headers=headers)})
    item = receipt(json.loads(json.dumps(manifest)), 3)
    evidence = item["response"]
    if declare:
        assert attempts == [1, 2, 3] and outcome(manifest) == PARTIAL
        assert item["reason"] == "CREDENTIAL_EXPOSURE" and item["asset"] is None
        assert evidence["body_started"] is False and evidence["admitted_bytes"] == 0
        assert all(evidence[member.name] is None for member in fields(transport._ResponseFields))
        assert set(path.read_bytes() for path in root.iterdir()) == {bounds(), area("T", "A")}
        assert all(
            receipt(manifest, i)["reason"] == "BATCH_STOPPED_CREDENTIAL_EXPOSURE" for i in (4, 5)
        )
    else:
        assert attempts == [1, 2, 3, 4, 5]
        assert item["reason"] == "VALIDATED_CSV_WITH_ROWS"
        assert evidence[receipt_field] == normalized
        assert item["asset"]["sha256"] == hashlib.sha256(payload).hexdigest()
        assert (root / item["asset"]["locator"]).read_bytes() == payload


@pytest.mark.parametrize(
    ("status", "diagnostic"), [(200, None), (401, "AUTHENTICATION_FAILURE"), (429, "QUOTA_FAILURE")]
)
def test_partial_header_normalization_is_screened_on_failure(root, status, diagnostic):
    headers = (
        ("Content-Encoding", "IDENTITY"),
        ("Content-Range", "bytes 0-5/6"),
        ("Set-Cookie", "sid=identity"),
    )
    manifest, attempts = run(root, {3: response(area("N"), status=status, headers=headers)})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3] and item["reason"] == "CREDENTIAL_EXPOSURE"
    assert item["asset"] is None and not item["response"]["body_started"]
    assert item["response"]["diagnostic"] == diagnostic
    assert all(
        item["response"][member.name] is None for member in fields(transport._ResponseFields)
    )
    assert all(
        receipt(manifest, i)["reason"] == "BATCH_STOPPED_CREDENTIAL_EXPOSURE" for i in (4, 5)
    )


def test_added_response_field_is_screened_and_absent_from_failure_evidence(root, monkeypatch):
    @dataclass
    class ExtendedFields(transport._ResponseFields):
        future_header: str | None = "f3-mock-value"

    parse_headers = transport._parse_headers

    def normalize(reply, token, pending, reflections):
        parse_headers(reply, token, pending, reflections)
        value = dict(reply.headers).get("X-Future")
        pending.future_header = value.lower() if value else None

    monkeypatch.setattr(transport, "_ResponseFields", ExtendedFields)
    monkeypatch.setattr(transport, "_parse_headers", normalize)
    headers = (("X-Future", "F3-MOCK-VALUE"), ("Set-Cookie", "sid=f3-mock-value"))
    manifest, attempts = run(root, {3: response(area("N"), headers=headers)})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3] and item["reason"] == "CREDENTIAL_EXPOSURE"
    assert item["response"]["future_header"] is None and item["asset"] is None
    assert "f3-mock-value" not in json.dumps(manifest)


def test_staged_values_changed_during_body_read_cannot_reach_evidence(root, monkeypatch):
    pending_fields = []
    parse_headers = transport._parse_headers

    def normalize(reply, token, pending, reflections):
        parse_headers(reply, token, pending, reflections)
        pending_fields.append(pending)

    monkeypatch.setattr(transport, "_parse_headers", normalize)
    data = BytesIO(area("N"))

    def read(size, _deadline):
        pending_fields[-1].media_type = "f3-mock-value"
        return data.read(size)

    headers = (("Content-Type", "text/csv"), ("Set-Cookie", "sid=f3-mock-value"))
    manifest, attempts = run(root, {3: Response(200, headers, read)})
    assert attempts == [1, 2, 3, 4, 5]
    assert receipt(manifest, 3)["response"]["media_type"] == "text/csv"
    assert "f3-mock-value" not in json.dumps(manifest)


@pytest.mark.parametrize("size", [1, 2, 7, 8, 64, 256])
def test_declared_lengths_cross_body_chunks_without_changing_safe_prior_assets(root, size):
    literal = b"~" * size
    payload = area() + b'27,77,2024-01-03,N,"pre' + literal + b'post"\n'
    data = BytesIO(payload)
    headers = (("Set-Cookie", "sid=" + literal.decode()), ("Authorization", "Bearer other-value"))
    reply = Response(200, headers, lambda n, _: data.read(min(5, n)))
    manifest, attempts = run(root, {3: reply})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3] and item["reason"] == "CREDENTIAL_EXPOSURE"
    assert item["asset"] is None and item["response"]["rejected_bytes"] == len(payload)
    assert set(path.read_bytes() for path in root.iterdir()) == {bounds(), area("T", "A")}


def test_short_declaration_does_not_recheck_trusted_failure_codes(root):
    headers = (("Set-Cookie", "sid=E"), ("X-Fixture", "E"))
    manifest, attempts = run(root, {3: response(status=401, headers=headers)})
    item = receipt(json.loads(json.dumps(manifest)), 3)
    assert attempts == [1, 2, 3]
    assert item["reason"] == "CREDENTIAL_EXPOSURE" and item["asset"] is None
    assert item["response"]["diagnostic"] == "AUTHENTICATION_FAILURE"
    assert all(
        receipt(manifest, i)["reason"] == "BATCH_STOPPED_CREDENTIAL_EXPOSURE" for i in (4, 5)
    )


@pytest.mark.parametrize(
    ("status", "diagnostic"), [(401, "AUTHENTICATION_FAILURE"), (429, "QUOTA_FAILURE")]
)
def test_short_reflection_in_malformed_header_preserves_refusal(root, status, diagnostic):
    headers = (("Retry-After", "6519283\udcff"), ("Set-Cookie", "sid=6519283"))
    manifest, attempts = run(root, {3: response(status=status, headers=headers)})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3] and not item["response"]["body_started"]
    assert item["reason"] == "CREDENTIAL_EXPOSURE" and item["asset"] is None
    assert item["response"]["diagnostic"] == diagnostic
    assert "6519283" not in json.dumps(manifest)
    assert all(
        receipt(manifest, slot)["reason"] == "BATCH_STOPPED_CREDENTIAL_EXPOSURE" for slot in (4, 5)
    )


@pytest.mark.parametrize(
    "declaration",
    [
        ("Authorization", "Opaque fixture-secret"),
        ("Set-Cookie", 'sid="unclosed'),
        ("Cookie", ";".join(f"k{i}=q{i}" for i in range(101))),
    ],
)
def test_unscreenable_credential_declarations_stop_before_read(root, declaration):
    manifest, attempts = run(root, {3: response(area("N"), headers=(declaration,))})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3]
    assert item["reason"] == "CREDENTIAL_EXPOSURE" and item["asset"] is None
    assert not item["response"]["body_started"]
    assert declaration[1] not in json.dumps(manifest)


def test_short_values_without_a_credential_declaration_are_ordinary_data(root):
    payload = area() + b"27,77,2024-01-03,N,6519283\n"
    headers = (("X-Fixture", "Z4k9Jx2"), ("Retry-After", "6519283"))
    manifest, attempts = run(root, {3: response(payload, headers=headers)})
    item = receipt(manifest, 3)
    assert attempts == [1, 2, 3, 4, 5]
    assert item["reason"] == "VALIDATED_CSV_WITH_ROWS"
    assert item["rows"][0]["reason"] == "MODE_UNVERIFIED"
    assert item["response"]["retry_after_seconds"] == 6519283
    assert (root / item["asset"]["locator"]).read_bytes() == payload
    assert item["asset"]["sha256"] == hashlib.sha256(payload).hexdigest()


@pytest.mark.parametrize(
    "headers",
    [
        (
            ("Set-Cookie", "first=ARTIFICIAL_FIRST_COOKIE; Secure"),
            ("set-cookie", "second=ARTIFICIAL_SECOND_COOKIE; HttpOnly"),
            ("Authorization", "Basic ARTIFICIAL_HEADER_CREDENTIAL"),
        ),
        (("Set-Cookie", 'sid="Q"; HttpOnly'), ("Authorization", "Bearer ~")),
    ],
)
def test_credential_metadata_alone_is_discarded_without_changing_safe_body(root, headers):
    payload = area("N", newline="\r\n")
    manifest, attempts = run(root, {3: response(payload, headers=headers)})
    assert attempts == [1, 2, 3, 4, 5] and outcome(manifest) == COMPLETE
    item = receipt(manifest, 3)
    assert (root / item["asset"]["locator"]).read_bytes() == payload
    assert item["asset"]["sha256"] == hashlib.sha256(payload).hexdigest()
    serialized = json.dumps(manifest)
    assert "ARTIFICIAL_" not in serialized and "~" not in serialized
    assert all(value not in serialized for _, value in headers)


def test_no_network_fallback_no_secret_lookup_and_safe_cli(root, monkeypatch, capsys):
    def unexpected(*_):
        pytest.fail("An offline command must not resolve hosts, open sockets or look up secrets.")

    monkeypatch.setattr(socket, "getaddrinfo", unexpected)
    monkeypatch.setattr(socket, "create_connection", unexpected)
    monkeypatch.setattr(socket, "socket", unexpected)
    monkeypatch.setattr(os, "getenv", unexpected)
    monkeypatch.setattr("sys.argv", ["acquisition"])
    cli.main()
    dry = json.loads(capsys.readouterr().out)
    assert not dry["live_authorized"] and dry["scope"]["deadline_seconds"] == 30
    monkeypatch.setattr("sys.argv", ["acquisition", "--simulate"])
    cli.main()
    demonstration = json.loads(capsys.readouterr().out)
    assert demonstration["data_origin"] == "SYNTHETIC" and outcome(demonstration) == COMPLETE
    monkeypatch.setattr(
        "sys.argv", ["acquisition", "--url", "https://example.invalid/" + ARTIFICIAL.decode()]
    )
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2
    assert ARTIFICIAL.decode() not in capsys.readouterr().err
    assert outcome(run(root)[0]) == COMPLETE


def test_provider_failure_and_real_looking_input_are_safe(root):
    key = ARTIFICIAL.decode()
    for provider in (
        fail(ValueError(key)),
        lambda: "real-looking-key",
        lambda: SyntheticCredential(b"unlabeled"),
    ):
        with pytest.raises(
            PermissionError, match="^Synthetic credential provision failed\\.$"
        ) as error:
            run_pilot(
                SyntheticTransport(lambda *_: pytest.fail("Dispatch after a credential failure.")),
                provider,
                SyntheticAssetStore(root),
                execution=Execution.SYNTHETIC,
            )
        assert key not in str(error.value) and error.value.__suppress_context__


def test_storage_exact_bytes_lf_crlf_and_repeat(root):
    store = SyntheticAssetStore(root)
    files = []
    for newline in ("\n", "\r\n"):
        raw = area("T", "A", newline=newline)
        body = AdmittedBody(asset_id(raw), raw)
        item = store.retain(body)
        assert store.retain(body) == item
        assert item.sha256 == hashlib.sha256(raw).hexdigest() and item.size_bytes == len(raw)
        assert item.asset_id == "asset:" + item.sha256 and item.data_origin == "SYNTHETIC"
        files.append(root / item.locator)
        assert files[-1].read_bytes() == raw
    assert files[0] != files[1] and set(root.iterdir()) == set(files)


def test_storage_conflict_preserves_existing_and_blocks_false_hash(root):
    store = SyntheticAssetStore(root)
    raw = area("T")
    body = AdmittedBody(asset_id(raw), raw)
    conflict = root / f"synthetic-{body.identity.split(':')[1]}.csv"
    conflict.write_bytes(b"x" * len(raw))
    conflict.chmod(0o400)
    with pytest.raises(StorageFailure, match="RAW_ASSET_CONFLICT"):
        store.retain(body)
    assert conflict.read_bytes() == b"x" * len(raw) and list(root.iterdir()) == [conflict]
    with pytest.raises(StorageFailure, match="RAW_ASSET_CONFLICT"):
        store.retain(AdmittedBody(asset_id(raw), b"different"))


def test_storage_write_failure_cleans_partial_files(root, monkeypatch):
    monkeypatch.setattr(os, "fsync", fail(OSError("simulated interruption")))
    raw = area("N")
    with pytest.raises(StorageFailure, match="RAW_STORAGE_FAILURE"):
        SyntheticAssetStore(root).retain(AdmittedBody(asset_id(raw), raw))
    assert not list(root.iterdir())


def test_storage_unsafe_paths_and_symlink_destinations(root):
    link = root.parent / "redirect"
    link.symlink_to(root, target_is_directory=True)
    for path in (link, link / "child", root / ".." / root.name, Path("/does-not-exist")):
        with pytest.raises(StorageFailure, match="UNSAFE_OUTPUT_PATH"):
            SyntheticAssetStore(path).validate()
    public = root.parent / "public"
    public.mkdir(mode=0o755)
    with pytest.raises(StorageFailure, match="UNSAFE_OUTPUT_PATH"):
        SyntheticAssetStore(public).validate()
    raw = area("N")
    body = AdmittedBody(asset_id(raw), raw)
    target = root.parent / "elsewhere"
    target.write_bytes(b"kept")
    link = root / f"synthetic-{body.identity.split(':')[1]}.csv"
    link.symlink_to(target)
    with pytest.raises(StorageFailure, match="RAW_ASSET_CONFLICT"):
        SyntheticAssetStore(root).retain(body)
    assert target.read_bytes() == b"kept" and link.is_symlink()


def test_storage_failure_leaves_partial_scope_and_no_accepted_rows_for_failed_asset(root):
    raw = area("N")
    collision = root / f"synthetic-{asset_id(raw).split(':')[1]}.csv"
    collision.write_bytes(b"conflict")
    collision.chmod(0o400)
    manifest, attempts = run(root)
    assert attempts == [1, 2, 3, 4, 5] and outcome(manifest) == PARTIAL
    item = receipt(manifest, 3)
    assert item["reason"] == "RAW_ASSET_CONFLICT" and item["structurally_valid"]
    assert item["asset"] is item["row_counts"] is None and not item["rows"]
    assert item["response"]["admitted_bytes"] == 0
