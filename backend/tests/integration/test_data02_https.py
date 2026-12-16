"""Socket-level TLS, evidence and crash exercises using artificial loopback data."""

import errno
import hashlib
import json
import os
import signal
import socket
import ssl
import subprocess
import sys
import threading
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path

import pytest

from backend.app.persistence.publication import (
    AcquisitionPublication,
    AcquisitionSlot,
    acquisition_record,
)
from scientific_core.acquisition._https_wire import HEADER_COUNT, HEADER_LIMIT
from scientific_core.acquisition._https_worker import _address, _arm_deadline, _context, _request
from scientific_core.acquisition.https_transport import LoopbackEndpoint, _loopback_exchange
from scientific_core.acquisition.journal import JournalError, inspect_journal
from scientific_core.acquisition.network_pilot import run_loopback_pilot, run_production_pilot
from scientific_core.acquisition.runner import _start_attempt
from scientific_core.acquisition.scope import DAYS, HOST, PILOT, REQUESTS
from scientific_core.acquisition.transport import SyntheticCredential

KEY = SyntheticCredential(b"SYNTHETIC_DATA02_TEST_FIXTURE")
AVAILABILITY = (
    "data_id,min_date,max_date\n"
    + "".join(f"{r.source},2024-01-01,2024-01-05\n" for r in REQUESTS[1:])
).encode()
HEADER = b"latitude,longitude,acq_date,satellite,version\n"
ROWS = {
    "MODIS_SP": b"28,75,2024-01-01,T,6.1\n28,75,2024-01-01,A,6.1\n",
    "VIIRS_SNPP_SP": b"28,75,2024-01-01,N,2.0\n",
    "VIIRS_NOAA20_SP": b"28,75,2024-01-01,N20,2.0\n",
    "VIIRS_NOAA21_SP": b"28,75,2024-01-01,N21,2.0\n",
}


@pytest.fixture(scope="module")
def certificates(tmp_path_factory):
    result = {}
    for name in ("localhost", "fixture.invalid"):
        root = tmp_path_factory.mktemp("data02-cert")
        cert, key = root / "cert.pem", root / "key.pem"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "2",
                "-subj",
                f"/CN={name}",
                "-addext",
                f"subjectAltName=DNS:{name}",
                "-out",
                str(cert),
                "-keyout",
                str(key),
            ],
            env={},
            check=True,
            capture_output=True,
            timeout=10,
        )
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        result[name] = (context, cert)
    return result


def reply(body, *, status=200, extra=b""):
    length = str(len(body)).encode("ascii")
    return (
        f"HTTP/1.1 {status} Fixture\r\n".encode()
        + b"Content-Type: text/csv\r\nContent-Length: "
        + length
        + b"\r\n"
        + extra
        + b"\r\n"
        + body
    )


def _response(target):
    route = target.decode("ascii")
    if "/data_availability/" in route:
        return reply(AVAILABILITY)
    source = route.split("/")[5]
    return reply(HEADER + ROWS[source])


class FixtureServer:
    def __init__(self, listener, context, handler):
        self.listener = listener
        self.context = context
        self.handler = handler
        self.requests = []
        self.disconnected = threading.Event()
        self.streaming = threading.Event()
        self.stop = threading.Event()
        self.error = None
        self.thread = threading.Thread(target=self.serve, daemon=True)

    def serve(self):
        while not self.stop.is_set():
            try:
                raw, _ = self.listener.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            try:
                with raw:
                    raw.settimeout(4)
                    with self.context.wrap_socket(raw, server_side=True) as tls:
                        with tls.makefile("rb") as stream:
                            request = stream.readline(8192)
                            if not request:
                                continue
                            target = request.split()[1]
                            headers = []
                            while line := stream.readline(8192):
                                if line == b"\r\n":
                                    break
                                headers.append(line)
                        self.requests.append((request, headers))
                        response = self.handler(self, tls, target)
                        if response is not None:
                            tls.sendall(response)
            except (ssl.SSLError, BrokenPipeError, ConnectionResetError):
                continue
            except Exception as exc:
                self.error = exc
                break


@contextmanager
def server(context, handler=lambda _server, _tls, target: _response(target)):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(0.05)
        fixture = FixtureServer(listener, context, handler)
        fixture.thread.start()
        try:
            yield fixture, listener.getsockname()[1]
        finally:
            fixture.stop.set()
            fixture.thread.join(timeout=5)
            assert not fixture.thread.is_alive()
            if fixture.error is not None:
                raise fixture.error


def directories(tmp_path):
    assets, journal = tmp_path.resolve() / "assets", tmp_path.resolve() / "journal"
    assets.mkdir(mode=0o700)
    journal.mkdir(mode=0o700)
    return assets, journal


def pilot(endpoint, paths, **kwargs):
    return run_loopback_pilot(endpoint, KEY, asset_dir=paths[0], journal_dir=paths[1], **kwargs)


def endpoint(certificates, port, *, trust="localhost", **kwargs):
    return LoopbackEndpoint(port, certificates[trust][1].read_text(), **kwargs)


def test_production_entry_is_gated_and_policy_is_fixed(monkeypatch):
    with pytest.raises(PermissionError, match="DATA-03"):
        run_production_pilot()

    def addresses(host, port, **_kwargs):
        assert (host, port) == (HOST, 443)
        return [(socket.AF_INET, 1, 6, "", ("127.0.0.1", 443))]

    monkeypatch.setattr(socket, "getaddrinfo", addresses)
    with pytest.raises(OSError, match="no eligible public"):
        _address(False, 443)
    assert _address(True, 8443)[1] == ("127.0.0.1", 8443)
    wire = _request(1, KEY.value, HOST, 443)
    assert wire.startswith(b"GET /api/data_availability/csv/")
    assert b"Host: " + HOST.encode() + b"\r\n" in wire
    assert b"Accept-Encoding: identity\r\n" in wire


def test_test_trust_is_separate_from_production(certificates, monkeypatch):
    called = []
    explicit_trust = []
    original = ssl.SSLContext.load_verify_locations

    def load_default(ctx, purpose):
        called.append((ctx, purpose))

    def load_fixture(ctx, *, cadata):
        explicit_trust.append((ctx, cadata))
        original(ctx, cadata=cadata)

    monkeypatch.setattr(ssl.SSLContext, "load_default_certs", load_default)
    monkeypatch.setattr(ssl.SSLContext, "load_verify_locations", load_fixture)
    certificate = certificates["localhost"][1].read_text()
    test_context = _context(certificate)
    production = _context(None)
    assert test_context is not production
    assert explicit_trust == [(test_context, certificate)]
    assert called == [(production, ssl.Purpose.SERVER_AUTH)]
    assert production.minimum_version == ssl.TLSVersion.TLSv1_2
    assert production.check_hostname and production.verify_mode == ssl.CERT_REQUIRED
    assert not production.hostname_checks_common_name


@pytest.mark.parametrize("failure", [None, 500, 401, 429])
def test_real_receipts_match_be01_and_no_replay(certificates, tmp_path, failure, monkeypatch):
    paths = directories(tmp_path)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("SSL_CERT_FILE", "/unknown-fixture-trust")

    def handle(_server, _tls, target):
        if failure == 401 and b"data_availability" in target:
            return reply(b"", status=401)
        if failure in {500, 429} and b"VIIRS_NOAA20_SP" in target:
            return reply(b"", status=failure)
        return _response(target)

    with server(certificates["localhost"][0], handle) as (fixture, port):
        local = endpoint(certificates, port)
        manifest = pilot(local, paths)
        with pytest.raises(JournalError, match="BATCH_ALREADY_RESERVED"):
            pilot(local, paths)
    assert len(fixture.requests) == {401: 1, 429: 4}.get(failure, 5)
    assert all(
        request.startswith(b"GET ")
        and b"Accept-Encoding: identity\r\n" in fields
        and b"Authorization:" not in b"".join(fields)
        for request, fields in fixture.requests
    )
    report = inspect_journal(paths[1])
    content = json.dumps(manifest).encode()
    assert report["manifest"] == json.loads(content)
    assert KEY.value not in (paths[1] / "acquisition-journal.json").read_bytes()
    assert manifest["data_origin"] == "SYNTHETIC"
    assert not manifest["live_authorized"]
    ref = {"ref": "manifest", "sha256": hashlib.sha256(content).hexdigest()}
    artifacts = {"manifest": content}
    exclusions = {}
    for receipt in manifest["receipts"]:
        asset = receipt["asset"]
        if asset is not None:
            data = (paths[0] / asset["locator"]).read_bytes()
            artifacts[asset["locator"]] = data
            assert hashlib.sha256(data).hexdigest() == asset["sha256"]
            assert data == (
                AVAILABILITY
                if not receipt["request"]["platforms"]
                else HEADER + ROWS[receipt["request"]["source"]]
            )
        for row in receipt["rows"]:
            if row["disposition"] == "ACCEPTED":
                exclusions[(asset["asset_id"], row["ordinal"])] = "SYNTHETIC_TEST_EXCLUDED"
    plan = tuple(
        AcquisitionSlot(
            r.number,
            r.source,
            r.platforms,
            tuple(d.isoformat() for d in DAYS) if r.platforms else (),
        )
        for r in PILOT.requests
    )
    handoff = AcquisitionPublication(ref, exclusions, plan, PILOT.box)
    bundle = {
        "data_origin": "SYNTHETIC",
        "raw_assets": [],
        "source_records": [],
        "products": [],
        "observations": [],
    }
    if failure == 401:
        assert report["slots"][0]["state"] == "REFUSED"
        with pytest.raises(ValueError, match="cannot publish"):
            acquisition_record(handoff, bundle, artifacts)
    else:
        expected = "PARTIAL_ACQUISITION" if failure else "COMPLETE_RESPONSE_SET"
        assert acquisition_record(handoff, bundle, artifacts)["acquisition_scope"] == expected
        assert len(exclusions) == {500: 4, 429: 3}.get(failure, 5)
        if failure == 429:
            assert report["slots"][3]["state"] == "REFUSED"
            assert manifest["receipts"][4]["reason"] == "BATCH_STOPPED_QUOTA"


@pytest.mark.parametrize(
    ("served", "trusted"),
    [
        ("localhost", "fixture.invalid"),
        ("fixture.invalid", "fixture.invalid"),
    ],
)
def test_certificate_chain_and_hostname_fail_closed(certificates, tmp_path, served, trusted):
    paths = directories(tmp_path)
    with server(certificates[served][0]) as (fixture, port):
        manifest = pilot(endpoint(certificates, port, trust=trusted), paths)
    receipt = manifest["receipts"][0]
    assert receipt["response"]["diagnostic"] == "TLS_FAILURE"
    assert receipt["reason"] == "TRANSPORT_FAILURE"
    assert not fixture.requests and not tuple(paths[0].iterdir())


@pytest.mark.parametrize(
    ("wire", "reason"),
    [
        (
            reply(b"", status=302, extra=b"Location: https://fixture.invalid/next\r\n"),
            "HTTP_FAILURE",
        ),
        (reply(b"", status=401, extra=b"Content-Length: bad\r\n"), "AUTHENTICATION_FAILURE"),
        (reply(b"", status=429, extra=b"Content-Encoding: gzip\r\n"), "QUOTA_FAILURE"),
        (reply(b"", extra=b"Content-Encoding: gzip\r\n"), "UNEXPECTED_CONTENT_ENCODING"),
        (reply(b"", extra=b"Transfer-Encoding: chunked\r\n"), "MALFORMED_RESPONSE"),
        (reply(b"", extra=b"Content-Length: 9\r\n"), "MALFORMED_RESPONSE"),
        (b"HTTP/1.1 200 OK\r\nContent-Type: text/csv\r\n\r\nsome", "MALFORMED_RESPONSE"),
        (b"HTTP/1.1 200 OK\r\nContent-Length: 900000\r\n\r\n", "OVERSIZED_RESPONSE"),
        (b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\nshort", "TRUNCATED_RESPONSE"),
        (reply(b"", extra=b"X-Large: " + b"a" * HEADER_LIMIT + b"\r\n"), "MALFORMED_RESPONSE"),
        (reply(b"", extra=b"X-Test: x\r\n" * HEADER_COUNT), "MALFORMED_RESPONSE"),
        (reply(KEY.value), "CREDENTIAL_EXPOSURE"),
        (reply(AVAILABILITY, extra=b"Set-Cookie: test=utf-8\r\n"), "VALIDATED_AVAILABILITY"),
        (
            b"HTTP/1.1 200 OK\r\nContent-Type: TEXT/CSV; charset=UTF-8\r\n"
            b"Content-Length: 0\r\nSet-Cookie: test=utf-8\r\n\r\n",
            "CREDENTIAL_EXPOSURE",
        ),
    ],
)
def test_admission_over_tls(certificates, tmp_path, wire, reason):
    paths = directories(tmp_path)

    def handle(_server, _tls, target):
        return wire if b"data_availability" in target else _response(target)

    with server(certificates["localhost"][0], handle) as (fixture, port):
        manifest = pilot(endpoint(certificates, port), paths)
    actual = manifest["receipts"][0]
    assert actual["reason"] == reason
    if reason != "VALIDATED_AVAILABILITY":
        assert len(fixture.requests) == 1
        assert all(row["disposition"] == "UNATTEMPTED" for row in manifest["receipts"][1:])
        assert not tuple(paths[0].iterdir())
    if reason == "CREDENTIAL_EXPOSURE":
        assert actual["response"]["status"] is None
    assert KEY.value not in (paths[1] / "acquisition-journal.json").read_bytes()


@pytest.mark.parametrize(
    ("body", "cap", "expected"),
    [
        (b"4\r\nabcd\r\n0\r\n\r\n", 4, "ADMITTED"),
        (b"5\r\nabcde\r\n0\r\n\r\n", 4, "OVERSIZED_RESPONSE"),
        (b"4\r\nabcd\r\n0\r\nX: y\r\n\r\n", 4, "MALFORMED_RESPONSE"),
        (b"4\r\nabc", 4, "TRUNCATED_RESPONSE"),
    ],
)
def test_chunk_framing_and_exact_body_ceiling(certificates, body, cap, expected):
    wire = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nContent-Type: text/csv\r\n\r\n" + body
    with server(certificates["localhost"][0], lambda *_: wire) as (_, port):
        local = endpoint(certificates, port)
        with ExitStack() as stack:
            receipt, admitted = _start_attempt(
                REQUESTS[0],
                lambda deadline: stack.enter_context(
                    _loopback_exchange(local, REQUESTS[0], KEY, deadline, threading.Event())
                ),
                KEY,
                time.monotonic,
                2,
                cap,
            )
    assert ("ADMITTED" if admitted else receipt.reason) == expected
    if admitted:
        assert admitted.data == b"abcd"
        assert admitted.identity == "asset:" + hashlib.sha256(b"abcd").hexdigest()
    if expected == "OVERSIZED_RESPONSE":
        assert receipt.response.received_bytes == receipt.response.rejected_bytes == 5


@pytest.mark.parametrize(
    "stage", ["resolution", "connect", "headers", "body", "refusal-headers", "cancel"]
)
def test_deadline_and_explicit_cancellation_end_underlying_work(certificates, tmp_path, stage):
    paths = directories(tmp_path)
    cancelled = threading.Event()

    def handle(fixture, tls, _target):
        if stage in {"body", "cancel"}:
            tls.sendall(
                b"HTTP/1.1 200 OK\r\nContent-Length: 50\r\nContent-Type: text/csv\r\n\r\nabc"
            )
        elif stage == "refusal-headers":
            tls.sendall(b"HTTP/1.1 429 Fixture\r\nX-Stalled:")
        fixture.streaming.set()
        if stage == "cancel":
            cancelled.set()
        try:
            assert tls.recv(1) == b""
        except (ssl.SSLError, ConnectionResetError):
            pass
        fixture.disconnected.set()

    with server(certificates["localhost"][0], handle) as (fixture, port):
        begin = time.monotonic()
        manifest = pilot(
            endpoint(
                certificates, port, stall=stage if stage in {"resolution", "connect"} else None
            ),
            paths,
            request_seconds=0.8,
            cancel=cancelled,
        )
        assert time.monotonic() - begin < 2.0
        if stage not in {"resolution", "connect"}:
            assert fixture.disconnected.wait(1)
        else:
            assert not fixture.requests
    receipt = manifest["receipts"][0]
    if stage == "cancel":
        assert receipt["reason"] == "CANCELLED"
        assert inspect_journal(paths[1])["slots"][0]["state"] == "INTERRUPTED"
    elif stage == "refusal-headers":
        assert receipt["reason"] == "QUOTA_FAILURE"
    else:
        assert receipt["response"]["diagnostic"] == "DEADLINE_EXCEEDED"
    assert all(r["disposition"] == "UNATTEMPTED" for r in manifest["receipts"][1:])
    assert not tuple(paths[0].iterdir())


def test_tls_handshake_deadline_closes_socket(certificates, tmp_path):
    paths = directories(tmp_path)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(3)
        disconnected = threading.Event()

        def hold_tls():
            with listener.accept()[0] as connection:
                connection.settimeout(3)
                while connection.recv(8192):
                    pass
                disconnected.set()

        thread = threading.Thread(target=hold_tls, daemon=True)
        thread.start()
        port = listener.getsockname()[1]
        manifest = pilot(endpoint(certificates, port), paths, request_seconds=0.8)
        assert disconnected.wait(2)
        thread.join(timeout=1)
    assert manifest["receipts"][0]["response"]["diagnostic"] == "DEADLINE_EXCEEDED"
    assert manifest["request_counts"]["unattempted"] == 4
    assert not tuple(paths[0].iterdir())


def test_incomplete_header_block_cannot_publish_partial_normalized_fields(certificates, tmp_path):
    paths = directories(tmp_path)
    wire = b"HTTP/1.1 200 OK\r\nContent-Type: TEXT/CSV; charset=UTF-8\r\nheader lacks delimiter\r\n"
    with server(certificates["localhost"][0], lambda *_: wire) as (_, port):
        manifest = pilot(endpoint(certificates, port), paths)
    receipt = manifest["receipts"][0]
    assert receipt["reason"] == "MALFORMED_RESPONSE"
    assert receipt["response"]["status"] is None
    assert receipt["response"]["charset"] is None
    assert not tuple(paths[0].iterdir())


def test_batch_deadline_before_dispatch(certificates, tmp_path):
    paths = directories(tmp_path)
    with server(certificates["localhost"][0]) as (fixture, port):
        manifest = pilot(endpoint(certificates, port), paths, batch_seconds=0.000001)
    assert not fixture.requests
    assert {r["reason"] for r in manifest["receipts"]} == {"BATCH_STOPPED_DEADLINE"}


_CRASH = """
import os, sys
from pathlib import Path
from scientific_core.acquisition.https_transport import LoopbackEndpoint
from scientific_core.acquisition.journal import _Journal
from scientific_core.acquisition.network_pilot import run_loopback_pilot
from scientific_core.acquisition.storage import SyntheticAssetStore
from scientific_core.acquisition.transport import SyntheticCredential
mode, port, cert, raw, journal = sys.argv[1:]
old_save = _Journal.save
old_retain = SyntheticAssetStore.retain
def save(self):
    old_save(self)
    if mode == 'reserved' and self._state['slots'][0]['state'] == 'RESERVED':
        os._exit(75)
def retain(self, body):
    result = old_retain(self, body)
    if mode == 'publication':
        os._exit(75)
    return result
_Journal.save = save
SyntheticAssetStore.retain = retain
run_loopback_pilot(
    LoopbackEndpoint(int(port), Path(cert).read_text()),
    SyntheticCredential(b'SYNTHETIC_DATA02_CRASH_FIXTURE'),
    asset_dir=Path(raw), journal_dir=Path(journal), request_seconds=1.5,
)
"""


@pytest.mark.parametrize("phase", ["reserved", "streaming", "publication"])
def test_process_death_never_reclaims_request_slot(certificates, tmp_path, phase):
    paths = directories(tmp_path)

    def handle(fixture, tls, target):
        if phase != "streaming":
            return _response(target)
        tls.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 99\r\nContent-Type: text/csv\r\n\r\nabc")
        fixture.streaming.set()
        try:
            assert tls.recv(1) == b""
        except (ssl.SSLError, ConnectionResetError):
            pass
        fixture.disconnected.set()

    with server(certificates["localhost"][0], handle) as (fixture, port):
        with subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                _CRASH,
                phase,
                str(port),
                str(certificates["localhost"][1]),
                *(str(p) for p in paths),
            ],
            env={},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as proc:
            if phase == "streaming":
                assert fixture.streaming.wait(3)
                proc.kill()
                assert fixture.disconnected.wait(3)
            code = proc.wait(timeout=5)
            assert code < 0 if phase == "streaming" else code == 75
        report = inspect_journal(paths[1])
        assert report["batch_state"] == "INTERRUPTED"
        assert report["slots"][0]["state"] == ("RESERVED" if phase == "reserved" else "UNCERTAIN")
        assert report["slots"][1]["state"] == "PLANNED"
        assert "manifest" not in report
        with pytest.raises(JournalError, match="BATCH_ALREADY_RESERVED"):
            pilot(endpoint(certificates, port), paths)
    assert len(fixture.requests) == (0 if phase == "reserved" else 1)
    assert len(tuple(paths[0].glob("*.csv"))) == (1 if phase == "publication" else 0)


def _abort_tls(tls):
    """Close the controlled peer without a TLS close notification."""
    with socket.socket(fileno=tls.detach()) as raw:
        raw.shutdown(socket.SHUT_RDWR)


_REFUSAL_CASES = [
    (401, "AUTHENTICATION_FAILURE", "BATCH_STOPPED_AUTHENTICATION"),
    (403, "AUTH_OR_QUOTA_UNRESOLVED", "BATCH_STOPPED_AUTH_OR_QUOTA_UNRESOLVED"),
    (429, "QUOTA_FAILURE", "BATCH_STOPPED_QUOTA"),
]


@pytest.mark.parametrize(("status", "refusal", "stop"), _REFUSAL_CASES)
@pytest.mark.parametrize("ending", ["complete", "interrupted", "partial-fields", "reflected"])
def test_recognized_refusal_outlives_tls_header_failure(
    certificates, tmp_path, status, refusal, stop, ending
):
    paths = directories(tmp_path)

    def handle(_fixture, tls, target):
        if b"VIIRS_SNPP_SP" not in target:
            return _response(target)
        if ending == "complete":
            return reply(b"", status=status)
        line = f"HTTP/1.1 {status} Fixture\r\n".encode()
        if ending == "partial-fields":
            line += b"Content-Type: text/csv; charset=UTF-8\r\nRetry-After: 42\r\n"
        if ending == "reflected":
            line += b"Content-Type: TEXT/CSV; charset=UTF-8\r\nSet-Cookie: demo=utf-8\r\n"
        tls.sendall(line + b"X-Interrupted:")
        _abort_tls(tls)
        return None

    with server(certificates["localhost"][0], handle) as (fixture, port):
        manifest = pilot(endpoint(certificates, port), paths)
    slots = [
        next(
            r.number
            for r in REQUESTS
            if r.source.encode() + b"/" in request
            or (r.number == 1 and b"/data_availability/" in request)
        )
        for request, _ in fixture.requests
    ]
    assert slots == [1, 2, 3]
    control, modis, failed, *remaining = manifest["receipts"]
    assert control["disposition"] == modis["disposition"] == "SUCCEEDED"
    assert (paths[0] / modis["asset"]["locator"]).read_bytes() == HEADER + ROWS["MODIS_SP"]
    assert modis["asset"]["sha256"] == hashlib.sha256(HEADER + ROWS["MODIS_SP"]).hexdigest()
    assert len(tuple(paths[0].iterdir())) == 2
    assert failed["disposition"] == "FAILED"
    assert failed["asset"] is None
    assert failed["response"]["status"] == (status if ending == "complete" else None)
    assert failed["response"]["charset"] is None
    assert failed["response"]["retry_after_seconds"] is None
    if ending == "reflected":
        assert failed["reason"] == "CREDENTIAL_EXPOSURE"
        assert failed["response"]["diagnostic"] == refusal
        stop = "BATCH_STOPPED_CREDENTIAL_EXPOSURE"
        assert b"demo=utf-8" not in (paths[1] / "acquisition-journal.json").read_bytes()
    else:
        assert failed["reason"] == refusal
        assert failed["response"]["diagnostic"] == (
            None if ending == "complete" else "TRUNCATED_RESPONSE"
        )
    assert [(r["disposition"], r["reason"]) for r in remaining] == [("UNATTEMPTED", stop)] * 2
    assert inspect_journal(paths[1])["slots"][2]["state"] == "REFUSED"
    assert manifest["acquisition_scope"] == "PARTIAL_ACQUISITION"


@pytest.mark.parametrize(
    ("wire", "reason"),
    [
        (b"HTTP/1.1 429x Fixture\r\n", "MALFORMED_RESPONSE"),
        (b"HTTP/1.1 401", "TRUNCATED_RESPONSE"),
        (b"HTTP/1.1 200 Fixture\r\nContent-Type: text/csv\r\nX-Interrupted:", "TRUNCATED_RESPONSE"),
        (
            b"HTTP/1.1 200 Fixture\r\nContent-Type: text/csv\r\nContent-Length: 99\r\n\r\nshort",
            "TRUNCATED_RESPONSE",
        ),
    ],
)
def test_interrupted_or_invalid_status_is_not_a_refusal(certificates, tmp_path, wire, reason):
    paths = directories(tmp_path)

    def handle(_fixture, tls, target):
        if b"VIIRS_SNPP_SP" not in target:
            return _response(target)
        tls.sendall(wire)
        _abort_tls(tls)
        return None

    with server(certificates["localhost"][0], handle) as (fixture, port):
        manifest = pilot(endpoint(certificates, port), paths)
    assert len(fixture.requests) == 5
    failed = manifest["receipts"][2]
    assert failed["reason"] == reason
    assert failed["asset"] is None
    assert all(r["disposition"] == "SUCCEEDED" for r in manifest["receipts"][3:])
    assert manifest["acquisition_scope"] == "PARTIAL_ACQUISITION"


_ORPHAN_RUNNER = """
import signal
import subprocess
import sys
from pathlib import Path
from scientific_core.acquisition.https_transport import LoopbackEndpoint
from scientific_core.acquisition.network_pilot import run_loopback_pilot
from scientific_core.acquisition.transport import SyntheticCredential
phase, mask, port, cert, raw, journal, witness = sys.argv[1:]
if mask == 'blocked':
    signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGALRM})
popen = subprocess.Popen
def observe(args, **kwargs):
    child = popen(args, **kwargs)
    Path(witness).write_text(f'{child.pid} {args[-1]}')
    return child
subprocess.Popen = observe
run_loopback_pilot(
    LoopbackEndpoint(int(port), Path(cert).read_text(),
                     phase if phase in {'resolution', 'connect'} else None),
    SyntheticCredential(b'SYNTHETIC_DATA02_ORPHAN_FIXTURE'),
    asset_dir=Path(raw), journal_dir=Path(journal), request_seconds=1.5,
)
"""


def _worker_running(pid):
    if sys.platform == "linux":
        try:
            status = Path(f"/proc/{pid}/stat").read_text()
        except (FileNotFoundError, ProcessLookupError):
            return False
        # An orphan may be a zombie briefly under the container's PID 1.
        return status.rsplit(")", 1)[1].split()[0] != "Z"
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


@pytest.mark.parametrize(
    ("proc_stat", "read_error", "expected"),
    [
        pytest.param("123 (https) worker) R 1", None, True, id="running"),
        pytest.param("123 (https) worker) Z 1", None, False, id="zombie"),
        pytest.param(None, FileNotFoundError(errno.ENOENT, "No such file"), False, id="missing"),
        pytest.param(None, ProcessLookupError(errno.ESRCH, "No such process"), False, id="esrch"),
        pytest.param(
            None, PermissionError(errno.EACCES, "Permission denied"), None, id="permission"
        ),
    ],
)
def test_worker_running_linux_procfs(monkeypatch, proc_stat, read_error, expected):
    def read_stat(path):
        assert path == Path("/proc/123/stat")
        if read_error is not None:
            raise read_error
        return proc_stat

    with monkeypatch.context() as patch:
        patch.setattr(sys, "platform", "linux")
        patch.setattr(Path, "read_text", read_stat)
        if expected is None:
            with pytest.raises(PermissionError) as caught:
                _worker_running(123)
            assert caught.value is read_error
        else:
            assert _worker_running(123) is expected


def _wait_until(predicate, limit):
    while not predicate():
        if time.monotonic() >= limit:
            return False
        time.sleep(0.01)
    return True


@pytest.mark.parametrize(
    ("phase", "mask"),
    [
        ("resolution", "blocked"),
        ("connect", "blocked"),
        ("tls", "blocked"),
        ("headers", "ordinary"),
        ("headers", "blocked"),
        ("body", "blocked"),
    ],
)
def test_orphan_worker_expires_under_inherited_signal_mask(certificates, tmp_path, phase, mask):
    paths = directories(tmp_path)
    witness = tmp_path / "worker"
    ready = threading.Event()
    closed = threading.Event()

    def handle(_fixture, tls, _target):
        if phase == "headers":
            tls.sendall(b"HTTP/1.1 200 Fixture\r\nX-Slow: ")
        else:
            tls.sendall(b"HTTP/1.1 200 Fixture\r\nContent-Length: 50\r\n\r\n")
        ready.set()
        try:
            if phase == "headers":
                # Fresh bytes keep individual reads alive. Only the absolute
                # deadline can stop this header read after the runner dies.
                for _ in range(60):
                    time.sleep(0.05)
                    tls.sendall(b"x")
            else:
                assert tls.recv(1) == b""
        except (ssl.SSLError, BrokenPipeError, ConnectionResetError):
            pass
        else:
            if phase == "headers":
                return
        closed.set()

    @contextmanager
    def fixture_port():
        if phase != "tls":
            with server(certificates["localhost"][0], handle) as (_, port):
                yield port
            return
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(4)

            def wait_for_tls():
                with listener.accept()[0] as peer:
                    peer.settimeout(4)
                    while data := peer.recv(4096):
                        if data:
                            ready.set()
                    closed.set()

            thread = threading.Thread(target=wait_for_tls, daemon=True)
            thread.start()
            try:
                yield listener.getsockname()[1]
            finally:
                thread.join(timeout=5)
                assert not thread.is_alive()

    pid = None
    try:
        with fixture_port() as port:
            with subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-c",
                    _ORPHAN_RUNNER,
                    phase,
                    mask,
                    str(port),
                    str(certificates["localhost"][1]),
                    *(str(p) for p in paths),
                    str(witness),
                ],
                env={},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ) as runner:
                try:
                    assert _wait_until(
                        lambda: witness.exists() and witness.stat().st_size > 0,
                        time.monotonic() + 3,
                    )
                    pid_text, deadline_text = witness.read_text().split()
                    pid, deadline = int(pid_text), float(deadline_text)
                    if phase in {"resolution", "connect"}:
                        # Let the child enter the configured artificial delay.
                        time.sleep(0.25)
                        assert _worker_running(pid)
                    else:
                        assert ready.wait(1)
                    assert time.monotonic() < deadline
                finally:
                    runner.kill()
                    runner.wait(timeout=3)
            tolerance = deadline + 0.65 - time.monotonic()
            if phase not in {"resolution", "connect"}:
                assert closed.wait(max(0, tolerance))
            assert _wait_until(lambda: not _worker_running(pid), deadline + 0.65)
    finally:
        if pid is not None and _worker_running(pid):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    report = inspect_journal(paths[1])
    assert report["slots"][0]["state"] == "UNCERTAIN"
    assert "manifest" not in report
    assert not tuple(paths[0].iterdir())


def test_deadline_setup_rejects_an_unavailable_signal_mask(monkeypatch):
    monkeypatch.setattr(signal, "signal", lambda *_: None)
    monkeypatch.setattr(signal, "setitimer", lambda *_: None)
    monkeypatch.setattr(signal, "pthread_sigmask", lambda *_: {signal.SIGALRM})
    with pytest.raises(OSError, match="deadline signal is blocked"):
        _arm_deadline(time.monotonic() + 1)
