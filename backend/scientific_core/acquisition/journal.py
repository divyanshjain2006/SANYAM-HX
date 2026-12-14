"""Durable, single-use request reservations and checked receipt publication."""

import fcntl
import json
import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from .manifest import Receipt, _receipt
from .scope import PILOT_ID, REQUESTS, Request
from .storage import _private_directory
from .transport import STOP_REASONS

_STATE = "acquisition-journal.json"
_LOCK = ".acquisition-lock"
_LIMIT = 64 * 1024 * 1024


class JournalError(Exception):
    """Fixed diagnostic for failure to maintain durable evidence."""


def _verify(fd: int) -> None:
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise JournalError("UNSAFE_JOURNAL")


@contextmanager
def _locked(root: Path) -> Iterator[int]:
    try:
        with _private_directory(root) as directory:
            fd = os.open(
                _LOCK,
                os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                0o600,
                dir_fd=directory,
            )
            try:
                _verify(fd)
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                yield directory
            finally:
                os.close(fd)
    except OSError:
        raise JournalError("JOURNAL_UNAVAILABLE") from None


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
        state = json.loads(data)
        if (
            not isinstance(state, dict)
            or state.get("pilot") != PILOT_ID
            or len(state["slots"]) != len(REQUESTS)
            or any(item["number"] != i for i, item in enumerate(state["slots"], 1))
        ):
            raise ValueError
    except (ValueError, TypeError, KeyError):
        raise JournalError("INVALID_JOURNAL") from None
    return state


class _Journal:
    def __init__(self, directory: int) -> None:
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

    def dispatch(self, request: Request) -> None:
        slot = self._state["slots"][request.number - 1]
        if slot["state"] != "PLANNED":
            raise JournalError("REQUEST_SLOT_ALREADY_RESERVED")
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
def open_journal(root: Path) -> Iterator[_Journal]:
    """A directory identifies one batch, including reserved and uncertain slots."""
    with _locked(root) as directory:
        if _read(directory) is not None:
            raise JournalError("BATCH_ALREADY_RESERVED")
        journal = _Journal(directory)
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
