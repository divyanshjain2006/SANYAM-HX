"""Canonical grouped registry and bounded read snapshots for the synthetic profile."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from functools import lru_cache

from backend.app.services.errors import not_found
from backend.scientific_core import haversine_configuration, parse_json
from backend.scientific_core.identity import canonical_bytes, recipe_id
from backend.scientific_core.timestamps import parse_utc

from .attempt_inputs import ALG01_METHOD
from .grouped_budget import (
    MAX_CAPTURE_BYTES,
    MAX_GROUP_BYTES,
    MAX_INPUT_BYTES,
    MAX_INPUT_FIELDS,
    MAX_INPUT_FIELD_BYTES,
    MAX_MEMBER_BYTES,
    MAX_OBSERVATIONS,
    MAX_VERIFY_BYTES,
    MAX_VIEW_BYTES,
    TaskBudget,
    busy,
    grouped_snapshot,
    require_time,
)
from .read_errors import translate_read_errors
from .sqlite import checksum

SCOPE = "local-synthetic-v1"
DISTANCES = (500, 1_000, 2_000, 5_000)
TIMES = (300, 900, 1_800, 3_600)
CELLS = tuple((distance, delta) for distance in DISTANCES for delta in TIMES)
PRESET = {"id": "alg01-research-baseline", "version": "1"}
GRID = {"id": "alg01-sensitivity-grid", "version": "1"}
TERMINAL = {"COMPLETED", "FAILED", "ABORTED"}

# Only these fixed column lists are interpolated into the scoped capture statements.
COLUMNS = {
    "experiments": (
        "id",
        "dataset_id",
        "submitted_at",
        "manifest",
        "assignment",
        "assignment_sha256",
    ),
    "experiment_receipts": (
        "scope",
        "key_digest",
        "request_digest",
        "experiment_id",
        "assignment_sha256",
        "receipt",
        "location",
    ),
    "experiment_members": ("experiment_id", "ordinal", "run_id", "config_id"),
    "processing_runs": ("id", "dataset_id", "status", "view", "experiment_label"),
    "run_events": ("run_id", "status", "at"),
    "run_artifacts": ("run_id", "ref", "content"),
    "run_results": ("run_id", "dataset_id", "kind", "id", "payload", "first_obs", "second_obs"),
    "datasets": ("id", "origin", "detail", "bundle"),
    "dataset_observations": ("dataset_id", "observation_id"),
    "observations": ("id", "payload"),
    "dataset_artifacts": ("dataset_id", "ref", "content"),
    "qualifications": ("dataset_id", "algorithm", "version", "evidence_ref"),
    "dataset_publications": ("dataset_id", "manifest_ref", "acquisition_scope", "payload"),
}


class InputLimit(ValueError):
    """The selected revision exceeds the reviewed grouped input envelope."""


def grouped_running(db) -> list[str]:
    return [
        run_id
        for (run_id,) in db.execute(
            """SELECT r.id FROM experiment_members m CROSS JOIN processing_runs r
               WHERE r.id = m.run_id AND r.status = 'RUNNING' LIMIT 2"""
        )
    ]


def encoded_lengths(table: str, separator: str = ", ") -> str:
    return separator.join(
        f"coalesce(length(CAST({column} AS BLOB)), 0)" for column in COLUMNS[table]
    )


def stored_bytes(db, table: str, key: str, value: str) -> int:
    weights = encoded_lengths(table, " + ")
    return db.execute(
        f"SELECT coalesce(sum({weights}), 0) FROM {table} WHERE {key} = ?", (value,)
    ).fetchone()[0]


def check_input_bounds(db, dataset_id: str) -> None:
    """Inspect exact reviewed stored field dimensions before constructing a bundle."""
    fields = (
        (
            "SELECT length(CAST(detail AS BLOB)), length(CAST(bundle AS BLOB)) FROM datasets WHERE id = ?",
            1,
        ),
        (
            """SELECT length(CAST(m.dataset_id AS BLOB)), length(CAST(m.observation_id AS BLOB)),
                  length(CAST(o.payload AS BLOB)) FROM dataset_observations m
                  JOIN observations o ON o.id = m.observation_id WHERE m.dataset_id = ? LIMIT 129""",
            MAX_OBSERVATIONS,
        ),
        (
            "SELECT length(CAST(ref AS BLOB)), length(content) FROM dataset_artifacts WHERE dataset_id = ? LIMIT 1025",
            1024,
        ),
        (
            """SELECT length(CAST(algorithm AS BLOB)), length(CAST(version AS BLOB)),
                  length(CAST(evidence_ref AS BLOB)) FROM qualifications WHERE dataset_id = ?
                  AND algorithm = 'HAVERSINE_BASELINE' AND version = 'alg-01-v1'""",
            MAX_INPUT_FIELDS,
        ),
    )
    count = size = 0
    for sql, limit in fields:
        rows = db.execute(sql, (dataset_id,)).fetchall()
        if len(rows) > limit:
            raise InputLimit("The dataset exceeds the experiment input limits.")
        for row in rows:
            count += len(row)
            size += sum(row)
            if (
                count > MAX_INPUT_FIELDS
                or size > MAX_INPUT_BYTES
                or max(row) > MAX_INPUT_FIELD_BYTES
            ):
                raise InputLimit("The dataset exceeds the experiment input limits.")


def integrity(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def digest(value: object) -> str:
    return checksum(canonical_bytes(value))


def recipe(manifest: dict) -> str:
    return "experiment-recipe:" + digest(manifest)


def location(group_id: str) -> str:
    return "/api/v1/experiments/" + group_id


@lru_cache(maxsize=16)
def cell_configuration(distance: int, delta: int) -> bytes:
    """Return the canonical v1 configuration for one immutable reviewed cell."""
    return canonical_bytes(
        haversine_configuration(
            earth_radius_m=6_371_000,
            algorithm_version=ALG01_METHOD[1],
            max_centroid_distance_m=distance,
            max_acquisition_delta_s=delta,
        ).to_dict()
    )


def request_identity(manifest: dict) -> dict:
    return {key: manifest[key] for key in ("dataset_id", "dataset_revision", "preset", "grid")}


def planned_receipt(run: dict) -> dict:
    return {
        "run_id": run["run_id"],
        "status": "PLANNED",
        "submitted_at": run["created_at"],
        "data_origin": run["data_origin"],
    }


def assignment(manifest: dict, receipt: dict, views: list[dict]) -> dict:
    return {
        "version": "1",
        "experiment_id": receipt["experiment_id"],
        "recipe_id": receipt["recipe_id"],
        "dataset_id": manifest["dataset_id"],
        "dataset_revision": manifest["dataset_revision"],
        "grid": manifest["grid"],
        "acceptance_sha256": digest(
            {"body": receipt, "location": location(receipt["experiment_id"])}
        ),
        "members": [
            {
                "ordinal": ordinal,
                "config_id": view["configuration"]["config_id"],
                "run_id": view["run"]["run_id"],
                "run_recipe_id": view["run"]["recipe_id"],
                "planned_acceptance_sha256": digest(planned_receipt(view["run"])),
            }
            for ordinal, view in enumerate(views, 1)
        ],
    }


def decode(blob: bytes) -> dict:
    obj = parse_json(blob)
    integrity(
        type(obj) is dict and canonical_bytes(obj) == blob, "Invalid canonical experiment record."
    )
    return obj


def verify_registry(
    db: sqlite3.Connection, group_id: str, store, bundle
) -> tuple[dict, dict, list[dict]]:
    group = db.execute(
        "SELECT dataset_id, submitted_at, manifest, assignment, assignment_sha256 "
        "FROM experiments WHERE id = ?",
        (group_id,),
    ).fetchone()
    if group is None:
        raise not_found()
    dataset_id, submitted, manifest_bytes, original, anchor = group
    receipt_row = db.execute(
        "SELECT scope, request_digest, assignment_sha256, receipt, location "
        "FROM experiment_receipts WHERE experiment_id = ?",
        (group_id,),
    ).fetchone()
    integrity(receipt_row is not None, "Experiment receipt is missing.")
    scope, request_digest, receipt_anchor, receipt_bytes, uri = receipt_row
    manifest = decode(manifest_bytes)
    receipt = decode(receipt_bytes)
    integrity(
        checksum(original) == anchor == receipt_anchor
        and scope == SCOPE
        and uri == location(group_id)
        and manifest["dataset_id"] == dataset_id
        and manifest["dataset_revision"]["sha256"]
        == checksum(bundle.artifacts[manifest["dataset_revision"]["ref"]])
        and manifest["preset"] == PRESET
        and manifest["grid"] == GRID
        and manifest["qualification"] == store._qualification(db, dataset_id, ALG01_METHOD)
        and request_digest == digest(request_identity(manifest))
        and receipt
        == {
            "experiment_id": group_id,
            "recipe_id": recipe(manifest),
            "submitted_at": submitted,
            "status": "PLANNED",
            "data_origin": "SYNTHETIC",
            "member_count": len(CELLS),
        },
        "Experiment manifest or receipt disagrees with its anchor.",
    )
    rows = db.execute(
        """SELECT m.ordinal, m.config_id, m.run_id, r.dataset_id, r.status, r.view, e.at
           FROM experiment_members m
           LEFT JOIN processing_runs r ON r.id = m.run_id
           LEFT JOIN run_events e ON e.run_id = m.run_id AND e.status = 'PLANNED'
           WHERE m.experiment_id = ? ORDER BY m.ordinal LIMIT 17""",
        (group_id,),
    ).fetchall()
    integrity(len(rows) == len(CELLS) == len(manifest["cells"]), "Invalid experiment member count.")
    views = []
    for ordinal, (row, entry, (distance, delta)) in enumerate(
        zip(rows, manifest["cells"], CELLS, strict=True), 1
    ):
        indexed, config_id, run_id, member_dataset, state, payload, first_event = row
        view = parse_json(payload)
        run = view["run"]
        config = view["configuration"]
        pin = store._attempt_inputs(db, view, bundle=bundle).pin
        expected_events = {"PLANNED": run["created_at"]}
        if run["started_at"] is not None:
            expected_events["RUNNING"] = run["started_at"]
        if state in TERMINAL:
            integrity(run["finished_at"] is not None, "Terminal member has no finish time.")
            expected_events[state] = run["finished_at"]
        events = dict(
            db.execute("SELECT status, at FROM run_events WHERE run_id = ? LIMIT 4", (run_id,))
        )
        integrity(
            indexed == ordinal == entry["ordinal"]
            and run_id == run["run_id"]
            and dataset_id == member_dataset == view["dataset_id"]
            and state == run["status"]
            and run["data_origin"] == "SYNTHETIC"
            and first_event == run["created_at"]
            and events == expected_events
            and (state == "COMPLETED" or (not run["outputs"] and view["summary"] is None))
            and (state not in {"RUNNING", "COMPLETED"} or run["started_at"] is not None)
            and (state in TERMINAL or run["finished_at"] is None)
            and list(map(parse_utc, expected_events.values()))
            == sorted(map(parse_utc, expected_events.values()))
            and run["recipe_id"] == recipe_id(run)
            and config_id == config["config_id"] == run["config_id"] == entry["config_id"]
            and config["parameters"]["max_centroid_distance_m"] == entry["distance_m"] == distance
            and config["max_acquisition_delta_s"] == entry["time_s"] == delta
            and canonical_bytes(config) == cell_configuration(distance, delta)
            and run["manifest"] == manifest["dataset_manifest"]
            and manifest["qualification"] in run["inputs"]
            and run["source_commit"] == manifest["method"]["source_commit"]
            and run["dependency_versions"] == manifest["method"]["dependency_versions"]
            and pin is not None
            and pin.revision == manifest["dataset_revision"]
            and list(pin.qc_ids) == manifest["selected_qc_ids"]
            and entry["input_fingerprint"]
            == dict(zip(("encoding", "sha256"), pin.fingerprint, strict=True)),
            "An experiment member disagrees with the admitted assignment.",
        )
        views.append(view)
    integrity(
        canonical_bytes(assignment(manifest, receipt, views)) == original,
        "The immutable member assignment has changed.",
    )
    return receipt, manifest, views


@dataclass
class CapturedRows:
    rows: dict[str, list[tuple]]
    bytes: int = 0
    projections: dict[str, list[tuple]] = field(default_factory=dict)

    def result_payloads(self, run_id: str, dataset_id: str) -> dict[str, list[str]]:
        """Index the already charged projection payloads without copying their contents."""
        by_kind: dict[str, list[tuple[str, str]]] = {}
        for owner, dataset, kind, identifier, payload, _, _ in self.projections[run_id]:
            integrity(
                owner == run_id and dataset == dataset_id,
                "A result projection disagrees with its admitted assignment.",
            )
            by_kind.setdefault(kind, []).append((identifier, payload))
        return {kind: [payload for _, payload in sorted(rows)] for kind, rows in by_kind.items()}

    def read(self, db, budget, table, key, value, limit, amount, *, field_bytes=None):
        require_time(budget.deadline)
        columns = COLUMNS[table]
        sizes = encoded_lengths(table)
        placeholder = "(" + ", ".join("?" for _ in value) + ")" if isinstance(value, tuple) else "?"
        scope = f" FROM {table} WHERE {key} = {placeholder} LIMIT ?"
        args = (*value, limit + 1) if isinstance(value, tuple) else (value, limit + 1)
        bounded = db.execute("SELECT " + sizes + scope, args).fetchall()
        count = len(bounded)
        size = sum(sum(row) for row in bounded)
        integrity(
            count <= limit and size <= amount, "Persisted experiment rows exceed their bounds."
        )
        if field_bytes:
            integrity(
                all(row[field_bytes[0]] <= field_bytes[1] for row in bounded),
                "Persisted run view exceeds its bound.",
            )
        self.bytes += size
        integrity(
            self.bytes <= MAX_CAPTURE_BYTES, "Persisted experiment capture exceeds its bound."
        )
        rows = db.execute("SELECT " + ", ".join(columns) + scope, args).fetchall()
        integrity(len(rows) == count, "Experiment snapshot cardinality changed.")
        if table == "run_results":
            self.projections[value] = rows
        else:
            self.rows.setdefault(table, []).extend(rows)
        require_time(budget.deadline)
        return rows, size

    @contextmanager
    def detached(self, deadline: float) -> Iterator[sqlite3.Connection]:
        budget = TaskBudget(deadline)
        read_bytes = self.bytes
        if read_bytes > MAX_VERIFY_BYTES:
            raise busy()
        with translate_read_errors(), closing(sqlite3.connect(":memory:")) as db:
            db.set_progress_handler(budget.progress, 1)
            # Projection payloads already live in this snapshot. Keep them out
            # of the SQLite copy so the verifier can use the captured values.
            tables = {
                table: columns for table, columns in COLUMNS.items() if table != "run_results"
            }
            for table, columns in tables.items():
                db.execute(f"CREATE TABLE {table} ({', '.join(columns)})")
                if rows := self.rows.get(table):
                    db.executemany(
                        f"INSERT INTO {table} VALUES ({', '.join('?' for _ in columns)})", rows
                    )
            for table, columns in tables.items():
                db.execute(f"CREATE INDEX {table}_key ON {table} ({columns[0]})")

            def account(cursor, row):
                nonlocal read_bytes
                read_bytes += sum(
                    len(value.encode() if isinstance(value, str) else value)
                    if isinstance(value, (str, bytes))
                    else len(str(value))
                    for value in row
                )
                if read_bytes > MAX_VERIFY_BYTES:
                    raise busy()
                require_time(deadline)
                return row

            db.row_factory = account
            yield db


def capture(store, group_id: str, deadline: float, *, publications: bool) -> CapturedRows:
    budget = TaskBudget(deadline)
    snapshot = CapturedRows({})
    with grouped_snapshot(store.filename, budget) as db:
        groups, group_size = snapshot.read(
            db, budget, "experiments", "id", group_id, 1, MAX_GROUP_BYTES
        )
        if not groups:
            raise not_found()
        dataset = groups[0][1]
        rows, used = snapshot.read(
            db,
            budget,
            "experiment_receipts",
            "experiment_id",
            group_id,
            1,
            MAX_GROUP_BYTES - group_size,
        )
        integrity(len(rows) == 1, "Experiment receipt is missing.")
        members, _ = snapshot.read(
            db,
            budget,
            "experiment_members",
            "experiment_id",
            group_id,
            16,
            MAX_GROUP_BYTES - group_size - used,
        )
        integrity(len(members) == 16, "Invalid experiment membership.")
        captured = (
            ("datasets", "id", 1),
            ("dataset_observations", "dataset_id", MAX_OBSERVATIONS),
            ("dataset_artifacts", "dataset_id", MAX_INPUT_FIELDS),
            ("dataset_publications", "dataset_id", 1),
        )
        check_input_bounds(db, dataset)
        snapshot.read(
            db,
            budget,
            "qualifications",
            "(dataset_id, algorithm, version)",
            (dataset, *ALG01_METHOD),
            1,
            MAX_CAPTURE_BYTES - snapshot.bytes,
        )
        remaining = MAX_CAPTURE_BYTES - snapshot.bytes
        for table, key, limit in captured:
            _, used = snapshot.read(db, budget, table, key, dataset, limit, remaining)
            remaining -= used
        for _, observation_id in snapshot.rows["dataset_observations"]:
            _, used = snapshot.read(db, budget, "observations", "id", observation_id, 1, remaining)
            remaining -= used
        for _, _, run_id, _ in members:
            rows, size = snapshot.read(
                db,
                budget,
                "processing_runs",
                "id",
                run_id,
                1,
                MAX_MEMBER_BYTES,
                field_bytes=(3, MAX_VIEW_BYTES),
            )
            integrity(len(rows) == 1, "Experiment run is missing.")
            remaining = MAX_MEMBER_BYTES - size
            _, used = snapshot.read(db, budget, "run_events", "run_id", run_id, 3, remaining)
            remaining -= used
            if publications and rows[0][2] == "COMPLETED":
                _, used = snapshot.read(
                    db, budget, "run_artifacts", "run_id", run_id, 32, remaining
                )
                snapshot.read(db, budget, "run_results", "run_id", run_id, 17_000, remaining - used)
            else:
                # Admission and replay require the pin only. The fixed prefix is indexed by run/ref.
                from .attempt_inputs import INPUT_PIN_PREFIX

                if publications:
                    integrity(
                        not db.execute(
                            """SELECT 1 FROM run_artifacts WHERE run_id = ? AND ref NOT LIKE 'int01-inputs:%'
                               UNION ALL
                               SELECT 1 FROM run_results WHERE run_id = ?
                                 AND NOT (kind = 'listExports' OR (kind = 'listEvidence' AND id = 'input-manifest'))
                               LIMIT 1""",
                            (run_id, run_id),
                        ).fetchone(),
                        "A noncompleted member contains scientific publication rows.",
                    )

                pin_rows = db.execute(
                    """SELECT ref FROM run_artifacts WHERE run_id = ? AND ref >= ? AND ref < ? LIMIT 2""",
                    (run_id, INPUT_PIN_PREFIX, INPUT_PIN_PREFIX + "\uffff"),
                ).fetchall()
                integrity(len(pin_rows) == 1, "Invalid input pin inventory.")
                snapshot.read(
                    db,
                    budget,
                    "run_artifacts",
                    "(run_id, ref)",
                    (run_id, pin_rows[0][0]),
                    1,
                    remaining,
                )
    require_time(deadline)
    return snapshot
