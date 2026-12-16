"""One POSIX child owns DNS, one socket and one TLS HTTP exchange."""

import hmac
import ipaddress
import json
import re
import signal
import socket
import ssl
import sys
import time

from ._https_wire import READ_LIMIT, Body, Channel, failure_tag, headers, remaining, status_code
from .scope import HOST, PILOT, REQUESTS
from .transport import ProductionCredential

_KEY_SEGMENT = re.compile(rb"[A-Za-z0-9_-]{16,128}")
_LOOPBACK = "127.0.0.1"
_TEST_HOST = "localhost"


def _address(loopback: bool, port: int) -> tuple[int, tuple]:
    if loopback:
        return socket.AF_INET, (_LOOPBACK, port)
    addresses = socket.getaddrinfo(HOST, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    for family, _, _, _, address in addresses:
        if (
            family in (socket.AF_INET, socket.AF_INET6)
            and ipaddress.ip_address(address[0]).is_global
        ):
            return family, address
    raise OSError("The resolver supplied no eligible public address.")


def _context(certificate: str | None) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.hostname_checks_common_name = False
    if certificate is not None:
        context.load_verify_locations(cadata=certificate)
    else:
        context.load_default_certs(ssl.Purpose.SERVER_AUTH)
    return context


def _request(slot: int, token: bytes, host: str, port: int) -> bytes:
    route = REQUESTS[slot - 1].route_template.encode("ascii").replace(b"{MAP_KEY}", token)
    authority = host if port == 443 else f"{host}:{port}"
    return (
        b"GET "
        + route
        + b" HTTP/1.1\r\nHost: "
        + authority.encode("ascii")
        + b"\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n"
    )


def _exchange(channel: Channel, config: dict, token: bytes) -> None:
    mode = config.get("mode")
    slot = config.get("slot")
    if type(slot) is not int or not 1 <= slot <= len(REQUESTS) or not _KEY_SEGMENT.fullmatch(token):
        raise ValueError("Invalid request parameters.")
    loopback = mode == "loopback"
    if loopback:
        port, certificate = config.get("port"), config.get("certificate")
        if (
            type(port) is not int
            or not 1 <= port <= 65535
            or not isinstance(certificate, str)
            or not 1 <= len(certificate) <= 16384
        ):
            raise ValueError("Invalid loopback configuration.")
        host = _TEST_HOST
        # Deliberate worker stalls are available exclusively on the local TCP path.
        if config.get("stall") == "resolution":
            time.sleep(120)
    elif mode == "production" and set(config) == {
        "mode",
        "slot",
        "grant_id",
        "grant_sha256",
        "run_id",
    }:
        from .authorization import AuthorizationError, production_authority

        authority = production_authority()
        grant = authority.load(config["grant_id"])
        if (
            grant.evidence["mode"] != "PRODUCTION"
            or grant.evidence["grant_sha256"] != config["grant_sha256"]
        ):
            raise AuthorizationError("GRANT_CHANGED")
        if remaining(channel.deadline) > PILOT.deadline_seconds:
            raise AuthorizationError("REQUEST_DEADLINE_EXCEEDS_SCOPE")
        certificate = authority.validate_environment(grant)
        if certificate is None:
            raise AuthorizationError("DEPLOYMENT_PREREQUISITES_MISSING")
        channel.deadline = authority.claim_worker_slot(
            grant, config["run_id"], slot, channel.deadline
        )
        channel.deadline = min(
            channel.deadline, time.monotonic() + (grant.expires_at - time.time())
        )
        _arm_deadline(channel.deadline)
        approved_token = ProductionCredential(authority.credential(grant)).value
        if not hmac.compare_digest(token, approved_token):
            raise AuthorizationError("CREDENTIAL_CHANNEL_MISMATCH")
        port, host = 443, HOST
    else:
        raise ValueError("Invalid endpoint configuration.")
    context = _context(certificate)
    family, address = _address(loopback, port)
    with socket.socket(family, socket.SOCK_STREAM, socket.IPPROTO_TCP) as raw:
        if loopback and config.get("stall") == "connect":
            time.sleep(120)
        if not loopback:
            authority.recheck(grant)
        raw.settimeout(remaining(channel.deadline))
        raw.connect(address)
        with context.wrap_socket(raw, server_hostname=host, suppress_ragged_eofs=False) as tls:
            if not loopback:
                authority.recheck(grant)
            tls.settimeout(remaining(channel.deadline))
            tls.sendall(_request(slot, token, host, port))
            with tls.makefile("rb") as stream:
                status = status_code(stream)
                channel.json(b"S", status)
                fields, header_failure = headers(stream)
                channel.json(b"H", [fields, header_failure])
                if header_failure is not None:
                    return
                body = None
                while True:
                    kind, payload = channel.read(4)
                    size = int.from_bytes(payload, "big")
                    if kind != b"R" or len(payload) != 4 or not 1 <= size <= READ_LIMIT:
                        raise ValueError("Invalid body read.")
                    if body is None:
                        body = Body(stream, fields)
                    chunk = body.read(size)
                    channel.send(b"B", chunk)
                    if not chunk:
                        return


def _arm_deadline(deadline: float) -> None:
    # A blocked signal mask survives exec. Install the handler and timer
    # before unblocking ALRM so setup cannot leave transport unprotected.
    alarm = {signal.SIGALRM}
    signal.pthread_sigmask(signal.SIG_BLOCK, alarm)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.setitimer(signal.ITIMER_REAL, remaining(deadline))
    signal.pthread_sigmask(signal.SIG_UNBLOCK, alarm)
    if signal.SIGALRM in signal.pthread_sigmask(signal.SIG_BLOCK, set()):
        raise OSError("Worker deadline signal is blocked.")
    if signal.getitimer(signal.ITIMER_REAL)[0] <= 0:
        raise TimeoutError


def main() -> None:
    # The FD and deadline are non-sensitive. Credentials travel only on the
    # private socketpair. The kernel timer also bounds an orphaned worker.
    with socket.socket(fileno=int(sys.argv[1])) as sock:
        deadline = float(sys.argv[2])
        channel = Channel(sock, deadline)
        try:
            _arm_deadline(deadline)
            kind, data = channel.read(32768)
            secret_kind, token = channel.read(128)
            if kind != b"C" or secret_kind != b"K":
                raise ValueError("Invalid worker setup.")
            _exchange(channel, json.loads(data), token)
        except Exception as error:
            # Never transfer exception text, URLs, wire data or a traceback.
            try:
                channel.send(b"E", failure_tag(error).encode("ascii"))
            except (OSError, ValueError):
                pass


if __name__ == "__main__":
    main()
