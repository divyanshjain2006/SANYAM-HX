"""Distinguish transient SQLite conditions from stored data corruption."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from backend.app.services.errors import ProblemError

_TRANSIENT = {
    sqlite3.SQLITE_BUSY,
    sqlite3.SQLITE_LOCKED,
    sqlite3.SQLITE_IOERR,
    sqlite3.SQLITE_INTERRUPT,
    sqlite3.SQLITE_CANTOPEN,
}


def temporary_read() -> ProblemError:
    return ProblemError("TEMPORARY_LIMITATION", "The read could not complete within its budget.")


@contextmanager
def translate_read_errors(*, storage_full: bool = False) -> Iterator[None]:
    try:
        yield
    except sqlite3.Error as error:
        code = getattr(error, "sqlite_errorcode", 0) & 0xFF
        if code in _TRANSIENT or (storage_full and code == sqlite3.SQLITE_FULL):
            raise temporary_read() from None
        raise


@contextmanager
def read_connection(filename: Path, *, timeout: float) -> Iterator[sqlite3.Connection]:
    """Open an existing database without creating a file on a failed read."""
    with (
        translate_read_errors(),
        closing(sqlite3.connect(filename.as_uri() + "?mode=ro", uri=True, timeout=timeout)) as db,
    ):
        yield db
