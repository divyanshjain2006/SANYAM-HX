"""Signed keyset continuation of immutable, already-scoped query results."""

import base64
import hashlib
import hmac
import time
from collections import OrderedDict
from collections.abc import Callable, Iterable
from copy import deepcopy
from secrets import token_bytes
from threading import Lock

from backend.scientific_core import ScientificError, parse_json
from backend.scientific_core.identity import canonical_bytes

from .errors import ProblemError

type Row = dict
type SortKey = tuple[str | int, ...]


class CursorSigner:
    def __init__(self, clock: Callable[[], float]) -> None:
        self._secret = token_bytes(32)
        self._clock = clock

    @staticmethod
    def _encode(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    def resume(self, cursor: str, scope: str) -> tuple[SortKey, float, str | None]:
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
            bound_scope, expiry, key, snapshot_id = parse_json(payload)
        except (ScientificError, TypeError, ValueError):
            raise invalid from None
        if bound_scope != scope:
            raise invalid
        if self._clock() >= expiry:
            raise ProblemError("CURSOR_EXPIRED", "The cursor snapshot has expired.")
        return tuple(key), expiry, snapshot_id

    def sign(self, scope: str, expiry: float, key: tuple, snapshot_id: str | None) -> str:
        payload = canonical_bytes([scope, expiry, list(key), snapshot_id])
        signature = hmac.digest(self._secret, payload, "sha256")
        return self._encode(signature + payload)


class Pages:
    def __init__(
        self, ttl_seconds: int, *, clock: Callable[[], float] = time.time, snapshot_limit: int = 32
    ) -> None:
        if snapshot_limit < 1:
            raise ValueError("The snapshot limit must be positive.")
        self._signer = CursorSigner(clock)
        self._ttl = ttl_seconds
        self._clock = clock
        self._snapshots: OrderedDict[str, list[Row]] = OrderedDict()
        self._snapshot_limit = snapshot_limit
        self._lock = Lock()

    def page(
        self,
        rows: Iterable[Row] | Callable[[], Iterable[Row]],
        *,
        key: Callable[[Row], SortKey],
        scope: tuple,
        limit: int,
        cursor: str | None,
        retain_snapshot: bool = False,
    ) -> dict:
        """Continue at the last stable key and retain the original deadline."""
        scope_digest = hashlib.sha256(canonical_bytes([*scope, limit, retain_snapshot])).hexdigest()
        after, expiry, snapshot_id = (
            self._signer.resume(cursor, scope_digest)
            if cursor is not None
            else (None, self._clock() + self._ttl, None)
        )
        if snapshot_id is None:
            ordered = sorted(rows() if callable(rows) else rows, key=key)
        else:
            with self._lock:
                ordered = self._snapshots.get(snapshot_id)
            if ordered is None:
                raise ProblemError("CURSOR_EXPIRED", "The cursor snapshot has expired.")
        window = [row for row in ordered if after is None or key(row) > after][: limit + 1]
        next_cursor = None
        if len(window) > limit:
            if retain_snapshot and snapshot_id is None:
                snapshot_id = token_bytes(16).hex()
                with self._lock:
                    self._snapshots[snapshot_id] = deepcopy(ordered)
                    if len(self._snapshots) > self._snapshot_limit:
                        self._snapshots.popitem(last=False)
            next_cursor = self._signer.sign(
                scope_digest, expiry, key(window[limit - 1]), snapshot_id
            )
        items = window[:limit]
        return {"items": deepcopy(items) if retain_snapshot else items, "next_cursor": next_cursor}
