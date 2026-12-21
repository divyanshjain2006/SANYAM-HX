"""Read a bounded projection of durable run metadata in one SQLite snapshot."""

import re
import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from backend.app.schemas.contract import get_contract
from backend.scientific_core import parse_json
from backend.scientific_core.identity import canonical_bytes, config_id
from backend.scientific_core.timestamps import parse_utc

from .execution_origin import ORIGIN_FIELD, validate_execution_origin
from .read_errors import read_connection, temporary_read

_MAX_CANDIDATES = 10_000
_MAX_VIEW_BYTES = 256 * 1024
_MAX_INPUT_BYTES = 16 * 1024 * 1024
_MAX_VM_STEPS = 2_000_000
_VM_INTERVAL = 100
_BUSY_MILLISECONDS = 100
_BATCH_SIZE = 128
_FIRST_BATCH = "SELECT rowid FROM processing_runs ORDER BY rowid LIMIT ?"
_NEXT_BATCH = "SELECT rowid FROM processing_runs WHERE rowid > ? ORDER BY rowid LIMIT ?"
_STATUSES = frozenset({"PLANNED", "RUNNING", "COMPLETED", "FAILED", "ABORTED"})
_PURPOSES = frozenset({"INGESTION", "QC", "GEOMETRY", "ASSOCIATION", "SYNTHETIC_FIXTURE"})

type Key = tuple[int, int, str]
type EncodedRow = tuple[Key, bytes]


@dataclass
class ReadBudget:
    check: Callable[[], None]
    examined: int = 0
    input_bytes: int = 0
    vm_steps: int = 0

    def read(
        self, db: sqlite3.Connection, table: str, column: str, rowid: int, maximum: int
    ) -> bytes:
        self.check()
        # SQLite exposes BLOB and TEXT values through this API without materializing
        # their entire contents. The migration stores these records as UTF-8 TEXT.
        with db.blobopen(table, column, rowid, readonly=True) as field:
            size = len(field)
            if size > maximum or self.input_bytes + size > _MAX_INPUT_BYTES:
                raise temporary_read()
            self.input_bytes += size
            return field.read()

    def progress(self) -> int:
        self.vm_steps += _VM_INTERVAL
        if self.vm_steps >= _MAX_VM_STEPS:
            return 1
        try:
            self.check()
        except Exception:
            # The callback must return a nonzero value to interrupt SQLite.
            return 1
        return 0


def _candidate_ids(db: sqlite3.Connection, budget: ReadBudget) -> Iterator[int]:
    after = None
    while True:
        size = min(_BATCH_SIZE, _MAX_CANDIDATES - budget.examined + 1)
        batch = (
            db.execute(_FIRST_BATCH, (size,)).fetchall()
            if after is None
            else db.execute(_NEXT_BATCH, (after, size)).fetchall()
        )
        if not batch:
            return
        for (after,) in batch:
            if budget.examined == _MAX_CANDIDATES:
                raise temporary_read()
            budget.examined += 1
            yield after


def _projection(view: dict, run_id: str, dataset_id: str, status: str) -> dict | None:
    run = view["run"]
    if (
        run["run_id"] != run_id
        or view["dataset_id"] != dataset_id
        or run["status"] != status
        or run["data_origin"] != "SYNTHETIC"
        or run["purpose"] not in _PURPOSES
    ):
        raise ValueError("Run metadata disagrees with the indexed identity or visibility.")
    if run["purpose"] != "ASSOCIATION":
        return None
    config = view["configuration"]
    if config["config_id"] != run["config_id"] or run["algorithm_versions"] != {
        config["algorithm"]: config["algorithm_version"]
    }:
        raise ValueError("Run metadata disagrees with its method.")
    if config["config_id"] != config_id(config):
        raise ValueError("Run configuration does not match its scientific identity.")
    validate_execution_origin(view)
    return {
        "run_id": run_id,
        "dataset_id": dataset_id,
        "config_id": config["config_id"],
        "algorithm": config["algorithm"],
        "algorithm_version": config["algorithm_version"],
        "data_origin": run["data_origin"],
        "execution_origin": run.get("execution_parameters", {}).get(ORIGIN_FIELD),
        "status": status,
        "created_at": run["created_at"],
    }


@cache
def _field_checks() -> tuple[re.Pattern, re.Pattern, re.Pattern, frozenset[str]]:
    # Bind the hot loop to the approved property definitions once. Recursive
    # JSON Schema reference resolution per row exhausts the construction budget.
    contract = get_contract()
    fields = contract.document["components"]["schemas"]["RunDiscoveryRow"]["properties"]

    def field(name: str) -> dict:
        return contract.dereference(fields[name])

    return (
        re.compile(field("run_id")["pattern"], re.ASCII),
        re.compile(field("dataset_id")["pattern"], re.ASCII),
        re.compile(field("config_id")["pattern"], re.ASCII),
        frozenset(field("algorithm")["enum"]),
    )


def read_projections(
    filename: Path,
    hidden_datasets: frozenset[str],
    dataset_filter: str | None,
    status_filter: str | None,
    budget: ReadBudget,
    *,
    seconds_left: Callable[[], float],
) -> Iterator[EncodedRow]:
    """Yield at most one validated encoded projection at a time in traversal order."""
    run_pattern, dataset_pattern, config_pattern, algorithms = _field_checks()
    with read_connection(filename, timeout=0) as db:
        db.set_progress_handler(budget.progress, _VM_INTERVAL)
        db.execute("PRAGMA cache_size = -1024")
        busy_ms = min(_BUSY_MILLISECONDS, max(0, int(seconds_left() * 1000)))
        db.execute(f"PRAGMA busy_timeout = {busy_ms}")
        db.execute("BEGIN")
        for rowid in _candidate_ids(db, budget):
            dataset = budget.read(db, "processing_runs", "dataset_id", rowid, 1024).decode()
            status = budget.read(db, "processing_runs", "status", rowid, 128).decode()
            if not dataset_pattern.fullmatch(dataset) or status not in _STATUSES:
                raise ValueError("Invalid indexed run metadata.")
            if (
                dataset in hidden_datasets
                or (dataset_filter is not None and dataset != dataset_filter)
                or (status_filter is not None and status != status_filter)
            ):
                continue
            dataset_row = db.execute(
                "SELECT rowid FROM datasets WHERE id = ?", (dataset,)
            ).fetchone()
            if dataset_row is None:
                raise ValueError("The stored run is missing its dataset.")
            origin = budget.read(db, "datasets", "origin", dataset_row[0], 128)
            if origin == b"REAL":
                continue
            if origin != b"SYNTHETIC":
                raise ValueError("Invalid indexed dataset origin.")
            run_id = budget.read(db, "processing_runs", "id", rowid, 128).decode()
            if not run_pattern.fullmatch(run_id):
                raise ValueError("Invalid indexed run identity.")
            view = parse_json(budget.read(db, "processing_runs", "view", rowid, _MAX_VIEW_BYTES))
            budget.check()
            row = _projection(view, run_id, dataset, status)
            if row is None:
                continue
            version = row["algorithm_version"]
            if (
                not config_pattern.fullmatch(row["config_id"])
                or row["algorithm"] not in algorithms
                or not isinstance(version, str)
                or not version
            ):
                raise ValueError("Invalid run discovery method metadata.")
            instant = parse_utc(row["created_at"])
            microseconds = (
                (instant.hour * 60 + instant.minute) * 60 + instant.second
            ) * 1_000_000 + instant.microsecond
            yield (-instant.toordinal(), -microseconds, run_id), canonical_bytes(row)
