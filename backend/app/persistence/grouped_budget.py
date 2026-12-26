"""Local budgets and exclusion for the explicitly managed grouped execution path."""

import fcntl
import os
import sqlite3
import stat
from contextlib import closing, contextmanager
from time import monotonic
from typing import Literal

from backend.app.services.errors import ProblemError
from backend.scientific_core import parse_json
from backend.scientific_core.identity import canonical_bytes

from .read_errors import read_connection

MIB = 1024 * 1024
KIB = 1024
ADMISSION_SECONDS = 8
MEMBER_PREP_SECONDS = 8
COMPUTE_SECONDS = 10
DRAIN_SECONDS = 2
PUBLICATION_SECONDS = 3
INVOCATION_SECONDS = 240
CLAIM_HEADROOM = 23
MAX_CLAIMS = 16
MAX_ACTIVE = 4
MAX_NONTERMINAL = 64
MAX_RETAINED = 8
MAX_OBSERVATIONS = 128
MAX_INPUT_FIELDS = 2048
MAX_INPUT_FIELD_BYTES = 256 * KIB
MAX_INPUT_BYTES = 2 * MIB
MAX_MEMBER_BYTES = 2 * MIB
MAX_VIEW_BYTES = 256 * KIB
MAX_GROUP_BYTES = 64 * KIB
PHYSICAL_QUOTA = 1024 * MIB
LOW_WATER = 64 * MIB
LOGICAL_RESERVATION = 256 * MIB + 512 * KIB
CAPTURE_SECONDS = 2
VERIFY_SECONDS = 28
INSPECTION_SECONDS = 30
MAX_CAPTURE_BYTES = 36 * MIB
MAX_VERIFY_BYTES = 64 * MIB
MAX_RESPONSE_BYTES = 64 * KIB
SQL_VM_STEPS = 2_000_000
BUSY_MILLISECONDS = 100


def busy() -> ProblemError:
    return ProblemError("TEMPORARY_LIMITATION", "Grouped work is temporarily unavailable.")


def require_time(deadline: float) -> None:
    if monotonic() >= deadline:
        raise busy()


@contextmanager
def nonqueued(lock):
    if not lock.acquire(blocking=False):
        raise busy()
    try:
        yield
    finally:
        lock.release()


class StorePermit:
    """Independently opened flock on the provisioned inode, held through SQLite close."""

    def __init__(self, path, identity: tuple[int, int]) -> None:
        self.path = path
        self.identity = identity

    @contextmanager
    def hold(self):
        with closing(
            os.fdopen(os.open(self.path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW), "rb")
        ) as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or (info.st_dev, info.st_ino) != self.identity:
                raise busy()
            try:
                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise busy() from None
            yield


class CommitUncertain(RuntimeError):
    """A timely authorized operation must be resolved after its writer settles."""


RecoveryKind = Literal["admission", "publication", "transition"]
_RECOVERY_FIELDS = {
    "admission": "pending_admission",
    "publication": "pending_publication",
    "transition": "pending_transition",
}


def read_intent(db, kind: RecoveryKind):
    field = _RECOVERY_FIELDS[kind]
    length = db.execute(f"SELECT length({field}) FROM experiment_control WHERE id = 1").fetchone()
    if length == (None,):
        return None
    if length is None or not 0 < length[0] <= 16 * KIB:
        raise ValueError("Invalid grouped writer intent.")
    (payload,) = db.execute(f"SELECT {field} FROM experiment_control WHERE id = 1").fetchone()
    value = parse_json(payload)
    if not isinstance(value, dict) or canonical_bytes(value) != payload:
        raise ValueError("Invalid grouped writer intent.")
    return value


def arm_intent(db, kind: RecoveryKind, value: dict) -> None:
    field = _RECOVERY_FIELDS[kind]
    payload = canonical_bytes(value)
    if len(payload) > 16 * KIB:
        raise busy()
    if (
        db.execute(
            f"UPDATE experiment_control SET {field} = ? WHERE id = 1 AND {field} IS NULL",
            (payload,),
        ).rowcount
        != 1
    ):
        raise busy()


def clear_intent(db, kind: RecoveryKind, value: dict) -> None:
    field = _RECOVERY_FIELDS[kind]
    if (
        db.execute(
            f"UPDATE experiment_control SET {field} = NULL WHERE id = 1 AND {field} = ?",
            (canonical_bytes(value),),
        ).rowcount
        != 1
    ):
        raise ValueError("The grouped writer no longer owns the recovery fence.")


class TaskBudget:
    def __init__(self, deadline: float) -> None:
        self.deadline = deadline
        self.steps = SQL_VM_STEPS
        self._wait_seconds = BUSY_MILLISECONDS / 1000

    def progress(self) -> int:
        self.steps -= 1
        return int(self.steps < 0 or monotonic() >= self.deadline)

    def execute(self, db, sql, args=()):
        require_time(self.deadline)
        wait_ms = int(min(self._wait_seconds, max(0.0, self.deadline - monotonic())) * 1000)
        db.execute(f"PRAGMA busy_timeout = {wait_ms}")
        started = monotonic()
        try:
            return db.execute(sql, args)
        finally:
            # Conservatively debit statement wall time from SQLite's cumulative wait ledger.
            self._wait_seconds = max(0.0, self._wait_seconds - (monotonic() - started))


@contextmanager
def grouped_snapshot(filename, budget: TaskBudget):
    with read_connection(filename, timeout=0) as db:
        db.set_progress_handler(budget.progress, 1)
        db.execute("BEGIN")
        # A deferred BEGIN takes no read lock. Acquire it with the shared allowance
        # before delegating any queries to persistence helpers.
        budget.execute(db, "SELECT id FROM experiment_control WHERE id = 1").fetchone()
        db.execute("PRAGMA busy_timeout = 0")
        yield db
    require_time(budget.deadline)


def configure_connection(db, budget: TaskBudget) -> None:
    db.execute("PRAGMA foreign_keys = ON")
    db.set_progress_handler(budget.progress, 1)


@contextmanager
def grouped_writer(
    filename,
    permit: StorePermit,
    cutoff: float | TaskBudget,
    *,
    settle: RecoveryKind | None = None,
    read_only: bool = False,
):
    budget = cutoff if isinstance(cutoff, TaskBudget) else TaskBudget(cutoff)
    deadline = budget.deadline
    with permit.hold(), closing(sqlite3.connect(filename, timeout=0, isolation_level=None)) as db:
        configure_connection(db, budget)
        budget.execute(db, "BEGIN IMMEDIATE")
        # All statements including those delegated to the accepted persistence path
        # share one VM/deadline handler. No additional SQLite lock waits are allowed.
        db.execute("PRAGMA busy_timeout = 0")
        try:
            fields = [name for kind, name in _RECOVERY_FIELDS.items() if kind != settle]
            available = " AND ".join(f"{field} IS NULL" for field in fields)
            if db.execute(
                f"SELECT {available} FROM experiment_control WHERE id = 1"
            ).fetchone() != (1,):
                raise busy()
            yield db
            require_time(deadline)
        except BaseException:
            db.set_progress_handler(None, 0)
            db.rollback()
            raise
        db.set_progress_handler(None, 0)
        if read_only or db.total_changes == 0:
            db.rollback()
            return
        try:
            require_time(deadline)
        except BaseException:
            db.rollback()
            raise
        try:
            db.commit()
        except sqlite3.Error as err:
            # Closing below is the final settlement barrier if rollback itself fails.
            try:
                if db.in_transaction:
                    db.rollback()
            finally:
                raise CommitUncertain() from err
        if monotonic() >= deadline:
            raise CommitUncertain()
