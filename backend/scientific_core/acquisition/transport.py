"""Offline transport boundary, bounded body admission and sanitized receipts."""

import re
import ssl
from collections.abc import Callable, Collection, Iterator
from dataclasses import asdict, dataclass, field, fields, replace
from datetime import UTC
from email.utils import format_datetime, parsedate_to_datetime
from threading import Lock
from typing import Protocol

from ..identity import asset_id
from .scope import REQUESTS, Request

_CHUNK_BYTES = 64 * 1024
_MAX_RESPONSE_HEADERS = 100
_MAX_CREDENTIAL_REFLECTIONS = 100
_CREDENTIAL = re.compile(rb"SYNTHETIC_[A-Z0-9_]{12,64}")
_SECRET_MARKER = re.compile(
    rb"(?i)(?:/api/(?:area|data_availability)/csv/(?!\{MAP_KEY\}/)[^/\s]+/"
    rb"|(?:\b(?:map_key|nasa_firms_map_key|earthdata_token)\b[\s\"']*[:=]\s*[\"']?)[\w./+=%-]{8,}"
    rb"|\bauthorization\s*:\s*(?:bearer|basic)\s+\S+"
    rb"|\b(?:set-cookie|cookie)\s*:\s*[\w!#$%&'*+.^\x60|~-]+\s*=\s*[^,;\s])"
)
_CREDENTIAL_HEADERS = {"cookie", "set-cookie", "authorization", "proxy-authorization"}
_LITERAL_CREDENTIAL = re.compile(rb"[\x21\x23-\x7e]+")
_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_INVALID_HEADER_VALUE = re.compile(r"[\x00-\x08\x0a-\x1f\x7f\ud800-\udfff]")
_STOP_STATUSES = {
    401: "AUTHENTICATION_FAILURE",
    403: "AUTH_OR_QUOTA_UNRESOLVED",
    429: "QUOTA_FAILURE",
}
_REFUSAL_BODIES = {
    b"invalid map key": "AUTHENTICATION_FAILURE",
    b"invalid map_key": "AUTHENTICATION_FAILURE",
    b"invalid map key or exceeded transaction limit": "AUTH_OR_QUOTA_UNRESOLVED",
    b"transaction limit exceeded": "QUOTA_FAILURE",
}
STOP_REASONS = {
    "AUTHENTICATION_FAILURE": "BATCH_STOPPED_AUTHENTICATION",
    "QUOTA_FAILURE": "BATCH_STOPPED_QUOTA",
    "AUTH_OR_QUOTA_UNRESOLVED": "BATCH_STOPPED_AUTH_OR_QUOTA_UNRESOLVED",
    "CREDENTIAL_EXPOSURE": "BATCH_STOPPED_CREDENTIAL_EXPOSURE",
    "CANCELLED": "BATCH_STOPPED_CANCELLED",
    "AUTHORIZATION_FAILURE": "BATCH_STOPPED_AUTHORIZATION",
}
_RESPONSE_REASONS = frozenset(STOP_REASONS) | {
    "MALFORMED_RESPONSE",
    "OVERSIZED_RESPONSE",
    "UNEXPECTED_CONTENT_ENCODING",
    "TRUNCATED_RESPONSE",
    "TRANSPORT_FAILURE",
    "HTTP_FAILURE",
}


@dataclass(frozen=True, repr=False)
class SyntheticCredential:
    """An artificial token kept out of printable requests and receipts."""

    value: bytes

    def __post_init__(self) -> None:
        if type(self.value) is not bytes or not _CREDENTIAL.fullmatch(self.value):
            raise ValueError("A visibly synthetic credential is required.")


@dataclass(frozen=True, repr=False)
class ProductionCredential:
    """A key segment sourced through the privileged channel, with a safe repr."""

    value: bytes

    def __post_init__(self) -> None:
        if (
            type(self.value) is not bytes
            or self.value.startswith(b"SYNTHETIC_")
            or not re.fullmatch(rb"[A-Za-z0-9_-]{16,128}", self.value)
        ):
            raise ValueError("Invalid production credential source.")


class CredentialProvider(Protocol):
    def __call__(self) -> SyntheticCredential: ...


class BodyReader(Protocol):
    def __call__(self, size: int, deadline: float, /) -> bytes:
        """Return at most size bytes, or b'' only at verified end of body."""
        ...


class Cancelled(Exception):
    """The caller cancelled the supervised exchange."""


class IncompleteBody(Exception):
    """The adapter could not verify end-of-body framing."""


@dataclass(frozen=True, repr=False)
class Response:
    status: int
    headers: tuple[tuple[str, str], ...]
    read: BodyReader
    headers_complete: bool = True
    header_failure: Exception | None = None


class SyntheticExchange(Protocol):
    def __call__(
        self, request: Request, credential: SyntheticCredential, deadline: float, /
    ) -> Response: ...


class SyntheticTransport:
    """A single-use session with no URL construction or built-in network client.

    The injected exchange is trusted test code. It receives an absolute monotonic
    deadline and reports simulated wire events, including verified body framing.
    """

    def __init__(self, exchange: SyntheticExchange) -> None:
        self._exchange = exchange
        self._lock = Lock()
        self._started = False
        self._last = 0

    def begin(self) -> None:
        with self._lock:
            if self._started:
                raise PermissionError("An acquisition transport session may only run once.")
            self._started = True

    def get(self, request: Request, credential: SyntheticCredential, deadline: float) -> Response:
        with self._lock:
            if (
                not self._started
                or request not in REQUESTS
                or request.number <= self._last
                or (self._last == 0 and request.number != 1)
            ):
                raise PermissionError("Request is outside the synthetic transport sequence.")
            self._last = request.number
        return self._exchange(request, credential, deadline)


@dataclass(repr=False)
class _ResponseFields:
    """Normalized transport values. Every field requires containment before publication."""

    status: int | None = None
    media_type: str | None = None
    charset: str | None = None
    content_encoding: str | None = None
    declared_bytes: int | None = None
    date: str | None = None
    last_modified: str | None = None
    retry_after_seconds: int | None = None
    retry_after_date: str | None = None


@dataclass
class ResponseMetadata:
    response_fields: _ResponseFields | None = field(default=None, init=False, repr=False)
    body_started: bool = False
    body_complete: bool = False
    received_bytes: int = 0
    admitted_bytes: int = 0
    rejected_bytes: int = 0
    diagnostic: str | None = None

    def as_evidence(self) -> dict[str, str | int | bool | None]:
        response = (
            asdict(self.response_fields)
            if self.response_fields is not None
            else dict.fromkeys(member.name for member in fields(_ResponseFields))
        )
        return {
            **response,
            "body_started": self.body_started,
            "body_complete": self.body_complete,
            "received_bytes": self.received_bytes,
            "admitted_bytes": self.admitted_bytes,
            "rejected_bytes": self.rejected_bytes,
            "diagnostic": self.diagnostic,
        }


@dataclass(frozen=True)
class AdmittedBody:
    identity: str
    data: bytes = field(repr=False)


class ResponseFailure(Exception):
    """A classification that is safe to expose in a receipt."""


def _contains_secret(
    data: bytes | bytearray, token: bytes, reflections: Collection[bytes] = ()
) -> bool:
    return (
        token in data
        or _CREDENTIAL.search(data) is not None
        or _SECRET_MARKER.search(data) is not None
        or any(value in data for value in reflections)
    )


def _require_credential_free_fields(
    pending: _ResponseFields, token: bytes, reflections: Collection[bytes]
) -> None:
    for member in fields(pending):
        value = getattr(pending, member.name)
        if value is None:
            continue
        if type(value) not in (str, int) or _contains_secret(
            str(value).encode(errors="surrogatepass"), token, reflections
        ):
            raise ResponseFailure("CREDENTIAL_EXPOSURE")


def _reflection_values(name: str, value: bytes) -> Iterator[bytes]:
    """Extract declared literals without a length floor, or stop on an opaque declaration."""
    if not value.strip():
        return
    if name in {"cookie", "set-cookie"}:
        pairs = value.split(b";") if name == "cookie" else [value.split(b";", 1)[0]]
        for pair in pairs:
            key, separator, candidate = pair.partition(b"=")
            if not separator or not key.strip():
                raise ResponseFailure("CREDENTIAL_EXPOSURE")
            candidate = candidate.strip()
            if len(candidate) >= 2 and candidate.startswith(b'"') and candidate.endswith(b'"'):
                candidate = candidate[1:-1]
            if candidate:
                if not _LITERAL_CREDENTIAL.fullmatch(candidate):
                    raise ResponseFailure("CREDENTIAL_EXPOSURE")
                yield candidate
        return

    parts = value.strip().split(None, 1)
    if (
        len(parts) != 2
        or parts[0].lower() not in {b"basic", b"bearer"}
        or not _LITERAL_CREDENTIAL.fullmatch(parts[1])
    ):
        raise ResponseFailure("CREDENTIAL_EXPOSURE")
    yield parts[1]


def _http_date(text: str) -> str | None:
    try:
        parsed = parsedate_to_datetime(text)
        if format_datetime(parsed.astimezone(UTC), usegmt=True) == text and parsed.tzinfo:
            return parsed.astimezone(UTC).isoformat()
    except (ValueError, TypeError, OverflowError):
        pass
    return None


def _bounded_integer(text: str) -> int | None:
    if re.fullmatch(r"[0-9]{1,16}", text):
        value = int(text)
        if value <= 2**53 - 1:
            return value
    return None


def _parse_headers(
    response: Response, token: bytes, pending: _ResponseFields, reflections: set[bytes]
) -> None:
    names = {
        "content-encoding",
        "content-length",
        "content-range",
        "content-type",
        "date",
        "last-modified",
        "retry-after",
    }
    headers: dict[str, str] = {}
    other_values: list[bytes] = []
    malformed = False
    if (
        not isinstance(response.headers, (tuple, list))
        or len(response.headers) > _MAX_RESPONSE_HEADERS
    ):
        raise ResponseFailure("MALFORMED_RESPONSE")
    for pair in response.headers:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            malformed = True
            continue
        key, value = pair
        if not isinstance(key, str) or len(key) > 8192:
            malformed = True
            continue
        name = key.lower()
        if not isinstance(value, str) or len(key) + len(value) > 8192:
            if name in _CREDENTIAL_HEADERS:
                raise ResponseFailure("CREDENTIAL_EXPOSURE")
            malformed = True
            continue
        encoded_value = value.encode(errors="surrogatepass")
        if _contains_secret(key.encode(errors="surrogatepass"), token) or _contains_secret(
            encoded_value, token
        ):
            raise ResponseFailure("CREDENTIAL_EXPOSURE")
        if name not in _CREDENTIAL_HEADERS:
            other_values.append(encoded_value)
        if not _HEADER_NAME.fullmatch(key) or _INVALID_HEADER_VALUE.search(value):
            if name in _CREDENTIAL_HEADERS:
                raise ResponseFailure("CREDENTIAL_EXPOSURE")
            malformed = True
            continue
        if name in _CREDENTIAL_HEADERS:
            for candidate in _reflection_values(name, encoded_value):
                if len(reflections) == _MAX_CREDENTIAL_REFLECTIONS and candidate not in reflections:
                    raise ResponseFailure("CREDENTIAL_EXPOSURE")
                reflections.add(candidate)
            continue
        if name in names:
            if name in headers:
                malformed = True
            headers[name] = value.strip()
    if any(value in other for value in reflections for other in other_values):
        raise ResponseFailure("CREDENTIAL_EXPOSURE")
    if malformed:
        raise ResponseFailure("MALFORMED_RESPONSE")

    encoding = headers.get("content-encoding", "identity").lower()
    pending.content_encoding = "identity" if encoding == "identity" else "unexpected"
    if "content-range" in headers:
        raise ResponseFailure("TRUNCATED_RESPONSE")
    length = headers.get("content-length")
    if length is not None:
        pending.declared_bytes = _bounded_integer(length)
        if pending.declared_bytes is None and re.fullmatch(r"[0-9]+", length):
            raise ResponseFailure("OVERSIZED_RESPONSE")
        if pending.declared_bytes is None:
            raise ResponseFailure("MALFORMED_RESPONSE")

    media = headers.get("content-type", "").lower()
    match = re.fullmatch(
        r'(text/csv|text/plain|application/csv)(?:;\s*charset=("[a-z0-9-]+"|[a-z0-9-]+))?',
        media,
    )
    if match:
        pending.media_type = match[1]
        if match[2]:
            charset = match[2].strip('"')
            pending.charset = charset if charset in {"utf-8", "us-ascii"} else "unsupported"
    elif media:
        pending.media_type = "unsupported"
    pending.date = _http_date(headers.get("date", ""))
    pending.last_modified = _http_date(headers.get("last-modified", ""))
    retry_after = headers.get("retry-after", "")
    pending.retry_after_seconds = _bounded_integer(retry_after)
    if pending.retry_after_seconds is None:
        pending.retry_after_date = _http_date(retry_after)


def check_deadline(clock: Callable[[], float], deadline: float) -> None:
    if clock() >= deadline:
        raise TimeoutError


def receive(
    exchange: Callable[[], Response],
    credential: SyntheticCredential | ProductionCredential,
    metadata: ResponseMetadata,
    *,
    deadline: float,
    clock: Callable[[], float],
    cap: int,
) -> AdmittedBody:
    """Read at most cap + one probe byte, including verified EOF in the deadline."""
    body = bytearray()
    token = credential.value
    stop = None
    reflections: set[bytes] = set()
    pending = _ResponseFields()
    checked = None
    try:
        check_deadline(clock, deadline)
        response = exchange()
        # A known stop status survives invalid or late metadata.
        status = response.status
        if type(status) is not int or not 100 <= status <= 599:
            raise ResponseFailure("MALFORMED_RESPONSE")
        stop = _STOP_STATUSES.get(status)
        pending.status = status
        try:
            _parse_headers(response, token, pending, reflections)
        finally:
            # Failure receipts can carry partial metadata, so they share this boundary.
            snapshot = replace(pending)
            _require_credential_free_fields(snapshot, token, reflections)
            if response.headers_complete is True and response.header_failure is None:
                checked = snapshot
        if checked is None:
            # A lost declaration in a truncated wire block could have made an
            # otherwise allowlisted value sensitive. Withhold the whole block.
            if response.header_failure is not None:
                raise response.header_failure
            raise ResponseFailure("MALFORMED_RESPONSE")
        if stop is None:
            check_deadline(clock, deadline)
            if 300 <= status < 400:
                raise ResponseFailure("HTTP_FAILURE")
            if status == 206:
                raise ResponseFailure("TRUNCATED_RESPONSE")
        if checked.content_encoding != "identity":
            raise ResponseFailure("UNEXPECTED_CONTENT_ENCODING")
        if checked.declared_bytes is not None and checked.declared_bytes > cap:
            raise ResponseFailure("OVERSIZED_RESPONSE")
        if stop:
            raise ResponseFailure(stop)

        while True:
            check_deadline(clock, deadline)
            size = min(_CHUNK_BYTES, cap - len(body) + 1)
            metadata.body_started = True
            chunk = response.read(size, deadline)
            if type(chunk) is not bytes:
                raise ResponseFailure("TRANSPORT_FAILURE")
            metadata.received_bytes += len(chunk)
            if len(chunk) > size:
                body.extend(chunk[:size])
                raise ResponseFailure("OVERSIZED_RESPONSE")
            body.extend(chunk)
            check_deadline(clock, deadline)
            if len(body) > cap:
                raise ResponseFailure("OVERSIZED_RESPONSE")
            if not chunk:
                break

        if checked.declared_bytes is not None and checked.declared_bytes != len(body):
            raise ResponseFailure("TRUNCATED_RESPONSE")
        metadata.body_complete = True
        data = bytes(body)
        if _contains_secret(data, token, reflections):
            raise ResponseFailure("CREDENTIAL_EXPOSURE")
        identity = asset_id(data)
        signal = _REFUSAL_BODIES.get(data.strip().lower()) if len(data) <= 256 else None
        if signal:
            raise ResponseFailure(signal)
        if not 200 <= status < 300:
            raise ResponseFailure("HTTP_FAILURE")
        return AdmittedBody(identity, data)
    except Exception as error:
        metadata.rejected_bytes = metadata.received_bytes
        reason = None
        if (
            isinstance(error, ResponseFailure)
            and len(error.args) == 1
            and type(error.args[0]) is str
            and error.args[0] in _RESPONSE_REASONS
        ):
            reason = error.args[0]
        if reason == "CREDENTIAL_EXPOSURE" or _contains_secret(body, token, reflections):
            checked = None
            metadata.diagnostic = stop
            raise ResponseFailure("CREDENTIAL_EXPOSURE") from None
        if isinstance(error, Cancelled):
            reason = "CANCELLED"
        elif isinstance(error, IncompleteBody):
            reason = "TRUNCATED_RESPONSE"
        elif isinstance(error, TimeoutError):
            metadata.diagnostic = "DEADLINE_EXCEEDED"
        elif isinstance(error, ssl.SSLError):
            metadata.diagnostic = "TLS_FAILURE"
        elif stop and isinstance(error, (OSError, EOFError)):
            metadata.diagnostic = "TRANSPORT_FAILURE"
        if stop:
            if stop != reason and metadata.diagnostic is None:
                metadata.diagnostic = reason or "MALFORMED_RESPONSE"
            raise ResponseFailure(stop) from None
        if reason:
            raise ResponseFailure(reason) from None
        raise ResponseFailure("TRANSPORT_FAILURE") from None
    finally:
        metadata.response_fields = checked
