"""Admission and verified inspection for the fixed ALG-01 experiment profile."""

from collections.abc import Callable
from os import getpid
from threading import Lock
from time import monotonic
from uuid import uuid4

from backend.app.persistence.attempt_inputs import ALG01_METHOD, AttemptPin
from backend.app.persistence.experiments import (
    CELLS,
    SCOPE,
    TERMINAL,
    InputLimit,
    assignment,
    capture,
    cell_configuration,
    check_input_bounds,
    digest,
    grouped_running,
    integrity,
    location,
    recipe,
    request_identity,
    stored_bytes,
    verify_registry,
)
from backend.app.persistence.grouped_budget import (
    ADMISSION_SECONDS,
    CAPTURE_SECONDS,
    INSPECTION_SECONDS,
    LOW_WATER,
    MAX_ACTIVE,
    MAX_GROUP_BYTES,
    MAX_NONTERMINAL,
    MAX_RESPONSE_BYTES,
    MAX_RETAINED,
    VERIFY_SECONDS,
    CommitUncertain,
    StorePermit,
    TaskBudget,
    arm_intent,
    busy,
    clear_intent,
    grouped_snapshot,
    grouped_writer,
    nonqueued,
    read_intent,
    require_time,
)
from backend.app.persistence.read_errors import translate_read_errors
from backend.app.persistence.sqlite import checksum
from backend.app.schemas.contract import get_contract
from backend.scientific_core import parse_json
from backend.scientific_core.identity import canonical_bytes

from .errors import ProblemError, not_found
from .execution import Execution

_LOCAL_INVOCATION = uuid4().hex


def lifecycle(states: list[str]) -> str:
    kinds = set(states)
    if kinds == {"PLANNED"}:
        return "PLANNED"
    if not kinds <= TERMINAL:
        return "RUNNING"
    completed = states.count("COMPLETED")
    if completed == len(CELLS):
        return "COMPLETED"
    if completed:
        return "PARTIAL"
    return "FAILED" if "FAILED" in kinds else "ABORTED"


class Experiments:
    """Single trusted HTTP instance with process-wide nonqueued builder and reader slots."""

    def __init__(
        self,
        execution: Execution,
        permit: StorePermit,
        *,
        available_bytes: Callable[[], int],
        admit_allowed: Callable[[], bool],
        claim_owner_alive: Callable[[dict], bool] | None = None,
        admission_owner: dict | None = None,
        register_admission_owner: Callable[[dict], None] | None = None,
        prove_admission_owner: Callable[[dict], None] | None = None,
    ) -> None:
        self.execution = execution
        self.store = execution.store
        self.permit = permit
        self.available_bytes = available_bytes
        self.admit_allowed = admit_allowed
        self.claim_owner_alive = claim_owner_alive
        self.admission_owner = admission_owner or {
            "boot": "offline",
            "invocation": f"{getpid()}:{_LOCAL_INVOCATION}",
        }
        self.register_admission_owner = register_admission_owner
        self.prove_admission_owner = prove_admission_owner
        self._builder = Lock()
        self._inspection = Lock()

    def _visible(self, db, dataset: str) -> None:
        if dataset in self.execution.repository.fixture_ids:
            raise not_found()
        if not db.execute(
            "SELECT 1 FROM datasets WHERE id = ? AND origin = 'SYNTHETIC'",
            (dataset,),
        ).fetchone():
            raise not_found()

    @staticmethod
    def _receipt_key(db, key_digest: str):
        return db.execute(
            "SELECT experiment_id, request_digest FROM experiment_receipts "
            "WHERE scope = ? AND key_digest = ?",
            (SCOPE, key_digest),
        ).fetchone()

    def _admission_writer(self, budget):
        return grouped_writer(self.store.filename, self.permit, budget, settle="admission")

    def recover_admission(
        self, deadline: float | TaskBudget, *, expected: dict | None = None
    ) -> None:
        """Verify the old scoped outcome under a fresh writer barrier before reopening."""
        try:
            with translate_read_errors(storage_full=True), self._admission_writer(deadline) as db:
                intent = read_intent(db, "admission")
                if intent is None:
                    if expected is not None:
                        raise busy()
                    return
                if expected is not None:
                    integrity(intent == expected, "The pending admission changed.")
                integrity(intent["scope"] == SCOPE, "The pending admission has an invalid scope.")
                self.available_bytes()  # Recheck the registered store before accepting an outcome.
                if self.prove_admission_owner is not None:
                    self.prove_admission_owner(intent["owner"])
                elif intent["owner"] != self.admission_owner:
                    raise busy()
                group, request = intent["group"], intent["request"]
                found = self._receipt_key(db, intent["key"])
                if found is None:
                    integrity(expected is None, "An acknowledged admission has no receipt.")
                    runs = intent["runs"]
                    integrity(
                        isinstance(runs, list) and len(runs) == len(CELLS),
                        "The scoped admission has no exact run inventory.",
                    )
                    placeholders = ", ".join("?" for _ in runs)
                    remnants = db.execute(
                        f"""SELECT 1 FROM experiments WHERE id = ?
                           UNION ALL SELECT 1 FROM experiment_members WHERE experiment_id = ?
                           UNION ALL SELECT 1 FROM experiment_receipts WHERE experiment_id = ?
                           UNION ALL SELECT 1 FROM processing_runs WHERE id IN ({placeholders})
                           LIMIT 1""",
                        (group, group, group, *runs),
                    ).fetchone()
                    integrity(
                        remnants is None, "An absent scoped receipt has partial admission rows."
                    )
                else:
                    integrity(
                        found == (group, request),
                        "The settled scoped receipt has a different binding.",
                    )
                    stored = db.execute(
                        """SELECT g.dataset_id, g.assignment_sha256, r.receipt, r.location
                           FROM experiments g JOIN experiment_receipts r ON r.experiment_id = g.id
                           WHERE g.id = ?""",
                        (group,),
                    ).fetchone()
                    integrity(
                        stored is not None
                        and stored[1] == intent["assignment"]
                        and checksum(stored[2]) == intent["receipt"]
                        and stored[3] == location(group),
                        "The settled receipt or assignment changed.",
                    )
                    if expected is None:
                        bundle = self.store._inputs(db, stored[0])
                        _, _, views = verify_registry(db, group, self.store, bundle)
                        integrity(
                            [view["run"]["run_id"] for view in views] == intent["runs"],
                            "The settled run inventory changed.",
                        )
                clear_intent(db, "admission", intent)
        except CommitUncertain:
            # The outcome was already selected before clearance was authorized.
            raise busy() from None

    def _replay(self, existing, request_digest, deadline):
        rows = capture(self.store, existing[0], deadline, publications=False)
        with rows.detached(deadline) as db:
            dataset = db.execute(
                "SELECT dataset_id FROM experiments WHERE id = ?", (existing[0],)
            ).fetchone()[0]
            bundle = self.store._inputs(db, dataset)
            receipt, manifest, _ = verify_registry(db, existing[0], self.store, bundle)
        integrity(
            existing[1] == digest(request_identity(manifest)),
            "Receipt binding changed during replay.",
        )
        if existing[1] != request_digest:
            raise ProblemError("IDEMPOTENCY_CONFLICT", "The key is bound to another submission.")
        return self._render("submitExperiment", 202, receipt, deadline)

    def _plan(self, body: dict, deadline: float):
        integrity(len(CELLS) == len(set(CELLS)) == 16, "Invalid fixed experiment grid.")
        dataset_id = body["dataset_id"]
        with grouped_snapshot(self.store.filename, TaskBudget(deadline)) as db:
            try:
                check_input_bounds(db, dataset_id)
            except InputLimit as error:
                raise ProblemError("INVALID_PARAMETER", str(error)) from None
            pinned = self.store._resolution_inputs(db, dataset_id, ALG01_METHOD)
        if pinned is None:
            raise not_found()
        snapshot, revision, qualification, bundle = pinned
        if revision != body["dataset_revision"]:
            raise ProblemError("INVALID_PARAMETER", "The supplied dataset revision is stale.")
        method = self.execution.methods.get(ALG01_METHOD)
        if qualification is None or method is None or not method.ready:
            raise ProblemError("CAPABILITY_UNAVAILABLE", "Numerical execution is unavailable.")
        assert method.qc_exclusion_ids is not None
        manifest_ref = snapshot.detail["item"]["manifest"]
        inputs = list(
            dict.fromkeys(entry["ref"] for entry in (manifest_ref, revision, qualification))
        )
        by_ref = {entry["ref"]: entry for entry in (manifest_ref, revision, qualification)}
        views, pins, cells = [], [], []
        for ordinal, (distance, delta) in enumerate(CELLS, 1):
            require_time(deadline)
            config = parse_json(cell_configuration(distance, delta))
            config = self.execution.configurations.submission(
                snapshot, config, available_in_snapshot=True
            )
            qc_ids, fingerprint = self.execution._prepare_alg01_inputs(
                method,
                bundle,
                config,
                method.qc_exclusion_ids,
            )
            pin = AttemptPin(dataset_id, revision["ref"], revision["sha256"], qc_ids, fingerprint)
            view = self.execution._admission_view(
                dataset_id,
                "SYNTHETIC",
                config,
                method,
                manifest_ref,
                [*(by_ref[ref] for ref in inputs), pin.artifact],
            )
            views.append(view)
            pins.append(pin)
            cells.append(
                {
                    "ordinal": ordinal,
                    "config_id": config["config_id"],
                    "distance_m": distance,
                    "time_s": delta,
                    "input_fingerprint": {"encoding": fingerprint[0], "sha256": fingerprint[1]},
                }
            )
        manifest = {
            **body,
            "version": "alg01-sensitivity-experiment-v1",
            "data_origin": "SYNTHETIC",
            "dataset_manifest": manifest_ref,
            "qualification": qualification,
            "method": {
                "algorithm": method.algorithm,
                "version": method.version,
                "source_commit": method.source_commit,
                "dependency_versions": dict(method.dependency_versions),
            },
            "selected_qc_ids": list(pins[0].qc_ids),
            "cells": cells,
        }
        return manifest, views, pins, bundle, method

    def _capacity(self, db):
        if not self.admit_allowed() or self.available_bytes() < LOW_WATER:
            raise busy()
        (payload,) = db.execute(
            "SELECT active_claim FROM experiment_control WHERE id = 1"
        ).fetchone()
        running = grouped_running(db)
        if payload is None:
            if running:
                raise busy()
        else:
            active = parse_json(payload)
            claim = active["claim"]
            if (
                active["cancelled"]
                or running != [claim["run_id"]]
                or self.claim_owner_alive is None
                or not self.claim_owner_alive(claim["worker"])
            ):
                raise busy()
        groups = db.execute("SELECT count(*) FROM experiments").fetchone()[0]
        active, runs = db.execute(
            """SELECT count(DISTINCT m.experiment_id), count(*) FROM experiment_members m
               JOIN processing_runs r ON r.id = m.run_id WHERE r.status IN ('PLANNED','RUNNING')"""
        ).fetchone()
        if groups >= MAX_RETAINED or active >= MAX_ACTIVE or runs + len(CELLS) > MAX_NONTERMINAL:
            raise busy()

    def admit(self, body: dict, key: str, *, deadline: float | None = None) -> tuple[bytes, str]:
        if deadline is None:
            deadline = monotonic() + ADMISSION_SECONDS
        require_time(deadline)
        key_digest, request_digest = checksum(key.encode()), digest(body)
        with grouped_snapshot(self.store.filename, TaskBudget(deadline)) as db:
            self._visible(db, body["dataset_id"])
            existing = self._receipt_key(db, key_digest)
            pending = db.execute(
                "SELECT pending_admission IS NOT NULL FROM experiment_control WHERE id = 1"
            ).fetchone() == (1,)
        if existing:
            return self._replay(existing, request_digest, deadline), location(existing[0])
        with nonqueued(self._builder):
            if pending:
                self.recover_admission(deadline)
                # This request encountered an unresolved writer. A subsequent
                # admission must start from the normal capacity and key checks.
                raise busy()
            # An empty read snapshot cannot resolve a prior writer. Acquire the
            # registered permit and a fresh SQLite write reservation first.
            try:
                with (
                    translate_read_errors(storage_full=True),
                    grouped_writer(
                        self.store.filename, self.permit, deadline, read_only=True
                    ) as db,
                ):
                    existing = self._receipt_key(db, key_digest)
                    if existing is None:
                        self._capacity(db)
            except CommitUncertain:
                raise busy() from None
            if existing:
                return self._replay(existing, request_digest, deadline), location(existing[0])
            manifest, views, pins, bundle, method = self._plan(body, deadline)
            group_id = "experiment:" + str(uuid4())
            submitted = self.execution.clock()
            receipt = {
                "experiment_id": group_id,
                "recipe_id": recipe(manifest),
                "submitted_at": submitted,
                "data_origin": "SYNTHETIC",
                "status": "PLANNED",
                "member_count": len(CELLS),
            }
            encoded = self._render("submitExperiment", 202, receipt, deadline)
            uri = location(group_id)
            manifest_bytes = canonical_bytes(manifest)
            assignment_bytes = canonical_bytes(assignment(manifest, receipt, views))
            anchor = checksum(assignment_bytes)
            intent = {
                "scope": SCOPE,
                "key": key_digest,
                "request": request_digest,
                "group": group_id,
                "owner": self.admission_owner,
                "assignment": anchor,
                "receipt": checksum(encoded),
                "runs": [view["run"]["run_id"] for view in views],
            }
            budget = TaskBudget(deadline)
            armed = False
            try:
                with (
                    translate_read_errors(storage_full=True),
                    grouped_writer(self.store.filename, self.permit, budget) as db,
                ):
                    existing = self._receipt_key(db, key_digest)
                    if existing is None:
                        self._capacity(db)
                        if self.register_admission_owner is not None:
                            self.register_admission_owner(self.admission_owner)
                        arm_intent(db, "admission", intent)
                if existing:
                    return self._replay(existing, request_digest, deadline), location(existing[0])
                armed = True
                with (
                    translate_read_errors(storage_full=True),
                    self._admission_writer(budget) as db,
                ):
                    integrity(
                        read_intent(db, "admission") == intent, "The admission fence changed."
                    )
                    existing = self._receipt_key(db, key_digest)
                    if existing is None:
                        dataset = manifest["dataset_id"]
                        self._capacity(db)
                        if self.execution.methods.get(ALG01_METHOD) is not method:
                            raise busy()
                        pinned = self.store._qualification(db, dataset, ALG01_METHOD)
                        revision = manifest["dataset_revision"]
                        revision_bytes = db.execute(
                            """SELECT a.content FROM dataset_artifacts a JOIN datasets d ON d.id = a.dataset_id
                               WHERE d.id = ? AND d.origin = 'SYNTHETIC' AND a.ref = ?""",
                            (dataset, revision["ref"]),
                        ).fetchone()
                        if (
                            pinned != manifest["qualification"]
                            or revision_bytes is None
                            or (checksum(revision_bytes[0]) != revision["sha256"])
                        ):
                            raise busy()
                        db.execute(
                            "INSERT INTO experiments VALUES (?, ?, ?, ?, ?, ?)",
                            (
                                group_id,
                                dataset,
                                submitted,
                                manifest_bytes,
                                assignment_bytes,
                                anchor,
                            ),
                        )
                        for ordinal, (view, pin) in enumerate(zip(views, pins, strict=True), 1):
                            self.store._insert_admission(db, view, None, pin, bundle=bundle)
                            db.execute(
                                "INSERT INTO experiment_members VALUES (?, ?, ?, ?)",
                                (
                                    group_id,
                                    ordinal,
                                    view["run"]["run_id"],
                                    view["configuration"]["config_id"],
                                ),
                            )
                        db.execute(
                            "INSERT INTO experiment_receipts VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (SCOPE, key_digest, request_digest, group_id, anchor, encoded, uri),
                        )
                        size = sum(
                            stored_bytes(db, table, column, group_id)
                            for table, column in (
                                ("experiments", "id"),
                                ("experiment_receipts", "experiment_id"),
                                ("experiment_members", "experiment_id"),
                            )
                        )
                        if size > MAX_GROUP_BYTES:
                            raise busy()
                        verify_registry(db, group_id, self.store, bundle)
            except CommitUncertain:
                # The durable intent stays visible across close and process death.
                raise busy() from None
            except Exception:
                # A pre-COMMIT failure rolled back. Verify absence before opening
                # the gate, preserving the original transport/scientific error.
                if armed:
                    try:
                        self.recover_admission(deadline)
                    except ProblemError:
                        pass
                raise
            self.recover_admission(budget, expected=intent)
            require_time(deadline)
            return encoded, uri

    def inspect(self, group_id: str) -> bytes:
        with nonqueued(self._inspection):
            opened = monotonic()
            rows = capture(self.store, group_id, opened + CAPTURE_SECONDS, publications=True)
            deadline = min(opened + INSPECTION_SECONDS, monotonic() + VERIFY_SECONDS)
            with rows.detached(deadline) as db:
                dataset = db.execute(
                    "SELECT dataset_id FROM experiments WHERE id = ?", (group_id,)
                ).fetchone()[0]
                bundle = self.store._inputs(db, dataset)
                receipt, manifest, views = verify_registry(db, group_id, self.store, bundle)
                members = []
                states = []
                for ordinal, view in enumerate(views, 1):
                    require_time(deadline)
                    run = view["run"]
                    run_id, status = run["run_id"], run["status"]
                    states.append(status)
                    result = None
                    if status == "COMPLETED":
                        self.store._verify_completed_publication(
                            db,
                            view,
                            bundle=bundle,
                            result_payloads=rows.result_payloads(run_id, dataset),
                        )
                        [result] = [
                            item
                            for item in run["outputs"]
                            if item["ref"] == f"{run_id}:scientific-result"
                        ]
                    members.append(
                        {
                            "ordinal": ordinal,
                            "run_id": run_id,
                            "run_status": status,
                            "result_state": "VERIFIED"
                            if result
                            else "UNAVAILABLE"
                            if status in TERMINAL
                            else "PENDING",
                            "scientific_result": result,
                        }
                    )
            response = {key: value for key, value in receipt.items() if key != "member_count"}
            response.update(status=lifecycle(states), manifest=manifest, members=members)
            return self._render("getExperiment", 200, response, deadline)

    @staticmethod
    def _render(operation: str, status: int, value: dict, deadline: float) -> bytes:
        require_time(deadline)
        contract = get_contract()
        integrity(
            contract.accepts(contract.response_schema(operation, status), value),
            "Experiment response violates the contract.",
        )
        data = canonical_bytes(value)
        if len(data) > MAX_RESPONSE_BYTES:
            raise busy()
        require_time(deadline)
        return data
