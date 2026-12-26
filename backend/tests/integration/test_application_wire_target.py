"""Regression cases for literal HTTP/1.1 request targets through Uvicorn and h11."""

import asyncio
import json
import socket
from http.client import HTTPResponse
from uuid import UUID

import pytest
from uvicorn import Config
from uvicorn.protocols.http.h11_impl import H11Protocol
from uvicorn.server import ServerState

from backend.app.api.application import create_app
from backend.app.api.uvicorn_protocol import WireTargetHTTPProtocol

pytestmark = pytest.mark.integration

ORIGIN = b"http://127.0.0.1:5173"
ROUTES = {
    "registered": (b"GET", b"/api/v1/datasets/dataset:", 400, "INVALID_REQUEST"),
    "unmatched": (b"GET", b"/unmatched/", 404, "NOT_FOUND"),
    "preflight": (b"OPTIONS", b"/api/v1/runs/", 200, None),
}
FORMS = ("path", "bare-question", "query", "encoded-path", "encoded-query")


def target_for(prefix, form, length):
    if form.endswith("query"):
        prefix += b"?padding="
    trailer = b"?" if form == "bare-question" else b""
    padding = length - len(prefix) - len(trailer)
    if form.startswith("encoded-"):
        triplets, remainder = divmod(padding, 3)
        fill = b"%78" * triplets + b"x" * remainder
    else:
        fill = b"x" * padding
    target = prefix + fill + trailer
    assert len(target) == length
    return target


def request_bytes(method, target, host=b"127.0.0.1", connection=b"close"):
    return b"".join(
        (
            method + b" " + target + b" HTTP/1.1\r\n",
            b"Host: " + host + b"\r\n",
            b"Origin: " + ORIGIN + b"\r\n",
            b"Access-Control-Request-Method: POST\r\n",
            b"Access-Control-Request-Headers: Content-Type,Idempotency-Key\r\n",
            b"Connection: " + connection + b"\r\n",
            b"X-Request-ID: caller-id\r\n",
            b"Sanyam-Wire-Target-Length: 1\r\n\r\n",
        )
    )


def exchange(client, request):
    client.sendall(request)
    with HTTPResponse(client) as response:
        response.begin()
        return response.status, response.headers, response.read()


def check_response(response, status, code, *, cors):
    actual_status, headers, body = response
    assert actual_status == status
    assert headers.get("Access-Control-Allow-Origin") == (ORIGIN.decode("ascii") if cors else None)
    if code is None:
        assert headers.get_content_type() == "text/plain"
        assert body == b"OK"
        assert headers["Access-Control-Allow-Methods"] == "GET, POST"
        assert "Idempotency-Key" in headers["Access-Control-Allow-Headers"]
        return
    assert headers.get_content_type() == "application/json"
    assert headers["Cache-Control"] == "no-store"
    problem = json.loads(body)
    assert set(problem) == {"code", "message", "status", "request_id", "issues"}
    assert problem["status"] == status
    assert problem["code"] == code
    assert UUID(problem["request_id"]).version == 4
    if code == "REQUEST_TOO_LARGE":
        assert problem["message"] == "Request target exceeds 8 KiB."
    return problem


@pytest.fixture(scope="module")
def app():
    return create_app()


def through_server_protocol(
    app, request, read=exchange, protocol=WireTargetHTTPProtocol, *, timeout=5
):
    async def run():
        config = Config(
            app, http=protocol, ws="none", log_config=None, access_log=False, proxy_headers=False
        )
        config.load()
        loop = asyncio.get_running_loop()
        # Anonymous connected sockets keep the hosted test independent of network access.
        client, server = socket.socketpair()
        with client, server:
            client.settimeout(timeout)
            transport, _ = await loop.connect_accepted_socket(
                lambda: config.http_protocol_class(config, ServerState(), {}), server
            )
            try:
                return await asyncio.to_thread(read, client, request)
            finally:
                transport.close()

    return asyncio.run(run())


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("length", (8191, 8192, 8193))
def test_wire_request_target_boundary(app, route, form, length):
    method, prefix, status, code = ROUTES[route]
    target = target_for(prefix, form, length)
    response = through_server_protocol(app, request_bytes(method, target))
    if length > 8192:
        check_response(response, 413, "REQUEST_TOO_LARGE", cors=False)
    else:
        check_response(response, status, code, cors=True)


@pytest.mark.parametrize("route", ROUTES)
def test_host_rejection_precedes_wire_length(app, route):
    method, prefix, _, _ = ROUTES[route]
    target = target_for(prefix, "bare-question", 8193)
    response = through_server_protocol(app, request_bytes(method, target, host=b"outside.invalid"))
    problem = check_response(response, 400, "INVALID_REQUEST", cors=False)
    assert problem["message"] == "Invalid Host header."


def test_stock_protocol_without_trusted_wire_length_fails_closed(app):
    response = through_server_protocol(app, request_bytes(b"GET", b"/health"), protocol=H11Protocol)
    check_response(response, 503, "TEMPORARY_LIMITATION", cors=False)


def test_pipelined_requests_use_their_own_target_lengths(app):
    def read_pipeline(client, request):
        client.sendall(request)
        with client.makefile("rb") as stream:
            return stream.read()

    requests = request_bytes(
        b"GET", target_for(b"/unmatched/", "bare-question", 8193), connection=b"keep-alive"
    ) + request_bytes(b"GET", b"/health")
    responses = through_server_protocol(app, requests, read_pipeline)
    assert responses.startswith(b"HTTP/1.1 413 ")
    assert responses.count(b"HTTP/1.1 ") == 2
    assert b"HTTP/1.1 200 " in responses
