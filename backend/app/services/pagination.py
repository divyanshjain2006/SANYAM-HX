"""Signed keyset continuation of immutable, already-scoped query results."""

import base64
import hashlib
import hmac
import time
from collections.abc import Callable, Iterable
from secrets import token_bytes

from backend.scientific_core import ScientificError, parse_json
from backend.scientific_core.identity import canonical_bytes

from .errors import ProblemError

type Row = dict
type SortKey = tuple[str | bool, ...]


class Pages:
    def __init__(self, ttl_seconds: int, *, clock: Callable[[], float] = time.time) -> None:
        self._secret = token_bytes(32)
        self._ttl = ttl_seconds
        self._clock = clock

    @staticmethod
    def _encode(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    def _resume(self, cursor: str, scope: str) -> tuple[SortKey, float]:
        invalid = ProblemError("INVALID_CURSOR", "The cursor is invalid for this request.")
        try:
            raw = base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True)
        except ValueError:
            raise invalid from None
        digest, payload = raw[:32], raw[32:]
        correct = hmac.digest(self._secret, payload, "sha256")
        if self._encode(raw) != cursor or not hmac.compare_digest(correct, digest):
            raise invalid
        try:
            bound_scope, expiry, key = parse_json(payload)
        except (ScientificError, TypeError, ValueError):
            raise invalid from None
        if bound_scope != scope:
            raise invalid
        if self._clock() >= expiry:
            raise ProblemError("CURSOR_EXPIRED", "The cursor snapshot has expired.")
        return tuple(key), expiry

    def page(
        self,
        rows: Iterable[Row],
        *,
        key: Callable[[Row], SortKey],
        scope: tuple,
        limit: int,
        cursor: str | None,
    ) -> dict:
        """Continue at the last stable key and retain the original deadline."""
        scope_digest = hashlib.sha256(canonical_bytes([*scope, limit])).hexdigest()
        after, expiry = (
            self._resume(cursor, scope_digest)
            if cursor is not None
            else (None, self._clock() + self._ttl)
        )
        ordered = sorted(rows, key=key)
        window = [row for row in ordered if after is None or key(row) > after][: limit + 1]
        next_cursor = None
        if len(window) > limit:
            payload = canonical_bytes([scope_digest, expiry, list(key(window[limit - 1]))])
            signature = hmac.digest(self._secret, payload, "sha256")
            next_cursor = self._encode(signature + payload)
        return {"items": window[:limit], "next_cursor": next_cursor}
