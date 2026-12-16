"""Durable, single-use request reservations and checked receipt publication."""

import fcntl
import json
import os
import stat
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, dataclass
from math import isfinite
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from .csv_profiles import Eligibility
from .manifest import Receipt, _receipt
from .scope import BATCH_SECONDS, PILOT, PILOT_ID, REQUESTS, Request
from .storage import _private_directory
from .transport import _RESPONSE_REASONS, _STOP_STATUSES, STOP_REASONS

_STATE = "acquisition-journal.json"
_LOCK = ".acquisition-lock"
_LIMIT = 64 * 1024 * 1024


class JournalError(Exception):
    """Fixed diagnostic for failure to maintain durable evidence."""


@dataclass(frozen=True)
class BatchTiming:
    started: float
    deadline: float
    clock_id: str

    @classmethod
    def start(cls, clock_id: str, expires_at: int) -> "BatchTiming":
        started = time.monotonic()
        return cls(started, started + min(BATCH_SECONDS, expires_at - time.time()), clock_id)


def verify_deadlines(
    clock_id: str, batch: dict, reservation: dict, inherited_deadline: float
) -> float:
    now = time.monotonic()
    timestamps = (
        batch["started"],
        batch["deadline"],
        reservation["started"],
        reservation["deadline"],
        reservation["batch_deadline"],
        inherited_deadline,
    )
    if any(type(value) is not float or not isfinite(value) for value in timestamps):
        raise JournalError("INVALID_RESERVED_DEADLINE")
    batch_start, batch_end, started, deadline, batch_pin, inherited = timestamps
    if (
        batch["clock_id"] != clock_id
        or not 0 <= batch_start <= started <= now < deadline
        or batch_end > batch_start + BATCH_SECONDS
        or batch_pin != batch_end
        or deadline != min(started + PILOT.deadline_seconds, batch_end)
        or inherited != deadline
    ):
        raise JournalError("INVALID_RESERVED_DEADLINE")
    return deadline


def prefix_digest(slots: list[dict]) -> str:
    return sha256(json.dumps(slots, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


_AREA_CONTINUATIONS = {
    ("COMPLETED", "SUCCEEDED"): {"VALIDATED_CSV_WITH_ROWS", "VALIDATED_ZERO_RETURNED_ROWS"},
    ("FAILED", "FAILED"): (_RESPONSE_REASONS - STOP_REASONS.keys())
    | {
        "ROW_LIMIT_EXCEEDED",
        "RAW_ASSET_CONFLICT",
        "RAW_ASSET_DIRECTORY_MISMATCH",
        "RAW_STORAGE_FAILURE",
        "UNSAFE_OUTPUT_PATH",
    },
    ("UNATTEMPTED", "UNATTEMPTED"): {
        "UNAVAILABLE_STREAM",
        "WINDOW_OUTSIDE_REPORTED_BOUNDS",
        "AVAILABILITY_UNVERIFIED",
    },
}


def verified_prefix(slots: list[dict], request: Request) -> dict | None:
    """Verify source identity and allowed continuation after each earlier receipt."""
    for earlier, entry in zip(REQUESTS[: request.number - 1], slots, strict=True):
        receipt = entry["receipt"]
        identity = receipt["request"]
        transition = (entry["state"], receipt["disposition"])
        allowed = (
            {("COMPLETED", "SUCCEEDED"): {"VALIDATED_AVAILABILITY"}}
            if earlier.number == 1
            else _AREA_CONTINUATIONS
        )
        if (
            entry["source"] != earlier.source
            or type(identity["number"]) is not int
            or identity["number"] != earlier.number
            or identity["source"] != earlier.source
            or (receipt["response"] or {}).get("status") in _STOP_STATUSES
            or receipt["reason"] not in allowed.get(transition, ())
        ):
            raise JournalError("INVALID_RESERVED_PREFIX")
    return slots[0]["receipt"] if slots else None


def _strict_json(data: bytes) -> object:
    def unique(items: list[tuple]) -> dict:
        result = dict(items)
        if len(result) != len(items):
            raise ValueError
        return result

    def bad_constant(_constant: str) -> None:
        raise ValueError

    return json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=bad_constant)


def _verify(fd: int) -> None:
    info = os.fstat(fd)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.geteuid()
        or info.st_nlink != 1
        or info.st_mode & 0o077
    ):
        raise JournalError("UNSAFE_JOURNAL")


@contextmanager
def _locked(root: Path) -> Iterator[int]:
    with ExitStack() as stack:
        try:
            directory = stack.enter_context(_private_directory(root))
            fd = os.open(
                _LOCK,
                os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                0o600,
                dir_fd=directory,
            )
            stack.callback(os.close, fd)
            _verify(fd)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise JournalError("JOURNAL_UNAVAILABLE") from None
        yield directory


def _read(directory: int) -> dict | None:
    try:
        fd = os.open(_STATE, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as file:
        _verify(file.fileno())
        data = file.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise JournalError("INVALID_JOURNAL")
    try:
        state = _strict_json(data)
        if (
            not isinstance(state, dict)
            or state.get("pilot") != PILOT_ID
            or type(state["slots"]) is not list
            or len(state["slots"]) != len(REQUESTS)
            or any(
                type(item) is not dict or type(item["number"]) is not int or item["number"] != i
                for i, item in enumerate(state["slots"], 1)
            )
        ):
            raise ValueError
    except (ValueError, TypeError, KeyError, RecursionError):
        raise JournalError("INVALID_JOURNAL") from None
    return state


class _Journal:
    def __init__(
        self, directory: int, authorization: dict | None, timing: BatchTiming | None
    ) -> None:
        self._directory = directory
        self.run_id = str(uuid4())
        self._state = {
            "pilot": PILOT_ID,
            "run_id": self.run_id,
            "batch_state": "RUNNING",
            "slots": [
                {"number": r.number, "source": r.source, "state": "PLANNED"} for r in REQUESTS
            ],
        }

        if authorization is not None:
            self._state["authorization"] = authorization
            self._state["timing"] = asdict(timing)

    def save(self) -> None:
        data = json.dumps(self._state, separators=(",", ":")).encode("utf-8")
        if len(data) > _LIMIT:
            raise JournalError("JOURNAL_SIZE_LIMIT")
        temporary = f".journal-{uuid4().hex}"
        fd = os.open(
            temporary,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=self._directory,
        )
        try:
            with os.fdopen(fd, "wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(
                temporary,
                _STATE,
                src_dir_fd=self._directory,
                dst_dir_fd=self._directory,
            )
            os.fsync(self._directory)
        finally:
            try:
                os.unlink(temporary, dir_fd=self._directory)
            except FileNotFoundError:
                pass

    def reservation(self, request: Request, eligibility: Eligibility | None) -> dict:
        batch_deadline = self._state["timing"]["deadline"]
        started = time.monotonic()
        prefix = self._state["slots"][: request.number - 1]
        control = verified_prefix(prefix, request)
        return {
            "number": request.number,
            "source": request.source,
            "eligibility": eligibility.as_evidence() if eligibility is not None else None,
            "control_sha256": control["asset"]["sha256"] if control is not None else None,
            "prefix_sha256": prefix_digest(prefix),
            "started": started,
            "deadline": min(started + PILOT.deadline_seconds, batch_deadline),
            "batch_deadline": batch_deadline,
        }

    def dispatch(self, request: Request, reservation: dict | None = None) -> None:
        slot = self._state["slots"][request.number - 1]
        if slot["state"] != "PLANNED":
            raise JournalError("REQUEST_SLOT_ALREADY_RESERVED")
        if reservation is not None:
            slot["reservation"] = reservation
        slot["state"] = "RESERVED"
        self.save()
        # A crash from this point until receipt publication is uncertain,
        # including the gap between this write and the actual send.
        slot["state"] = "DISPATCHED"
        self.save()

    def record(self, receipt: Receipt) -> None:
        slot = self._state["slots"][receipt.request.number - 1]
        state = receipt.disposition
        if state == "UNATTEMPTED" and slot["state"] == "PLANNED":
            slot["state"] = state
        elif slot["state"] == "DISPATCHED" and state in {"SUCCEEDED", "FAILED"}:
            slot["state"] = (
                "COMPLETED"
                if state == "SUCCEEDED"
                else "INTERRUPTED"
                if receipt.reason == "CANCELLED"
                else "REFUSED"
                if receipt.reason in STOP_REASONS
                else "FAILED"
            )
        else:
            raise JournalError("INVALID_JOURNAL_TRANSITION")
        slot["receipt"] = _receipt(receipt)
        self.save()

    def finalize(self, manifest: dict) -> None:
        self._state["batch_state"] = "FINALIZED"
        self._state["manifest"] = manifest
        for slot in self._state["slots"]:
            slot.pop("receipt", None)
        self.save()


@contextmanager
def open_journal(
    root: Path,
    *,
    authorization: dict | None = None,
    identity: tuple[int, int] | None = None,
    timing: BatchTiming | None = None,
) -> Iterator[_Journal]:
    """A directory identifies one batch, including reserved and uncertain slots."""
    with _locked(root) as directory:
        info = os.fstat(directory)
        if identity is not None and identity != (info.st_dev, info.st_ino):
            raise JournalError("JOURNAL_IDENTITY_MISMATCH")
        if _read(directory) is not None:
            raise JournalError("BATCH_ALREADY_RESERVED")
        if (authorization is None) != (timing is None):
            raise JournalError("MISSING_AUTHORIZATION_TIMING")
        journal = _Journal(directory, authorization, timing)
        journal.save()
        yield journal


def inspect_journal(root: Path) -> dict | None:
    """Read a closed or interrupted batch without reclaiming any slots."""
    with _locked(root) as directory:
        report = _read(directory)
    if report is not None and report["batch_state"] != "FINALIZED":
        report["batch_state"] = "INTERRUPTED"
        for slot in report["slots"]:
            if slot["state"] == "DISPATCHED":
                slot["state"] = "UNCERTAIN"
            elif slot["state"] in {"PLANNED", "RESERVED"}:
                slot["reason"] = "BATCH_INTERRUPTED_BEFORE_DISPATCH"
    return report
