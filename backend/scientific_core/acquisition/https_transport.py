"""Supervise one killable HTTPS worker per durably reserved request."""

import json
import socket
import ssl
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from threading import Event

from ._https_wire import READ_LIMIT, Channel, remaining
from .scope import REQUESTS, Request
from .transport import (
    Cancelled,
    IncompleteBody,
    Response,
    ProductionCredential,
    ResponseFailure,
    SyntheticCredential,
)


@dataclass(frozen=True)
class LoopbackEndpoint:
    """Test trust only. The worker pins the socket to 127.0.0.1 and SNI to localhost."""

    port: int
    certificate: str = field(repr=False)
    stall: str | None = None

    def __post_init__(self) -> None:
        if (
            type(self.port) is not int
            or not 1 <= self.port <= 65535
            or type(self.certificate) is not str
            or not 1 <= len(self.certificate) <= 16384
            or self.stall not in (None, "resolution", "connect")
        ):
            raise ValueError("Invalid loopback fixture configuration.")


def _worker_error(kind: bytes, payload: bytes) -> None:
    if kind != b"E":
        return
    if payload == b"authorization":
        raise ResponseFailure("AUTHORIZATION_FAILURE")
    if payload == b"tls":
        raise ssl.SSLError("TLS_FAILURE")
    if payload == b"deadline":
        raise TimeoutError
    if payload == b"incomplete":
        raise IncompleteBody
    if payload == b"malformed":
        raise ResponseFailure("MALFORMED_RESPONSE")
    raise OSError("TRANSPORT_FAILURE")


class _ParentChannel(Channel):
    def __init__(self, sock: socket.socket, deadline: float, cancel: Event) -> None:
        super().__init__(sock, deadline)
        self.cancel = cancel

    def _write(self, data: bytes) -> None:
        pending = memoryview(data)
        while pending:
            if self.cancel.is_set():
                raise Cancelled
            self.sock.settimeout(min(remaining(self.deadline), 0.025))
            try:
                count = self.sock.send(pending)
            except TimeoutError:
                continue
            if not count:
                raise EOFError
            pending = pending[count:]

    def _read(self, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            if self.cancel.is_set():
                raise Cancelled
            self.sock.settimeout(min(remaining(self.deadline), 0.025))
            try:
                chunk = self.sock.recv(size - len(data))
            except TimeoutError:
                continue
            if not chunk:
                remaining(self.deadline)
                raise EOFError
            data.extend(chunk)
        return bytes(data)


@contextmanager
def _exchange(
    config: dict,
    request: Request,
    credential: SyntheticCredential | ProductionCredential,
    deadline: float,
    cancel: Event,
) -> Iterator[Response]:
    if request not in REQUESTS:
        raise PermissionError("Request is outside the approved HTTPS scope.")
    if cancel.is_set():
        raise Cancelled
    remaining(deadline)
    status = None
    parent, child = socket.socketpair()
    with parent, child:
        worker = subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-B",
                "-m",
                "scientific_core.acquisition._https_worker",
                str(child.fileno()),
                str(deadline),
            ],
            env={},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            pass_fds=(child.fileno(),),
        )
        child.close()
        try:
            channel = _ParentChannel(parent, deadline, cancel)
            channel.json(b"C", {**config, "slot": request.number})
            channel.send(b"K", credential.value)
            fields = ()
            header_failure = None
            try:
                kind, payload = channel.read(32)
                _worker_error(kind, payload)
                if kind != b"S":
                    raise OSError("TRANSPORT_FAILURE")
                decoded_status = json.loads(payload)
                if type(decoded_status) is not int or not 200 <= decoded_status <= 599:
                    raise ValueError("Invalid worker status.")
                status = decoded_status
                kind, payload = channel.read()
                _worker_error(kind, payload)
                if kind != b"H":
                    raise OSError("TRANSPORT_FAILURE")
                wire_fields, failure_tag = json.loads(payload)
                fields = tuple(tuple(pair) for pair in wire_fields)
                if failure_tag is not None:
                    _worker_error(b"E", failure_tag.encode("ascii"))
            except (
                OSError,
                ValueError,
                EOFError,
                Cancelled,
                IncompleteBody,
                ResponseFailure,
            ) as error:
                if status is None:
                    raise
                # Keep the status and any complete wire fields together for
                # the common refusal and credential-containment checks.
                header_failure = error

            def read(size: int, absolute: float) -> bytes:
                if absolute != deadline or not 1 <= size <= READ_LIMIT:
                    raise ValueError("Invalid body read.")
                if cancel.is_set():
                    raise Cancelled
                channel.send(b"R", size.to_bytes(4, "big"))
                kind, payload = channel.read(READ_LIMIT)
                _worker_error(kind, payload)
                if kind != b"B" or len(payload) > size:
                    raise OSError("TRANSPORT_FAILURE")
                return payload

            yield Response(
                status,
                fields,
                read,
                headers_complete=header_failure is None,
                header_failure=header_failure,
            )
        finally:
            # The caller may refuse the response without reading any body.
            # Closing the IPC alone cannot cancel blocked DNS or TLS operations.
            worker.kill()
            worker.wait()


@contextmanager
def _loopback_exchange(
    endpoint: LoopbackEndpoint,
    request: Request,
    credential: SyntheticCredential,
    deadline: float,
    cancel: Event,
) -> Iterator[Response]:
    if type(endpoint) is not LoopbackEndpoint or type(credential) is not SyntheticCredential:
        raise PermissionError("Only explicit synthetic loopback fixtures are supported.")
    with _exchange(
        {"mode": "loopback", **asdict(endpoint)}, request, credential, deadline, cancel
    ) as response:
        yield response


@contextmanager
def _production_exchange(
    grant_id: str,
    grant_sha256: str,
    run_id: str,
    request: Request,
    credential: ProductionCredential,
    deadline: float,
    cancel: Event,
) -> Iterator[Response]:
    if type(credential) is not ProductionCredential:
        raise PermissionError("Production credential required.")
    with _exchange(
        {
            "mode": "production",
            "grant_id": grant_id,
            "grant_sha256": grant_sha256,
            "run_id": run_id,
        },
        request,
        credential,
        deadline,
        cancel,
    ) as response:
        yield response
