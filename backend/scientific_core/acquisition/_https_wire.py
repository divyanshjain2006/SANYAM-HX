"""Bounded private worker protocol and HTTP/1 response framing."""

import json
import re
import socket
import ssl
import struct
import time
from typing import BinaryIO

from .transport import IncompleteBody, ResponseFailure

FRAME_LIMIT = 256 * 1024
HEADER_LIMIT = 32 * 1024
LINE_LIMIT = 8192
HEADER_COUNT = 100
READ_LIMIT = 64 * 1024
_TOKEN = rb"[!#$%&'*+.^_\x60|~0-9A-Za-z-]+"


def remaining(deadline: float) -> float:
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError
    return seconds


class Channel:
    def __init__(self, sock: socket.socket, deadline: float) -> None:
        self.sock = sock
        self.deadline = deadline

    def send(self, kind: bytes, payload: bytes = b"") -> None:
        if len(kind) != 1 or len(payload) > FRAME_LIMIT:
            raise ValueError("Invalid worker frame.")
        self._write(kind + struct.pack("!I", len(payload)) + payload)

    def _write(self, data: bytes) -> None:
        self.sock.settimeout(remaining(self.deadline))
        self.sock.sendall(data)

    def _read(self, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            self.sock.settimeout(remaining(self.deadline))
            part = self.sock.recv(size - len(data))
            if not part:
                raise EOFError
            data.extend(part)
        return bytes(data)

    def read(self, limit: int = FRAME_LIMIT) -> tuple[bytes, bytes]:
        header = self._read(5)
        size = int.from_bytes(header[1:], "big")
        if size > limit:
            raise ValueError("Worker frame exceeds its bound.")
        payload = self._read(size)
        remaining(self.deadline)
        return header[:1], payload

    def json(self, kind: bytes, value: object) -> None:
        self.send(kind, json.dumps(value, separators=(",", ":")).encode("ascii"))


def _line(stream: BinaryIO, limit: int) -> bytes:
    line = stream.readline(limit + 1)
    if len(line) > limit:
        raise ResponseFailure("MALFORMED_RESPONSE")
    if not line.endswith(b"\r\n"):
        raise IncompleteBody
    return line[:-2]


def status_code(stream: BinaryIO) -> int:
    line = _line(stream, LINE_LIMIT)
    match = re.fullmatch(rb"HTTP/1\.[01] ([2-5][0-9]{2})(?: [\x20-\x7e]*)?", line)
    if match is None:
        raise ResponseFailure("MALFORMED_RESPONSE")
    return int(match[1])


def failure_tag(error: Exception) -> str:
    """Map worker failures to fixed codes before sending any IPC evidence."""
    if isinstance(error, PermissionError):
        return "authorization"
    if isinstance(error, TimeoutError):
        return "deadline"
    if isinstance(error, (IncompleteBody, ssl.SSLEOFError)):
        return "incomplete"
    if isinstance(error, ResponseFailure):
        return "malformed"
    if isinstance(error, ssl.SSLError):
        return "tls"
    return "transport"


def headers(stream: BinaryIO) -> tuple[list[tuple[str, str]], str | None]:
    result = []
    budget = HEADER_LIMIT
    while True:
        try:
            line = _line(stream, min(LINE_LIMIT, budget))
        except (IncompleteBody, ResponseFailure, OSError) as error:
            # Complete fields can still establish credential exposure. The
            # receiver must withhold their metadata when this block is incomplete.
            return result, failure_tag(error)
        budget -= len(line) + 2
        if not line:
            return result, None
        if len(result) == HEADER_COUNT or budget < 2:
            return result, "malformed"
        name, colon, value = line.partition(b":")
        if not colon or not re.fullmatch(_TOKEN, name):
            return result, "malformed"
        # Pass wire values, including obsolete control characters, to the
        # common credential and malformed-header checks.
        result.append((name.decode("ascii"), value.decode("latin-1")))


class Body:
    """One explicitly delimited body. Reject extensions, trailers and ambiguous lengths."""

    def __init__(self, stream: BinaryIO, fields: list[tuple[str, str]]) -> None:
        self.stream = stream
        lengths = [v.strip(" \t") for k, v in fields if k.lower() == "content-length"]
        transfers = [v.strip(" \t").lower() for k, v in fields if k.lower() == "transfer-encoding"]
        if transfers == ["chunked"] and not lengths:
            self.chunked = True
            self.left = 0
        elif not transfers and len(lengths) == 1 and re.fullmatch(r"[0-9]{1,16}", lengths[0]):
            self.chunked = False
            self.left = int(lengths[0])
        else:
            raise ResponseFailure("MALFORMED_RESPONSE")
        self.eof = False
        self.chunk_end = False
        self.framing_left = 256 * 1024

    def read(self, size: int) -> bytes:
        if self.eof:
            return b""
        if self.chunked and self.left == 0:
            if self.chunk_end and _line(self.stream, 2):
                raise ResponseFailure("MALFORMED_RESPONSE")
            line = _line(self.stream, 18)
            self.framing_left -= len(line) + 4
            if self.framing_left < 0 or not re.fullmatch(rb"[0-9a-fA-F]{1,16}", line):
                raise ResponseFailure("MALFORMED_RESPONSE")
            self.left = int(line, 16)
            if self.left == 0 and _line(self.stream, 2):
                raise ResponseFailure("MALFORMED_RESPONSE")
            self.chunk_end = True
        if self.left == 0:
            self.eof = True
            return b""
        data = self.stream.read1(min(self.left, size))
        if not data:
            raise IncompleteBody
        self.left -= len(data)
        return data
