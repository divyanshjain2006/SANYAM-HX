"""Keep single-process run discovery snapshots and their bounded continuations."""

import json
import time
from bisect import bisect_right
from collections import OrderedDict
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
from secrets import token_hex
from threading import Lock

from backend.app.persistence.read_errors import temporary_read
from backend.app.persistence.repository import DurableRepository
from backend.app.persistence.run_discovery import EncodedRow, ReadBudget, read_projections
from backend.app.schemas.contract import get_contract
from backend.scientific_core.identity import canonical_bytes

from .errors import ProblemError
from .pagination import CursorSigner

_TTL = 900
_SLOTS = 8
_ROW_LIMIT = 2_000
_BYTE_LIMIT = 512 * 1024
_BUILD_SECONDS = 1
_SORT = "utc-microseconds-desc-run-id-asc-v1"


def unavailable() -> ProblemError:
    return ProblemError("CAPABILITY_UNAVAILABLE", "The operation is disabled in this deployment.")


def _expired() -> ProblemError:
    return ProblemError("CURSOR_EXPIRED", "The cursor snapshot has expired.")


@dataclass(frozen=True, slots=True)
class Snapshot:
    rows: tuple[EncodedRow, ...]
    expiry: float


class RunDiscovery:
    """Only multi-page first responses retain rows, and only after a successful build."""

    def __init__(
        self,
        repository: DurableRepository,
        *,
        clock: Callable[[], float] = time.monotonic,
        byte_limit: int = _BYTE_LIMIT,
    ) -> None:
        self._repository = repository
        self._hidden_datasets = frozenset(repository.fixture_ids)
        self._clock = clock
        self._byte_limit = byte_limit  # Injectable only by the private in-process harness.
        self._signer = CursorSigner(clock)
        self._deployment = token_hex(16)
        self._builder = Lock()
        self._cache_lock = Lock()
        contract = get_contract()
        self._validate_page = contract.validator(contract.response_schema("listRuns", 200)).is_valid
        self._snapshots: OrderedDict[str, Snapshot] = OrderedDict()

    def page(
        self,
        limit: int,
        cursor: str | None,
        dataset: str | None,
        status: str | None,
        visibility: Callable[[], str | None],
        *,
        cancelled: Callable[[], bool] = lambda: False,
    ) -> dict:
        generation = visibility()
        if generation is None:
            raise unavailable()

        def check_scope() -> None:
            if cancelled():
                raise temporary_read()
            if generation != visibility():
                raise ProblemError("INVALID_CURSOR", "Run visibility changed. Restart discovery.")

        scope = sha256(
            canonical_bytes(
                ["listRuns", self._deployment, generation, _SORT, dataset, status, limit]
            )
        ).hexdigest()
        if cursor is not None:
            after, expiry, snapshot_id = self._signer.resume(cursor, scope)
            with self._cache_lock:
                snapshot = self._snapshots.get(snapshot_id)
                if snapshot is None or self._clock() >= expiry:
                    raise _expired()
                start = bisect_right(snapshot.rows, after, key=lambda row: row[0])
                page = self._page(snapshot, start, limit, snapshot_id, scope)
                check_scope()
                return page
        if not self._builder.acquire(blocking=False):
            raise temporary_read()
        try:
            started = self._clock()

            def check_work() -> None:
                if cancelled() or self._clock() - started >= _BUILD_SECONDS:
                    raise temporary_read()

            budget = ReadBudget(check_work)
            bytes_used = 2  # Array delimiters.
            rows: list[EncodedRow] = []
            with closing(
                read_projections(
                    self._repository.store.filename,
                    self._hidden_datasets,
                    dataset,
                    status,
                    budget,
                    seconds_left=lambda: started + _BUILD_SECONDS - self._clock(),
                )
            ) as projections:
                for entry in projections:
                    bytes_used += len(entry[1]) + bool(rows)
                    if len(rows) == _ROW_LIMIT or bytes_used > self._byte_limit:
                        raise temporary_read()
                    rows.append(entry)
            check_work()
            rows.sort()
            snapshot = Snapshot(tuple(rows), started + _TTL)
            identifier = token_hex(16) if len(rows) > limit else None
            page = self._page(snapshot, 0, limit, identifier, scope)
            with self._cache_lock:
                check_work()
                check_scope()
                if identifier is not None:
                    now = self._clock()
                    while self._snapshots and next(iter(self._snapshots.values())).expiry <= now:
                        self._snapshots.popitem(last=False)
                    if len(self._snapshots) == _SLOTS:
                        self._snapshots.popitem(last=False)
                    self._snapshots[identifier] = snapshot
            return page
        finally:
            self._builder.release()

    def _page(
        self, snapshot: Snapshot, start: int, limit: int, identifier: str | None, scope: str
    ) -> dict:
        stop = start + limit
        cursor = None
        if stop < len(snapshot.rows):
            cursor = self._signer.sign(
                scope, snapshot.expiry, snapshot.rows[stop - 1][0], identifier
            )
        page = {
            "items": [json.loads(raw) for _, raw in snapshot.rows[start:stop]],
            "next_cursor": cursor,
        }
        if not self._validate_page(page):
            raise ValueError("Run discovery response violates the local contract.")
        return page
