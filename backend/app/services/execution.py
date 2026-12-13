"""Orchestrate accepted scientific adapters without implementing scientific methods."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Protocol

from backend.app.persistence.repository import DurableRepository
from backend.app.persistence.results import AssociationOutput as AssociationOutput
from backend.app.persistence.results import FingerprintVerifier
from backend.app.persistence.sqlite import SQLiteStore, StateConflict, checksum
from backend.scientific_core import SCHEMA_VERSION, Record, ScientificBundle
from backend.scientific_core.identity import canonical_bytes, new_run_id, recipe_id
from backend.scientific_core.provenance import artifact_bytes, verify_bytes
from backend.scientific_core.timestamps import parse_utc

from .catalog import resolve_dataset
from .configuration import Configurations
from .errors import ProblemError, not_found

_FAILURES = {
    "INPUT_INTEGRITY_FAILED": "Registered inputs could not be verified.",
    "PROCESSING_FAILED": "The scientific adapter could not complete the attempt.",
    "PUBLICATION_FAILED": "Scientific outputs could not be verified and published.",
}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def method_for(config: dict) -> tuple[str, str]:
    return config["algorithm"], config["algorithm_version"]


class AssociationAdapter(Protocol):
    """Trusted Track B implementation of one accepted association method version."""

    def execute(
        self,
        inputs: ScientificBundle,
        configuration: Record,
        run_id: str,
        selected_observation_ids: tuple[str, ...],
    ) -> AssociationOutput: ...


class ScientificAssociationResult(Protocol):
    def to_dict(self) -> dict: ...


class ScientificAssociationMethod(Protocol):
    def __call__(
        self,
        bundle: ScientificBundle,
        config: Record,
        *,
        run_id: str,
        qc_exclusion_ids: tuple[str, ...],
    ) -> ScientificAssociationResult: ...


@dataclass(frozen=True, slots=True)
class ScientificCoreAdapter:
    """Bridge a reviewed core callable; an explicit QC policy is a future integration gate."""

    method: ScientificAssociationMethod

    def execute(
        self,
        inputs: ScientificBundle,
        configuration: Record,
        run_id: str,
        selected_observation_ids: tuple[str, ...],
    ) -> AssociationOutput:
        # The scientific callable receives the whole admitted universe so it can explain exclusions.
        result = self.method(inputs, configuration, run_id=run_id, qc_exclusion_ids=()).to_dict()
        provenance = result["provenance"]
        if provenance["selected_qc_exclusion_ids"] != []:
            raise ValueError("The method used an unpinned QC exclusion policy.")
        return AssociationOutput(
            result["candidate_associations"], result["dispositions"], provenance
        )


@dataclass(frozen=True, slots=True)
class Method:
    algorithm: str
    version: str
    source_commit: str
    dependency_versions: tuple[tuple[str, str], ...]
    adapter: AssociationAdapter
    verify_fingerprint: FingerprintVerifier | None = None

    @property
    def ready(self) -> bool:
        return self.verify_fingerprint is not None or not isinstance(
            self.adapter, ScientificCoreAdapter
        )

    @property
    def publication_profile(self) -> str:
        return "verified-method" if self.verify_fingerprint is not None else "synthetic"


class Execution:
    """Admit durable synthetic attempts and expose an explicit offline worker entry point."""

    def __init__(
        self,
        repository: DurableRepository,
        methods: Sequence[Method] = (),
        *,
        clock: Callable[[], str] = _now,
    ) -> None:
        self.repository = repository
        self.store: SQLiteStore = repository.store
        self.methods = {(method.algorithm, method.version): method for method in methods}
        if len(self.methods) != len(methods):
            raise ValueError("Execution method versions must be uniquely registered.")
        known = {
            (row["id"], row["version"]) for row in repository.fixtures.catalog("listAlgorithms")
        }
        if self.methods.keys() - known:
            raise ValueError("Execution methods must match the existing method registry.")
        self.clock = clock
        self.configurations = Configurations(repository, self.available)

    def available(self, dataset_id: str, config: dict) -> bool:
        method = method_for(config)
        return (
            method in self.methods
            and self.methods[method].ready
            and dataset_id not in self.repository.fixture_ids
            and self.store.qualification(dataset_id, method) is not None
        )

    def active_methods(self) -> set[str]:
        return {
            key[0]
            for key in self.repository.active_methods()
            if key in self.methods and self.methods[key].ready
        }

    def admit(self, dataset_id: str, config: dict, label: str | None, key: str) -> dict:
        dataset = resolve_dataset(self.repository, dataset_id)
        config = self.configurations.submission(dataset, config, allow_replay=True)
        item = dataset.detail["item"]
        manifest = item["manifest"]
        digest = checksum(canonical_bytes([dataset_id, manifest, config["config_id"], label]))
        scope = "local-synthetic"
        replay = self.store.replay(scope, key, digest)
        if replay is not None:
            return replay
        if not self.available(dataset_id, config):
            raise ProblemError("CAPABILITY_UNAVAILABLE", "Numerical execution is unavailable.")
        method = self.methods[method_for(config)]
        qualification = self.store.qualification(dataset_id, method_for(config))
        assert qualification is not None  # Qualifications are append-only.
        inputs = [manifest, self.store.revision(dataset_id)]
        if qualification not in inputs:
            inputs.append(qualification)
        run = {
            "run_id": new_run_id(),
            "schema_version": SCHEMA_VERSION,
            "data_origin": item["data_origin"],
            "purpose": "ASSOCIATION",
            "config_id": config["config_id"],
            "manifest": manifest,
            "inputs": inputs,
            "algorithm_versions": {method.algorithm: method.version},
            "source_commit": method.source_commit,
            "dependency_versions": dict(method.dependency_versions),
            "execution_parameters": {"publication_profile": method.publication_profile},
            "status": "PLANNED",
            "created_at": self.clock(),
            "started_at": None,
            "finished_at": None,
            "warnings": [],
            "failures": [],
            "outputs": [],
            "missing_reasons": {"/started_at": "NOT_APPLICABLE", "/finished_at": "NOT_APPLICABLE"},
        }
        run["recipe_id"] = recipe_id(run)
        Record("ProcessingRun", run)
        view = {
            "run": run,
            "dataset_id": dataset_id,
            "configuration": config,
            "summary": None,
            "warnings": [],
            "failure": None,
        }
        # A single trusted loopback deployment is the only admitted caller scope.
        return self.store.admit(scope, key, digest, view, label)

    def execute(self, run_id: str) -> dict:
        """Claim PLANNED once. Cancellation or another claim wins by compare-and-set."""
        view = self._attempt(run_id)
        if view["run"]["status"] != "PLANNED":
            raise StateConflict("Only a planned attempt can be claimed.")
        self._state(view, "PLANNED", "RUNNING")
        try:
            inputs = self.store.inputs(view["dataset_id"])
            config = Record("AssociationConfig", view["configuration"])
            method = self.methods[method_for(view["configuration"])]
            if not self.available(view["dataset_id"], view["configuration"]) or (
                method.source_commit != view["run"]["source_commit"]
                or dict(method.dependency_versions) != view["run"]["dependency_versions"]
                or method.publication_profile
                != view["run"]
                .get("execution_parameters", {})
                .get("publication_profile", "synthetic")
            ):
                raise ValueError("The pinned execution environment is unavailable.")
            for entry in view["run"]["inputs"]:
                verify_bytes(artifact_bytes(inputs.artifacts, entry["ref"]), entry["sha256"])
            descriptors = config.data.get("product_descriptor_ids")
            selected = tuple(
                sorted(
                    row["observation_id"]
                    for row in inputs.data["observations"]
                    if descriptors is None or row["descriptor_id"] in descriptors
                )
            )
        except Exception:
            return self._fail(view, "INPUT_INTEGRITY_FAILED")
        try:
            output = method.adapter.execute(inputs, config, run_id, selected)
        except Exception:
            return self._fail(view, "PROCESSING_FAILED")
        try:
            finished = max(self.clock(), view["run"]["started_at"], key=parse_utc)
            return self.store.complete(
                run_id, finished, output, verify_fingerprint=method.verify_fingerprint
            )
        except StateConflict:
            return self._attempt(run_id)
        except Exception:
            # The running snapshot must survive publication rollback.
            return self._fail(self._attempt(run_id), "PUBLICATION_FAILED")

    def abort(self, run_id: str) -> dict:
        """Deliberately stop a planned or running attempt, including interrupted work."""
        view = self._attempt(run_id)
        previous = view["run"]["status"]
        if previous not in {"PLANNED", "RUNNING"}:
            raise StateConflict("A terminal attempt cannot be aborted.")
        self._state(view, previous, "ABORTED")
        return view

    def _attempt(self, run_id: str) -> dict:
        view = self.store.run(run_id)
        if view is None or view["run"]["data_origin"] != "SYNTHETIC":
            raise not_found()
        return view

    def _change(self, view: dict, state: str) -> None:
        run = view["run"]
        clock = max(self.clock(), run["started_at"] or run["created_at"], key=parse_utc)
        field = "started_at" if state == "RUNNING" else "finished_at"
        run.update(status=state, **{field: clock})
        run["missing_reasons"].pop("/" + field)
        Record("ProcessingRun", run)

    def _state(self, view: dict, previous: str, state: str) -> None:
        self._change(view, state)
        self.store.transition(previous, view)

    def _fail(self, view: dict, code: str) -> dict:
        if view["run"]["status"] != "RUNNING":
            return view
        view["failure"] = {"code": code, "message": _FAILURES[code]}
        view["run"]["failures"] = [code]
        try:
            self._state(view, "RUNNING", "FAILED")
        except StateConflict:
            return self._attempt(view["run"]["run_id"])
        return view
