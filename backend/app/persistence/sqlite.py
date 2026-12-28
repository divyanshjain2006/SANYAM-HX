"""Local, transactional persistence. The scientific core has no database dependency."""

import hashlib
import os
import re
import sqlite3
import stat
from collections.abc import Iterator, Mapping, Sequence
from contextlib import closing, contextmanager
from pathlib import Path

from backend.app.repositories import RESULT_KEYS, DatasetSnapshot
from backend.app.schemas.contract import get_contract
from backend.app.services.errors import ProblemError
from backend.scientific_core import Record, ScientificBundle, parse_json
from backend.scientific_core.identity import canonical_bytes, recipe_id
from backend.scientific_core.provenance import artifact_bytes, verify_bytes

from .attempt_inputs import (
    ALG01_METHOD,
    INPUT_PIN_PREFIX,
    AttemptInputs,
    AttemptPin,
    checked_qc_ids,
)
from .execution_origin import validate_execution_origin
from .migrations import MIGRATIONS
from .publication import ACQUISITION_PROJECTION, AcquisitionPublication, acquisition_record
from .read_errors import read_connection
from .results import (
    AssociationOutput,
    FingerprintVerifier,
    ScopedFingerprintVerifier,
    prepare_publication,
    same_json,
)

_APPLICATION_ID = 0x53484D58


class StateConflict(RuntimeError):
    """The attempt no longer has the expected state."""


def checksum(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def publication_summary(edges: Sequence[dict], dispositions: Sequence[dict]) -> dict:
    return {
        "association_count": len(edges),
        "eligible_association_count": sum(row["outcome"] == "ELIGIBLE" for row in edges),
        "disposition_count": len(dispositions),
        "unmatched_observation_count": sum(row["state"] == "UNMATCHED" for row in dispositions),
        "unevaluated_observation_count": sum(
            row["state"] == "NOT_EVALUATED" for row in dispositions
        ),
    }


def _admission_rows(run: dict) -> dict[str, list[dict]]:
    metadata = {"run_id": run["run_id"], "data_origin": run["data_origin"]}
    return {
        "listEvidence": [
            {
                **metadata,
                "id": "input-manifest",
                "kind": "INPUT_MANIFEST",
                "artifact": run["manifest"],
                "description": "Immutable registered input manifest.",
            }
        ],
        "listExports": [
            {
                **metadata,
                "format": kind,
                "status": "NOT_IMPLEMENTED",
                "schema_version": run["schema_version"],
                "config_id": run["config_id"],
                "artifact": None,
                "media_type": None,
                "crs": None,
                "unit_note": "No file was generated.",
                "limitations": [],
            }
            for kind in ("CSV", "GEOPACKAGE")
        ],
    }


def _json(value: object) -> str:
    return canonical_bytes(value).decode()


def _revision_ref(dataset_id: str) -> str:
    return f"be01:{dataset_id}:revision"


def _revision_bytes(
    detail: dict, graph: dict, artifacts: dict[str, bytes], publication: dict | None
) -> bytes:
    receipt = {
        "dataset": detail,
        "graph_sha256": checksum(canonical_bytes(graph)),
        "artifacts": {ref: checksum(content) for ref, content in artifacts.items()},
    }
    if publication is not None:
        receipt["publication"] = publication
    return canonical_bytes(receipt)


def _immutable(db: sqlite3.Connection, table: str, identifier: str, values: tuple) -> None:
    # Only fixed table names and fixed column lists are used by registration.
    columns = {"datasets": "id,origin,detail,bundle", "observations": "id,payload"}[table]
    previous = db.execute(f"SELECT {columns} FROM {table} WHERE id = ?", (identifier,)).fetchone()
    if previous is None:
        placeholders = ", ".join("?" for _ in values)
        db.execute(f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", values)
    elif tuple(previous) != values:
        raise ValueError("An immutable identity is already registered with different content.")


class SQLiteStore:
    """A single local database. Every write uses a short explicit transaction."""

    def __init__(self, filename: Path) -> None:
        self.filename = filename.resolve()
        try:
            fd = os.open(self.filename, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            metadata = self.filename.stat()
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_mode & 0o077:
                raise ValueError("The store requires a private, regular database file.") from None
        else:
            os.close(fd)
        # SQLite opens this absolute path, with no URI or shared-memory interpretation.
        with self.transaction(write=True) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            app_id = db.execute("PRAGMA application_id").fetchone()[0]
            if not 0 <= version <= len(MIGRATIONS):
                raise ValueError("The database schema version is unsupported.")
            if app_id != _APPLICATION_ID and (
                app_id != 0 or version != 0 or db.execute("SELECT 1 FROM sqlite_master").fetchone()
            ):
                raise ValueError("The file is not a SANYAM-HX database.")
            for revision, statements in enumerate(MIGRATIONS[version:], version + 1):
                for statement in statements:
                    db.execute(statement)
                db.execute(f"PRAGMA user_version = {revision}")
            if app_id == 0:
                db.execute(f"PRAGMA application_id = {_APPLICATION_ID}")

    @contextmanager
    def transaction(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.filename, timeout=5, isolation_level=None)) as db:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def register(
        self,
        detail: dict,
        admitted: ScientificBundle,
        *,
        acquisition: AcquisitionPublication | None = None,
    ) -> dict:
        """Admit a validated graph with immutable registered membership and provenance."""
        contract = get_contract()
        if not contract.accepts(contract.response_schema("getDataset", 200), detail):
            raise ValueError("Dataset metadata violates the API contract.")
        item = detail["item"]
        bundle = admitted.to_dict()
        if (
            item["data_origin"] != bundle["data_origin"]
            or set(item["product_descriptor_ids"])
            != {p["descriptor_id"] for p in bundle["products"]}
            or (not item["geometry_index_available"] and bundle["geometries"])
            or len({g["observation_id"] for g in bundle["geometries"]}) != len(bundle["geometries"])
        ):
            raise ValueError("Dataset metadata or selected geometry does not match the bundle.")
        manifest = item["manifest"]
        verify_bytes(artifact_bytes(admitted.artifacts, manifest["ref"]), manifest["sha256"])
        for asset in bundle["raw_assets"]:
            content = artifact_bytes(admitted.artifacts, asset["locator"])
            verify_bytes(content, asset["sha256"], size_bytes=asset["size_bytes"])
        # The signed/checksummed upstream artifact keeps its own format. Bind the exact
        # registered membership and every stored byte separately to the immutable dataset ID.
        observations = sorted(bundle.pop("observations"), key=lambda row: row["observation_id"])
        artifacts = dict(admitted.artifacts)
        if item["data_origin"] == "REAL" and acquisition is None:
            raise ValueError("A real dataset requires admitted acquisition provenance.")
        graph = dict(bundle, observations=observations)
        publication = acquisition_record(acquisition, graph, artifacts) if acquisition else None
        if publication is not None and publication["acquisition_scope"] == "PARTIAL_ACQUISITION":
            notice = "Partial acquisition. Scientific coverage and qualification are unavailable."
            detail = {
                "item": dict(item, source_coverage_note=notice),
                "warnings": [*detail["warnings"], {"code": "PARTIAL_EVIDENCE", "message": notice}],
            }
        fields = (item["id"], item["data_origin"], _json(detail), _json(bundle))
        ref = _revision_ref(item["id"])
        if ref in artifacts or any(
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9:._-]*", name) for name in artifacts
        ):
            raise ValueError("The dataset requires local opaque artifact references.")
        artifacts[ref] = _revision_bytes(detail, graph, artifacts, publication)
        receipt = {
            "dataset_id": item["id"],
            "data_origin": item["data_origin"],
            "revision": {"ref": ref, "sha256": checksum(artifacts[ref])},
            "acquisition_scope": publication["acquisition_scope"] if publication else None,
        }
        with self.transaction(write=True) as db:
            exists = db.execute("SELECT 1 FROM datasets WHERE id = ?", (item["id"],)).fetchone()
            _immutable(db, "datasets", item["id"], fields)
            if exists:
                if (
                    self._observations(db, item["id"]) != observations
                    or self._artifacts(db, item["id"]) != artifacts
                ):
                    raise ValueError("Immutable dataset membership or artifact bytes changed.")
                return receipt
            for observation in observations:
                identifier = observation["observation_id"]
                _immutable(db, "observations", identifier, (identifier, _json(observation)))
                db.execute(
                    "INSERT INTO dataset_observations VALUES (?, ?)", (item["id"], identifier)
                )
            db.executemany(
                "INSERT INTO dataset_artifacts VALUES (?, ?, ?)",
                [(item["id"], ref, content) for ref, content in artifacts.items()],
            )
            if publication is not None:
                db.execute(
                    "INSERT INTO dataset_publications VALUES (?, ?, ?, ?)",
                    (
                        item["id"],
                        publication["manifest"]["ref"],
                        publication["acquisition_scope"],
                        _json(publication),
                    ),
                )
        return receipt

    @staticmethod
    def _publication(db: sqlite3.Connection, dataset_id: str) -> dict | None:
        row = db.execute(
            "SELECT payload FROM dataset_publications WHERE dataset_id = ?", (dataset_id,)
        ).fetchone()
        return parse_json(row[0]) if row else None

    def publication(self, dataset_id: str) -> dict | None:
        """Read acquisition provenance without claiming scientific qualification."""
        with self.transaction() as db:
            return self._publication(db, dataset_id)

    @staticmethod
    def _observations(db: sqlite3.Connection, dataset_id: str) -> list[dict]:
        return [
            parse_json(payload)
            for (payload,) in db.execute(
                """SELECT o.payload FROM dataset_observations m
                JOIN observations o ON o.id = m.observation_id
                WHERE m.dataset_id = ? ORDER BY m.observation_id""",
                (dataset_id,),
            )
        ]

    @staticmethod
    def _artifacts(db: sqlite3.Connection, dataset_id: str) -> dict[str, bytes]:
        return dict(
            db.execute(
                "SELECT ref, content FROM dataset_artifacts WHERE dataset_id = ?", (dataset_id,)
            )
        )

    def qualify(self, dataset_id: str, method: tuple[str, str], evidence: dict) -> None:
        """Record an explicit trusted operator decision backed by registered evidence bytes."""
        with self.transaction(write=True) as db:
            publication = self._publication(db, dataset_id)
            if publication is not None and (
                publication.get("projection") != ACQUISITION_PROJECTION
                or publication["acquisition_scope"] != "COMPLETE_RESPONSE_SET"
                or publication["manifest"]["sha256"] == evidence["sha256"]
            ):
                raise ValueError(
                    "Qualification needs complete acquisition and separate scientific evidence."
                )
            content = db.execute(
                "SELECT content FROM dataset_artifacts WHERE dataset_id = ? AND ref = ?",
                (dataset_id, evidence["ref"]),
            ).fetchone()
            if content is None:
                raise ValueError("Qualification evidence is outside the registered dataset.")
            verify_bytes(content[0], evidence["sha256"])
            if publication is not None:
                (origin,) = db.execute(
                    "SELECT origin FROM datasets WHERE id = ?", (dataset_id,)
                ).fetchone()
                if parse_json(content[0]) != {
                    "version": "1",
                    "dataset_id": dataset_id,
                    "data_origin": origin,
                    "algorithm": method[0],
                    "algorithm_version": method[1],
                    "acquisition_manifest_sha256": publication["manifest"]["sha256"],
                    "decision": "QUALIFIED",
                }:
                    raise ValueError(
                        "Scientific qualification evidence is not bound to this dataset and method."
                    )
            key = (dataset_id, *method)
            previous = db.execute(
                "SELECT evidence_ref FROM qualifications WHERE dataset_id = ? AND algorithm = ? AND version = ?",
                key,
            ).fetchone()
            if previous is None:
                db.execute(
                    "INSERT INTO qualifications VALUES (?, ?, ?, ?)", (*key, evidence["ref"])
                )
            elif previous[0] != evidence["ref"]:
                raise ValueError(
                    "This dataset and method already have immutable qualification evidence."
                )

    def qualification(self, dataset_id: str, method: tuple[str, str]) -> dict | None:
        with self.transaction() as db:
            return self._qualification(db, dataset_id, method)

    @staticmethod
    def _qualification(
        db: sqlite3.Connection, dataset_id: str, method: tuple[str, str]
    ) -> dict | None:
        row = db.execute(
            """SELECT q.evidence_ref, a.content FROM qualifications q JOIN dataset_artifacts a
            ON a.dataset_id = q.dataset_id AND a.ref = q.evidence_ref
            LEFT JOIN dataset_publications p ON p.dataset_id = q.dataset_id
            WHERE q.dataset_id = ? AND q.algorithm = ? AND q.version = ?
                AND (p.dataset_id IS NULL OR (
                    p.acquisition_scope = 'COMPLETE_RESPONSE_SET'
                    AND json_extract(p.payload, '$.projection') = ?
                ))""",
            (dataset_id, *method, ACQUISITION_PROJECTION),
        ).fetchone()
        return {"ref": row[0], "sha256": checksum(row[1])} if row else None

    def dataset(self, dataset_id: str, origin: str) -> DatasetSnapshot | None:
        with self.transaction() as db:
            row = db.execute(
                "SELECT detail, bundle FROM datasets WHERE id = ? AND origin = ?",
                (dataset_id, origin),
            ).fetchone()
            if row is None:
                return None
            detail, bundle = map(parse_json, row)
            observations = self._observations(db, dataset_id)
        return DatasetSnapshot(
            detail,
            observations,
            {item["descriptor_id"]: item for item in bundle["products"]},
            {item["record_id"]: item for item in bundle["source_records"]},
            {item["observation_id"]: item for item in bundle["geometries"]},
        )

    def resolution_inputs(
        self, dataset_id: str, method: tuple[str, str]
    ) -> tuple[DatasetSnapshot, dict, bool, ScientificBundle] | None:
        """Read verified inputs, revision and qualification in one snapshot."""
        with read_connection(self.filename, timeout=0.1) as db:
            db.execute("BEGIN")
            snapshot = self._resolution_inputs(db, dataset_id, method)
        if snapshot is None:
            return None
        dataset, revision, qualification, verified = snapshot
        return dataset, revision, qualification is not None, verified

    def _resolution_inputs(
        self, db: sqlite3.Connection, dataset_id: str, method: tuple[str, str]
    ) -> tuple[DatasetSnapshot, dict, dict | None, ScientificBundle] | None:
        row = db.execute(
            "SELECT detail FROM datasets WHERE id = ? AND origin = 'SYNTHETIC'",
            (dataset_id,),
        ).fetchone()
        if row is None:
            return None
        detail = parse_json(row[0])
        verified = self._inputs(db, dataset_id)
        bundle = verified.to_dict()
        if (
            detail["item"]["id"] != dataset_id
            or detail["item"]["data_origin"] != "SYNTHETIC"
            or bundle["data_origin"] != "SYNTHETIC"
        ):
            raise ValueError("Dataset origin or identity disagrees with the read scope.")
        ref = _revision_ref(dataset_id)
        revision = {"ref": ref, "sha256": checksum(verified.artifacts[ref])}
        qualification = self._qualification(db, dataset_id, method)
        if qualification is not None:
            verify_bytes(verified.artifacts[qualification["ref"]], qualification["sha256"])
        elif db.execute(
            "SELECT 1 FROM qualifications WHERE dataset_id = ? AND algorithm = ? AND version = ?",
            (dataset_id, *method),
        ).fetchone():
            raise ValueError("Stored qualification disagrees with its admitted evidence.")
        dataset = DatasetSnapshot(
            detail,
            bundle["observations"],
            {item["descriptor_id"]: item for item in bundle["products"]},
            {item["record_id"]: item for item in bundle["source_records"]},
            {item["observation_id"]: item for item in bundle["geometries"]},
        )
        return dataset, revision, qualification, verified

    def inputs(self, dataset_id: str) -> ScientificBundle:
        """Reload and verify the exact persisted graph before an adapter runs."""
        with self.transaction() as db:
            return self._inputs(db, dataset_id)

    def _inputs(self, db: sqlite3.Connection, dataset_id: str) -> ScientificBundle:
        detail, payload = db.execute(
            "SELECT detail, bundle FROM datasets WHERE id = ?", (dataset_id,)
        ).fetchone()
        bundle = parse_json(payload)
        bundle["observations"] = self._observations(db, dataset_id)
        artifacts = self._artifacts(db, dataset_id)
        publication = self._publication(db, dataset_id)
        revision_ref = _revision_ref(dataset_id)
        revision = artifacts.pop(revision_ref)
        if revision != _revision_bytes(parse_json(detail), bundle, artifacts, publication):
            raise ValueError("Stored inputs do not match their registered revision.")
        return ScientificBundle(bundle, artifacts | {revision_ref: revision})

    def attempt_inputs(self, run_id: str) -> AttemptInputs:
        """Resolve scientific inputs by attempt, including the durable INT-01 selection."""
        with self.transaction() as db:
            row = db.execute("SELECT view FROM processing_runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise ValueError("Unknown processing attempt.")
            return self._attempt_inputs(db, parse_json(row[0]))

    def _attempt_inputs(
        self,
        db: sqlite3.Connection,
        view: dict,
        *,
        bundle: ScientificBundle | None = None,
    ) -> AttemptInputs:
        if bundle is None:
            bundle = self._inputs(db, view["dataset_id"])
        run = view["run"]
        entries = run["inputs"]
        config = view["configuration"]
        scoped = (config["algorithm"], config["algorithm_version"]) == ALG01_METHOD
        pin = None
        if scoped:
            pins = [
                entry
                for entry in entries
                if entry["ref"].startswith(INPUT_PIN_PREFIX)
                and entry["ref"] not in bundle.artifacts
            ]
            if len(pins) != 1:
                raise ValueError("The attempt has an unexpected INT-01 input pin.")
            entry = pins[0]
            ref = entry["ref"]
            row = db.execute(
                "SELECT content FROM run_artifacts WHERE run_id = ? AND ref = ?",
                (run["run_id"], ref),
            ).fetchone()
            if row is None:
                raise ValueError("The attempt input pin cannot be resolved uniquely.")
            verify_bytes(row[0], entry["sha256"])
            pin = AttemptPin.from_bytes(row[0])
            revision_ref = _revision_ref(view["dataset_id"])
            if (
                pin.artifact != entry
                or pin.dataset_id != view["dataset_id"]
                or pin.revision_ref != revision_ref
                or pin.revision not in entries
                or pin.qc_ids != checked_qc_ids(bundle, pin.qc_ids)
            ):
                raise ValueError(
                    "The input pin disagrees with the admitted revision or QC selection."
                )
        resolved = AttemptInputs(bundle, pin)
        artifacts = dict(bundle.artifacts) | resolved.evidence()
        for entry in entries:
            verify_bytes(artifact_bytes(artifacts, entry["ref"]), entry["sha256"])
        return resolved

    def revision(self, dataset_id: str) -> dict:
        ref = _revision_ref(dataset_id)
        with self.transaction() as db:
            (content,) = db.execute(
                "SELECT content FROM dataset_artifacts WHERE dataset_id = ? AND ref = ?",
                (dataset_id, ref),
            ).fetchone()
        return {"ref": ref, "sha256": checksum(content)}

    def datasets(self, origin: str) -> list[dict]:
        with self.transaction() as db:
            return [
                parse_json(detail)["item"]
                for (detail,) in db.execute(
                    "SELECT detail FROM datasets WHERE origin = ? ORDER BY id", (origin,)
                )
            ]

    def qualified_synthetic(self) -> set[tuple[str, str, str]]:
        with self.transaction() as db:
            return set(
                db.execute(
                    """SELECT q.dataset_id, q.algorithm, q.version FROM qualifications q
                JOIN datasets d ON q.dataset_id = d.id
                LEFT JOIN dataset_publications p ON p.dataset_id = q.dataset_id
                WHERE d.origin = 'SYNTHETIC' AND (p.dataset_id IS NULL OR (
                    p.acquisition_scope = 'COMPLETE_RESPONSE_SET'
                    AND json_extract(p.payload, '$.projection') = ?
                ))""",
                    (ACQUISITION_PROJECTION,),
                )
            )

    @staticmethod
    def _receipt(db: sqlite3.Connection, binding: tuple, digest: str) -> dict | None:
        previous = db.execute(
            """SELECT request_digest, receipt FROM idempotency_records
            WHERE caller_scope = ? AND route = ? AND key_digest = ?""",
            binding,
        ).fetchone()
        if previous is None:
            return None
        if previous[0] != digest:
            raise ProblemError("IDEMPOTENCY_CONFLICT", "The key is bound to another submission.")
        return parse_json(previous[1])

    def replay(self, scope: str, key: str, digest: str) -> dict | None:
        with self.transaction() as db:
            return self._receipt(db, (scope, "submitRun", checksum(key.encode())), digest)

    def admit(
        self,
        scope: str,
        key: str,
        digest: str,
        view: dict,
        label: str | None,
        *,
        input_pin: AttemptPin | None = None,
    ) -> dict:
        binding = (scope, "submitRun", checksum(key.encode()))
        receipt = self._validate_admission(view, input_pin)
        with self.transaction(write=True) as db:
            previous = self._receipt(db, binding, digest)
            if previous is not None:
                return previous
            self._insert_admission(db, view, label, input_pin, receipt=receipt)
            db.execute(
                "INSERT INTO idempotency_records VALUES (?, ?, ?, ?, ?, ?)",
                (*binding, digest, receipt["run_id"], _json(receipt)),
            )
        return receipt

    @staticmethod
    def _validate_admission(view: dict, input_pin: AttemptPin | None) -> dict:
        run = view["run"]
        receipt = {
            "run_id": run["run_id"],
            "status": "PLANNED",
            "submitted_at": run["created_at"],
            "data_origin": run["data_origin"],
        }
        contract = get_contract()
        Record("ProcessingRun", run)
        if (
            run["status"] != "PLANNED"
            or not contract.accepts(contract.response_schema("getRun", 200), view)
            or not contract.accepts(contract.response_schema("submitRun", 202), receipt)
        ):
            raise ValueError("Cannot admit an invalid run or acceptance receipt.")
        config = view["configuration"]
        scoped = (config["algorithm"], config["algorithm_version"]) == ALG01_METHOD
        validate_execution_origin(view)
        if scoped != (input_pin is not None):
            raise ValueError("INT-01 admission requires an input pin.")
        if input_pin is not None and (
            input_pin.dataset_id != view["dataset_id"]
            or input_pin.artifact not in run["inputs"]
            or input_pin.revision not in run["inputs"]
        ):
            raise ValueError("The input pin disagrees with the admission.")
        return receipt

    def _insert_admission(
        self,
        db: sqlite3.Connection,
        view: dict,
        label: str | None,
        input_pin: AttemptPin | None,
        *,
        bundle: ScientificBundle | None = None,
        receipt: dict | None = None,
    ) -> dict:
        if receipt is None:
            receipt = self._validate_admission(view, input_pin)
        run = view["run"]
        db.execute(
            "INSERT INTO processing_runs VALUES (?, ?, ?, ?, ?)",
            (run["run_id"], view["dataset_id"], "PLANNED", _json(view), label),
        )
        if input_pin is not None:
            db.execute(
                "INSERT INTO run_artifacts VALUES (?, ?, ?)",
                (run["run_id"], input_pin.artifact["ref"], input_pin.to_bytes()),
            )
            self._attempt_inputs(db, view, bundle=bundle)
        db.execute(
            "INSERT INTO run_events VALUES (?, ?, ?)",
            (run["run_id"], "PLANNED", run["created_at"]),
        )
        self._insert_results(db, view, _admission_rows(run))
        return receipt

    @staticmethod
    def _insert_results(db: sqlite3.Connection, view: dict, rows: dict[str, list[dict]]) -> None:
        for kind, values in rows.items():
            (identifier,) = RESULT_KEYS[kind]
            for row in values:
                first = row.get("modis_observation_id", row.get("observation_id"))
                db.execute(
                    "INSERT INTO run_results VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        view["run"]["run_id"],
                        view["dataset_id"],
                        kind,
                        row[identifier],
                        _json(row),
                        first,
                        row.get("viirs_observation_id"),
                    ),
                )

    def run(self, run_id: str) -> dict | None:
        with self.transaction() as db:
            row = db.execute("SELECT view FROM processing_runs WHERE id = ?", (run_id,)).fetchone()
        return parse_json(row[0]) if row else None

    def read_run(
        self, run_id: str, operation: str | None = None
    ) -> tuple[dict, Sequence[dict]] | None:
        """Read public metadata and results from one SQLite snapshot."""
        with self.transaction() as db:
            stored = db.execute(
                "SELECT dataset_id, status, view FROM processing_runs WHERE id = ?", (run_id,)
            ).fetchone()
            if stored is None:
                return None
            dataset_id, status, payload = stored
            view = parse_json(payload)
            run = view["run"]
            if (
                run_id != run["run_id"]
                or dataset_id != view["dataset_id"]
                or status != run["status"]
            ):
                raise ValueError("Run metadata disagrees with its durable identity.")
            if run["data_origin"] != "SYNTHETIC":
                return None
            validate_execution_origin(view)
            config = view["configuration"]
            algorithm, version = ALG01_METHOD
            if status == "COMPLETED" and (
                (config["algorithm"], config["algorithm_version"]) == ALG01_METHOD
                or run["algorithm_versions"].get(algorithm) == version
            ):
                rows = self._verify_completed_publication(db, view)
                return view, rows.get(operation, ())
            return view, self._result_rows(db, operation, run_id) if operation else ()

    def _verify_completed_publication(
        self,
        db: sqlite3.Connection,
        view: dict,
        *,
        bundle: ScientificBundle | None = None,
        result_payloads: Mapping[str, Sequence[str]] | None = None,
    ) -> dict[str, list[dict]]:
        run = view["run"]
        run_id = run["run_id"]
        qualification = self._qualification(db, view["dataset_id"], ALG01_METHOD)
        if (
            run["recipe_id"] != recipe_id(run)
            or qualification is None
            or not any(same_json(qualification, entry) for entry in run["inputs"])
            or not same_json(run["algorithm_versions"], {ALG01_METHOD[0]: ALG01_METHOD[1]})
            or run.get("execution_parameters", {}).get("publication_profile") != "verified-method"
        ):
            raise ValueError("Completed publication disagrees with its admitted recipe.")

        admitted = self._attempt_inputs(db, view, bundle=bundle)
        pin = admitted.pin
        if pin is None:
            raise ValueError("Verified publication requires pinned inputs.")
        stored = dict(
            db.execute("SELECT ref, content FROM run_artifacts WHERE run_id = ?", (run_id,))
        )
        for entry in run["outputs"]:
            verify_bytes(artifact_bytes(stored, entry["ref"]), entry["sha256"])
        envelope = parse_json(artifact_bytes(stored, f"{run_id}:scientific-result"))
        output = AssociationOutput(
            envelope["candidate_associations"], envelope["dispositions"], envelope["provenance"]
        )
        expected_view = {**view, "run": run.copy()}
        # Completion already verified the method fingerprint. Readback checks that the
        # output still agrees with that immutable pin, without running the method again.
        expected, artifacts = prepare_publication(
            expected_view,
            admitted.bundle,
            output,
            lambda _bundle, _config: pin.fingerprint,
            attempt_evidence=admitted.evidence(),
            qc_ids=pin.qc_ids,
        )
        summary = publication_summary(expected["listAssociations"], expected["listDispositions"])
        if (
            stored != admitted.evidence() | artifacts
            or not same_json(run["outputs"], expected_view["run"]["outputs"])
            or not same_json(view["summary"], summary)
        ):
            raise ValueError("Stored publication disagrees with its canonical result.")
        initial = _admission_rows(run)
        expected["listEvidence"] = initial["listEvidence"] + expected["listEvidence"]
        expected["listExports"] = initial["listExports"]
        for kind, rows in expected.items():
            (identifier,) = RESULT_KEYS[kind]
            actual = (
                self._result_rows(db, kind, run_id)
                if result_payloads is None
                else [parse_json(payload) for payload in result_payloads.get(kind, ())]
            )
            if not same_json(actual, sorted(rows, key=lambda row: row[identifier])):
                raise ValueError("Stored result rows disagree with their canonical publication.")
            expected[kind] = actual
        return expected

    def pending(self, limit: int, *, after: str = "") -> tuple[str, ...]:
        """Return a bounded batch of durable jobs before an independent claim."""
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("The pending batch must contain between 1 and 200 jobs.")
        with self.transaction() as db:
            return tuple(
                row[0]
                for row in db.execute(
                    "SELECT id FROM processing_runs WHERE status = 'PLANNED' AND id > ? AND NOT EXISTS (SELECT 1 FROM experiment_members m WHERE m.run_id = processing_runs.id) ORDER BY id LIMIT ?",
                    (after, limit),
                )
            )

    def results(self, operation: str, run_id: str) -> Sequence[dict]:
        with self.transaction() as db:
            return self._result_rows(db, operation, run_id)

    @staticmethod
    def _result_rows(db: sqlite3.Connection, operation: str, run_id: str) -> list[dict]:
        return [
            parse_json(payload)
            for (payload,) in db.execute(
                "SELECT payload FROM run_results WHERE run_id = ? AND kind = ? ORDER BY id",
                (run_id, operation),
            )
        ]

    @staticmethod
    def _current(db: sqlite3.Connection, run_id: str, previous: str) -> dict:
        current = db.execute("SELECT view FROM processing_runs WHERE id = ?", (run_id,)).fetchone()
        if current is None or (view := parse_json(current[0]))["run"]["status"] != previous:
            raise StateConflict("The attempt is no longer in the expected state.")
        return view

    @staticmethod
    def _write_transition(db: sqlite3.Connection, view: dict) -> None:
        run = view["run"]
        run_id, state = run["run_id"], run["status"]
        at = run["started_at"] if state == "RUNNING" else run["finished_at"]
        Record("ProcessingRun", run)
        contract = get_contract()
        if not contract.accepts(contract.response_schema("getRun", 200), view):
            raise ValueError("Run view violates the API contract.")
        db.execute(
            "UPDATE processing_runs SET status = ?, view = ? WHERE id = ?",
            (state, _json(view), run_id),
        )
        db.execute("INSERT INTO run_events VALUES (?, ?, ?)", (run_id, state, at))

    @staticmethod
    def _assert_standalone(db: sqlite3.Connection, run_id: str) -> None:
        if db.execute("SELECT 1 FROM experiment_members WHERE run_id = ?", (run_id,)).fetchone():
            raise StateConflict("Grouped attempts require the managed execution fence.")

    def transition(self, previous: str, view: dict) -> None:
        """Commit a lifecycle change with no final publication."""
        run = view["run"]
        if run["status"] == "COMPLETED" or run["outputs"] or view["summary"] is not None:
            raise ValueError("Completion requires a single validated publication.")
        with self.transaction(write=True) as db:
            self._assert_standalone(db, run["run_id"])
            old = self._current(db, run["run_id"], previous)
            mutable = {"status", "started_at", "finished_at", "failures", "missing_reasons"}
            if any(old[k] != view[k] for k in ("dataset_id", "configuration", "warnings")) or {
                k: v for k, v in old["run"].items() if k not in mutable
            } != {k: v for k, v in run.items() if k not in mutable}:
                raise ValueError("Transition cannot replace an immutable run recipe.")
            if previous == "RUNNING" and run["started_at"] != old["run"]["started_at"]:
                raise ValueError("Transition cannot replace the claim timestamp.")
            self._write_transition(db, view)

    def complete(
        self,
        run_id: str,
        finished_at: str,
        output: AssociationOutput,
        *,
        verify_fingerprint: FingerprintVerifier | None = None,
        verify_selected_fingerprint: ScopedFingerprintVerifier | None = None,
    ) -> dict:
        """Atomically derive and publish all projections from one verified method result."""
        with self.transaction(write=True) as db:
            self._assert_standalone(db, run_id)
            return self._complete(
                db,
                run_id,
                finished_at,
                output,
                verify_fingerprint=verify_fingerprint,
                verify_selected_fingerprint=verify_selected_fingerprint,
            )

    def _complete(
        self,
        db: sqlite3.Connection,
        run_id: str,
        finished_at: str,
        output: AssociationOutput,
        *,
        verify_fingerprint: FingerprintVerifier | None = None,
        verify_selected_fingerprint: ScopedFingerprintVerifier | None = None,
        bundle: ScientificBundle | None = None,
    ) -> dict:
        """Publish using the caller's verified revision from this transaction when supplied."""
        view = self._current(db, run_id, "RUNNING")
        run = view["run"]
        validate_execution_origin(view)
        profile = run.get("execution_parameters", {}).get("publication_profile", "synthetic")
        has_verifier = verify_fingerprint is not None or verify_selected_fingerprint is not None
        if profile != ("verified-method" if has_verifier else "synthetic"):
            raise ValueError("Publication does not match the pinned verification profile.")
        config = view["configuration"]
        method = config["algorithm"], config["algorithm_version"]
        qualification = self._qualification(db, view["dataset_id"], method)
        if qualification is None or qualification not in run["inputs"]:
            raise ValueError("Publication requires the pinned dataset qualification.")
        admitted = self._attempt_inputs(db, view, bundle=bundle)
        resolver = verify_fingerprint
        qc_ids: tuple[str, ...] = ()
        if admitted.pin is not None:
            if verify_selected_fingerprint is None or verify_fingerprint is not None:
                raise ValueError("INT-01 completion requires the scoped fingerprint verifier.")
            pin = admitted.pin
            qc_ids = pin.qc_ids

            def verify_pin(bundle: ScientificBundle, config_record: Record) -> tuple[str, str]:
                fingerprint = verify_selected_fingerprint(bundle, config_record, pin.qc_ids)
                if fingerprint != pin.fingerprint:
                    raise ValueError("Method input fingerprint no longer matches the attempt pin.")
                return fingerprint

            resolver = verify_pin
        elif verify_selected_fingerprint is not None:
            raise ValueError("Scoped fingerprint verification requires an attempt input pin.")

        run.update(status="COMPLETED", finished_at=finished_at)
        run["missing_reasons"].pop("/finished_at")
        rows, artifacts = prepare_publication(
            view,
            admitted.bundle,
            output,
            resolver,
            attempt_evidence=admitted.evidence(),
            qc_ids=qc_ids,
        )
        view["summary"] = publication_summary(rows["listAssociations"], rows["listDispositions"])
        self._write_transition(db, view)
        self._insert_results(db, view, rows)
        db.executemany(
            "INSERT INTO run_artifacts VALUES (?, ?, ?)",
            ((run_id, ref, content) for ref, content in artifacts.items()),
        )
        return view
