"""Fenced execution and restart settlement for the grouped sensitivity worker."""

from dataclasses import asdict, dataclass
from time import monotonic
from collections.abc import Callable
from typing import Protocol
from uuid import uuid4

from backend.app.persistence.attempt_inputs import ALG01_METHOD, effective_configuration
from backend.app.persistence.experiments import (
    grouped_running,
    integrity,
    stored_bytes,
    verify_registry,
)
from backend.app.persistence.grouped_budget import (
    CLAIM_HEADROOM,
    COMPUTE_SECONDS,
    INVOCATION_SECONDS,
    LOW_WATER,
    MAX_CLAIMS,
    MEMBER_PREP_SECONDS,
    PUBLICATION_SECONDS,
    CommitUncertain,
    StorePermit,
    TaskBudget,
    arm_intent,
    busy,
    clear_intent,
    grouped_snapshot,
    grouped_writer,
    read_intent,
    require_time,
)
from backend.app.persistence.read_errors import translate_read_errors
from backend.app.persistence.results import AssociationOutput
from backend.app.persistence.sqlite import StateConflict
from backend.app.services.errors import ProblemError
from backend.scientific_core import Record, parse_json
from backend.scientific_core.identity import canonical_bytes
from backend.scientific_core.timestamps import parse_utc

from .execution import _FAILURES
from .experiments import Experiments


@dataclass(frozen=True, slots=True)
class WorkerIdentity:
    boot: str
    invocation: str


@dataclass(frozen=True, slots=True)
class Claim:
    generation: int
    claim_id: str
    experiment_id: str
    run_id: str
    ordinal: int
    assignment_sha256: str
    worker: WorkerIdentity


class ComputeFailure(RuntimeError):
    """Compute failed. Terminal state still requires independently proven drain."""


class ComputeControl(Protocol):
    identity: WorkerIdentity

    def require_drained(self) -> None:
        """Require exact job and cgroup settlement before a successor decision."""

    def execute(self, claim: Claim, inputs: bytes, deadline: float, bind) -> bytes:
        """Authenticate the launched compute, bind before work, and return bounded output."""

    def stop(self) -> None:
        """Revoke the channel and drain the fixed unit."""


def _current_claim(db):
    generation, payload = db.execute(
        "SELECT generation, active_claim FROM experiment_control WHERE id = 1"
    ).fetchone()
    return generation, parse_json(payload) if payload is not None else None


def _write_claim(db, generation: int, active: dict | None) -> None:
    if generation >= 2**63 - 1:
        raise busy()
    db.execute(
        "UPDATE experiment_control SET generation = ?, active_claim = ? WHERE id = 1",
        (generation, None if active is None else canonical_bytes(active)),
    )


def _require_claim(db, claim: Claim) -> dict:
    generation, active = _current_claim(db)
    if generation != claim.generation or active is None or active["claim"] != asdict(claim):
        raise StateConflict("Grouped attempt authority has been revoked.")
    binding = db.execute(
        """SELECT g.assignment_sha256 FROM experiments g JOIN experiment_members m
           ON g.id = m.experiment_id WHERE g.id = ? AND m.ordinal = ? AND m.run_id = ?""",
        (claim.experiment_id, claim.ordinal, claim.run_id),
    ).fetchone()
    integrity(
        binding == (claim.assignment_sha256,), "Grouped claim no longer matches the assignment."
    )
    return active


def _decode_claim(value: dict) -> Claim:
    return Claim(**(value | {"worker": WorkerIdentity(**value["worker"])}))


def _pending_publication(db) -> Claim | None:
    value = read_intent(db, "publication")
    return _decode_claim(value) if value is not None else None


def _clear_publication(db, claim: Claim) -> None:
    changed = db.execute(
        "UPDATE experiment_control SET pending_publication = NULL "
        "WHERE id = 1 AND pending_publication = ? AND generation = ? AND active_claim IS NULL",
        (canonical_bytes(asdict(claim)), claim.generation + 1),
    ).rowcount
    integrity(changed == 1, "The settled publication no longer owns the recovery fence.")


class GroupWorker:
    """Only a registered managed controller may supply compute and drain authority."""

    def __init__(
        self,
        experiments: Experiments,
        reservation: StorePermit,
        control: ComputeControl,
        *,
        register_recovery: Callable[[], None] | None = None,
        prove_publication_owner: Callable[[WorkerIdentity], None] | None = None,
    ) -> None:
        self.experiments = experiments
        self.execution = experiments.execution
        self.store = experiments.store
        self.reservation = reservation
        self.control = control
        self.register_recovery = register_recovery
        self.prove_publication_owner = prove_publication_owner

    def run(self, invoked_at: float) -> int:
        cutoff = invoked_at + INVOCATION_SECONDS
        with self.reservation.hold():
            self.recover()
            if self.register_recovery is not None:
                with (
                    translate_read_errors(storage_full=True),
                    self._writer_barrier(monotonic() + PUBLICATION_SECONDS) as db,
                ):
                    _, active = _current_claim(db)
                    integrity(
                        active is None and not grouped_running(db),
                        "Grouped recovery is incomplete.",
                    )
                    self.register_recovery()
            completed = 0
            while completed < MAX_CLAIMS and cutoff - monotonic() >= CLAIM_HEADROOM:
                self.control.require_drained()
                preparation = TaskBudget(min(cutoff, monotonic() + MEMBER_PREP_SECONDS))
                claim = self.claim(preparation)
                if claim is None:
                    break
                completed += 1
                self.execute(claim, cutoff, preparation_deadline=preparation)
            return completed

    def _writer(self, deadline):
        return grouped_writer(self.store.filename, self.experiments.permit, deadline)

    def _writer_barrier(self, deadline):
        return grouped_writer(
            self.store.filename, self.experiments.permit, deadline, read_only=True
        )

    def _settlement_writer(self, deadline):
        return grouped_writer(
            self.store.filename, self.experiments.permit, deadline, settle="publication"
        )

    def _transition_writer(self, deadline):
        return grouped_writer(
            self.store.filename, self.experiments.permit, deadline, settle="transition"
        )

    @staticmethod
    def _control_state(db, claim: Claim) -> list:
        generation, active = _current_claim(db)
        (status,) = db.execute(
            "SELECT status FROM processing_runs WHERE id = ?", (claim.run_id,)
        ).fetchone()
        return [generation, active, status]

    def _transition(self, cutoff, operation, prepare, apply):
        """Record the exact two legal outcomes before a control COMMIT."""
        budget = cutoff if isinstance(cutoff, TaskBudget) else TaskBudget(cutoff)
        try:
            with translate_read_errors(storage_full=True), self._writer(budget) as db:
                planned = prepare(db)
                if planned is None:
                    return None
                claim, after = planned
                intent = {
                    "operation": operation,
                    "owner": asdict(self.control.identity),
                    "claim": asdict(claim),
                    "before": self._control_state(db, claim),
                    "after": after,
                }
                arm_intent(db, "transition", intent)
            with translate_read_errors(storage_full=True), self._transition_writer(budget) as db:
                integrity(
                    read_intent(db, "transition") == intent
                    and self._control_state(db, claim) == intent["before"],
                    "The grouped control decision changed.",
                )
                apply(db, claim, after)
                integrity(
                    self._control_state(db, claim) == after,
                    "The control write disagrees with its intent.",
                )
            self._settle_transition(budget, expected=intent)
            return claim
        except CommitUncertain:
            raise busy() from None

    def _settle_transition(self, deadline, *, expected=None) -> None:
        with translate_read_errors(storage_full=True), self._transition_writer(deadline) as db:
            intent = read_intent(db, "transition")
            if intent is None:
                if expected is not None:
                    raise busy()
                return
            if expected is not None:
                integrity(intent == expected, "The pending control operation changed.")
            elif self.prove_publication_owner is not None:
                self.prove_publication_owner(WorkerIdentity(**intent["owner"]))
            elif intent["owner"] != asdict(self.control.identity):
                raise busy()
            claim = _decode_claim(intent["claim"])
            observed = self._control_state(db, claim)
            integrity(
                observed == intent["after"] or (expected is None and observed == intent["before"]),
                "The durable control state matches neither verified outcome.",
            )
            if expected is None:
                view = self.store._current(db, claim.run_id, observed[2])
                views = self._verified_group(db, claim.experiment_id, view["dataset_id"])
                binding = db.execute(
                    "SELECT assignment_sha256 FROM experiments WHERE id = ?", (claim.experiment_id,)
                ).fetchone()
                integrity(
                    binding == (claim.assignment_sha256,)
                    and 1 <= claim.ordinal <= len(views)
                    and views[claim.ordinal - 1] == view,
                    "The grouped control outcome belongs to another assignment.",
                )
                if observed[2] in {"ABORTED", "FAILED"}:
                    self._check_unpublished(db, claim, view)
            clear_intent(db, "transition", intent)

    def _verified_group(self, db, group_id, dataset_id, *, bundle=None):
        if bundle is None:
            bundle = self.store._inputs(db, dataset_id)
        _, _, views = verify_registry(db, group_id, self.store, bundle)
        return views

    def claim(self, deadline: float | TaskBudget) -> Claim | None:
        self.control.require_drained()

        def prepare(db):
            if self.register_recovery is not None:
                owns_worker = self.experiments.claim_owner_alive
                if owns_worker is None or not owns_worker(asdict(self.control.identity)):
                    raise busy()
            generation, active = _current_claim(db)
            if (
                active is not None
                or not self.experiments.admit_allowed()
                or (self.experiments.available_bytes() < LOW_WATER)
            ):
                raise busy()
            integrity(not grouped_running(db), "A running grouped member has no worker claim.")
            selected = db.execute(
                """SELECT g.id, g.dataset_id, g.assignment_sha256, m.ordinal, m.run_id
                   FROM experiments g JOIN experiment_members m ON g.id = m.experiment_id
                   JOIN processing_runs r ON r.id = m.run_id WHERE r.status = 'PLANNED'
                   ORDER BY g.submitted_at, g.id, m.ordinal LIMIT 1"""
            ).fetchone()
            if not selected:
                return None
            group, dataset, anchor, ordinal, run_id = selected
            self._verified_group(db, group, dataset)
            claim = Claim(
                generation + 1, str(uuid4()), group, run_id, ordinal, anchor, self.control.identity
            )
            return claim, [
                claim.generation,
                {"claim": asdict(claim), "compute": None, "cancelled": False},
                "RUNNING",
            ]

        def apply(db, claim, after):
            view = self.store._current(db, claim.run_id, "PLANNED")
            self.execution._change(view, "RUNNING")
            self.store._write_transition(db, view)
            _write_claim(db, after[0], after[1])

        return self._transition(deadline, "claim", prepare, apply)

    def execute(
        self,
        claim: Claim,
        invocation_cutoff: float,
        *,
        preparation_deadline: float | TaskBudget | None = None,
    ) -> None:
        if isinstance(preparation_deadline, TaskBudget):
            preparation = preparation_deadline
        else:
            deadline = (
                monotonic() + MEMBER_PREP_SECONDS
                if preparation_deadline is None
                else preparation_deadline
            )
            preparation = TaskBudget(min(invocation_cutoff, deadline))
        try:
            with grouped_snapshot(self.store.filename, preparation) as db:
                active = _require_claim(db, claim)
                if active["cancelled"]:
                    raise StateConflict("Grouped attempt authority has been revoked.")
                view = self.store._current(db, claim.run_id, "RUNNING")
                inputs = self.store._attempt_inputs(db, view)
            pin = inputs.pin
            method = self.execution.methods[ALG01_METHOD]
            integrity(
                pin is not None
                and method.ready
                and method.source_commit == view["run"]["source_commit"]
                and dict(method.dependency_versions) == view["run"]["dependency_versions"],
                "The pinned method binding is unavailable.",
            )
            config = effective_configuration(Record("AssociationConfig", view["configuration"]))
            integrity(
                method.scoped_verifier(inputs.bundle, config, pin.qc_ids) == pin.fingerprint,
                "The pinned scientific fingerprint differs.",
            )
            from .experiment_compute import encode_inputs

            envelope = encode_inputs(claim.run_id, config, inputs)
            require_time(preparation.deadline)
        except (ProblemError, StateConflict):
            # An exhausted lock/VM/deadline is unresolved work. Recovery retains
            # authority over the durable claim after a fresh barrier.
            raise
        except Exception:
            self.control.require_drained()
            self._finish_unpublished(claim, "INPUT_INTEGRITY_FAILED")
            return
        with translate_read_errors(storage_full=True), self._writer_barrier(preparation) as db:
            active = _require_claim(db, claim)
            if active["cancelled"]:
                raise StateConflict("Grouped attempt authority has been revoked.")
        compute_cutoff = min(invocation_cutoff, monotonic() + COMPUTE_SECONDS)
        try:
            payload = self.control.execute(
                claim,
                envelope,
                compute_cutoff,
                lambda compute: self._bind_compute(claim, compute, compute_cutoff),
            )
        except ComputeFailure:
            self.control.require_drained()
            self._finish_unpublished(claim, "PROCESSING_FAILED")
            return
        self.control.require_drained()
        from .experiment_compute import decode_output

        output = decode_output(payload)
        self.publish(claim, output, min(invocation_cutoff, monotonic() + PUBLICATION_SECONDS))

    def _bind_compute(self, claim: Claim, compute: dict, deadline: float) -> None:
        def prepare(db):
            active = _require_claim(db, claim)
            if active["cancelled"] or active["compute"] is not None:
                raise StateConflict("Grouped attempt authority has been revoked or bound.")
            return claim, [claim.generation, active | {"compute": compute}, "RUNNING"]

        self._transition(deadline, "bind", prepare, self._apply_control)

    @staticmethod
    def _apply_control(db, claim, after):
        _write_claim(db, after[0], after[1])

    def publish(self, claim: Claim, output: AssociationOutput, deadline: float) -> None:
        self.control.require_drained()
        budget = TaskBudget(deadline)
        try:
            # Arm a durable handoff before attempting publication. The shared permit
            # protects each transaction and this record excludes contenders between them.
            with translate_read_errors(storage_full=True), self._writer(budget) as db:
                active = _require_claim(db, claim)
                if active["compute"] is None or active["cancelled"]:
                    raise StateConflict("Grouped publication lacks live bound authority.")
                arm_intent(db, "publication", asdict(claim))
        except CommitUncertain:
            # Publication was never authorized. A surviving intent is resolved on recovery.
            raise busy() from None

        try:
            with translate_read_errors(), self._settlement_writer(budget) as db:
                integrity(_pending_publication(db) == claim, "The publication fence changed.")
                _require_claim(db, claim)
                view = self.store._current(db, claim.run_id, "RUNNING")
                bundle = self.store._inputs(db, view["dataset_id"])
                self._verified_group(db, claim.experiment_id, view["dataset_id"], bundle=bundle)
                method = self.execution.methods[ALG01_METHOD]
                finished = max(view["run"]["started_at"], self.execution.clock(), key=parse_utc)
                self.store._complete(
                    db,
                    claim.run_id,
                    finished,
                    output,
                    verify_selected_fingerprint=method.scoped_verifier,
                    bundle=bundle,
                )
                self._check_member_storage(db, claim.run_id)
                _write_claim(db, claim.generation + 1, None)
        except ComputeFailure:
            self.recover(verify_completed=claim, publication_failure="PUBLICATION_FAILED")
        except CommitUncertain:
            self.recover(verify_completed=claim)
        else:
            # SQLite acknowledged the atomic write. Check the durable fence and
            # terminal transition before releasing it under a fresh writer barrier.
            try:
                with (
                    translate_read_errors(storage_full=True),
                    self._settlement_writer(monotonic() + PUBLICATION_SECONDS) as db,
                ):
                    self.store._current(db, claim.run_id, "COMPLETED")
                    _clear_publication(db, claim)
            except CommitUncertain:
                raise busy() from None

    @staticmethod
    def _check_member_storage(db, run_id):
        from backend.app.persistence.grouped_budget import MAX_MEMBER_BYTES, MAX_VIEW_BYTES

        view_size = db.execute(
            "SELECT length(CAST(view AS BLOB)) FROM processing_runs WHERE id = ?", (run_id,)
        ).fetchone()[0]
        size = stored_bytes(db, "processing_runs", "id", run_id) + sum(
            stored_bytes(db, table, "run_id", run_id)
            for table in ("run_artifacts", "run_events", "run_results")
        )
        if view_size > MAX_VIEW_BYTES or size > MAX_MEMBER_BYTES:
            raise ComputeFailure("Grouped member exceeds its stored publication budget.")

    def _finish_unpublished(self, claim: Claim, failure: str | None) -> None:
        self.control.require_drained()

        def prepare(db):
            active = _require_claim(db, claim)
            status = "FAILED" if failure and not active["cancelled"] else "ABORTED"
            return claim, [claim.generation + 1, None, status]

        def apply(db, current, after):
            self._write_unpublished(db, current, failure if after[2] == "FAILED" else None)

        self._transition(monotonic() + PUBLICATION_SECONDS, "terminal", prepare, apply)

    def _write_unpublished(self, db, claim: Claim, failure: str | None) -> None:
        view = self.store._current(db, claim.run_id, "RUNNING")
        self._verified_group(db, claim.experiment_id, view["dataset_id"])
        self._check_unpublished(db, claim, view)
        if failure:
            view["failure"] = {"code": failure, "message": _FAILURES[failure]}
            view["run"]["failures"] = [failure]
        self.execution._change(view, "FAILED" if failure else "ABORTED")
        self.store._write_transition(db, view)
        _write_claim(db, claim.generation + 1, None)

    @staticmethod
    def _check_unpublished(db, claim: Claim, view: dict) -> None:
        outputs = db.execute(
            "SELECT 1 FROM run_artifacts WHERE run_id = ? AND ref NOT LIKE 'int01-inputs:%'",
            (claim.run_id,),
        ).fetchone()
        result = db.execute(
            """SELECT 1 FROM run_results WHERE run_id = ?
               AND NOT (kind = 'listExports' OR (kind = 'listEvidence' AND id = 'input-manifest'))""",
            (claim.run_id,),
        ).fetchone()
        integrity(
            not outputs and not result and not view["run"]["outputs"] and view["summary"] is None,
            "Interrupted attempt has contradictory publication evidence.",
        )

    def cancel(self, claim: Claim) -> None:
        """Record revocation under writer exclusion, then prove drain before terminalizing."""
        revoked = asdict(claim) | {"generation": claim.generation + 1}

        def prepare(db):
            _, active = _current_claim(db)
            if active is None:
                return None
            active = _require_claim(db, claim)
            return claim, [
                claim.generation + 1,
                active | {"claim": revoked, "cancelled": True},
                "RUNNING",
            ]

        if (
            self._transition(
                monotonic() + PUBLICATION_SECONDS, "cancel", prepare, self._apply_control
            )
            is None
        ):
            return
        self.control.stop()
        self.recover()

    def recover(
        self, *, verify_completed: Claim | None = None, publication_failure: str | None = None
    ) -> None:
        """Only a fresh writer barrier and manager proof can release an interrupted claim."""
        self.control.require_drained()
        self.experiments.available_bytes()
        with grouped_snapshot(
            self.store.filename, TaskBudget(monotonic() + PUBLICATION_SECONDS)
        ) as db:
            publication = _pending_publication(db)
            transition = read_intent(db, "transition")
        if publication is None:
            try:
                if transition is not None:
                    self._settle_transition(monotonic() + PUBLICATION_SECONDS)
            except CommitUncertain:
                raise busy() from None
            if verify_completed is None:
                self._recover_running()
                return

        interrupted = None
        pending = None
        try:
            with (
                translate_read_errors(storage_full=True),
                self._settlement_writer(monotonic() + PUBLICATION_SECONDS) as db,
            ):
                _, active = _current_claim(db)
                pending = _pending_publication(db)
                if pending != publication:
                    raise busy()
                if pending is not None:
                    if verify_completed is not None and pending != verify_completed:
                        raise StateConflict(
                            "Uncertain publication no longer owns the recovery fence."
                        )
                    if self.prove_publication_owner is not None:
                        self.prove_publication_owner(pending.worker)
                    if active is None:
                        self._verify_settled_publication(db, pending)
                        _clear_publication(db, pending)
                        return
                if active is not None:
                    claim = _decode_claim(active["claim"])
                    integrity(pending is None or pending == claim, "The publication owner changed.")
                    integrity(
                        grouped_running(db) == [claim.run_id],
                        "The worker claim disagrees with RUNNING state.",
                    )
                    if verify_completed is not None and claim.claim_id != verify_completed.claim_id:
                        raise StateConflict(
                            "Uncertain publication no longer owns the recovery fence."
                        )
                    _require_claim(db, claim)
                    self._write_unpublished(db, claim, publication_failure)
                    interrupted = claim
                else:
                    integrity(
                        not grouped_running(db), "A running grouped member has no worker claim."
                    )
                    if verify_completed is not None:
                        view = self.store._current(db, verify_completed.run_id, "COMPLETED")
                        self._verified_group(db, verify_completed.experiment_id, view["dataset_id"])
                        self.store._verify_completed_publication(db, view)
        except CommitUncertain:
            if interrupted is None:
                raise busy() from None
        else:
            if pending is None or interrupted is None:
                return

        self.control.require_drained()
        try:
            with (
                translate_read_errors(storage_full=True),
                self._settlement_writer(monotonic() + PUBLICATION_SECONDS) as db,
            ):
                self._verify_settled_publication(db, interrupted)
                if pending is not None:
                    _clear_publication(db, pending)
        except CommitUncertain:
            raise busy() from None

    def _verify_settled_publication(self, db, claim: Claim) -> None:
        generation, active = _current_claim(db)
        if active is not None or generation != claim.generation + 1:
            raise busy()
        integrity(not grouped_running(db), "Recovery still has a RUNNING member.")
        row = db.execute(
            "SELECT status FROM processing_runs WHERE id = ?", (claim.run_id,)
        ).fetchone()
        integrity(row in {("COMPLETED",), ("ABORTED",), ("FAILED",)}, "No terminal settlement.")
        view = self.store._current(db, claim.run_id, row[0])
        bundle = self.store._inputs(db, view["dataset_id"])
        views = self._verified_group(db, claim.experiment_id, view["dataset_id"], bundle=bundle)
        assigned = db.execute(
            "SELECT assignment_sha256 FROM experiments WHERE id = ?", (claim.experiment_id,)
        ).fetchone()
        integrity(
            assigned == (claim.assignment_sha256,)
            and 1 <= claim.ordinal <= len(views)
            and views[claim.ordinal - 1] == view,
            "The settlement disagrees with the original publication assignment.",
        )
        if row == ("COMPLETED",):
            self.store._verify_completed_publication(db, view, bundle=bundle)
        else:
            self._check_unpublished(db, claim, view)

    def _recover_running(self) -> None:
        def prepare(db):
            _, active = _current_claim(db)
            if active is None:
                integrity(not grouped_running(db), "A running grouped member has no worker claim.")
                return None
            claim = _decode_claim(active["claim"])
            _require_claim(db, claim)
            integrity(
                grouped_running(db) == [claim.run_id],
                "The worker claim disagrees with RUNNING state.",
            )
            if self.prove_publication_owner is not None:
                self.prove_publication_owner(claim.worker)
            return claim, [claim.generation + 1, None, "ABORTED"]

        self._transition(
            monotonic() + PUBLICATION_SECONDS,
            "recover",
            prepare,
            lambda db, claim, after: self._write_unpublished(db, claim, None),
        )
