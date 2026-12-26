"""Resolve and validate scientific configuration, including the execution gate."""

from collections.abc import Callable

from backend.app.persistence.attempt_inputs import ALG01_METHOD
from backend.app.persistence.repository import DurableRepository
from backend.app.repositories import DatasetSnapshot, ReadRepository
from backend.scientific_core import (
    ScientificBundle,
    ScientificError,
    haversine_configuration,
    validate_configuration,
)
from backend.scientific_core.configuration import footprint_meets_config, has_modis_viirs_pair

from .catalog import resolve_dataset
from .errors import ProblemError, issue, not_found

_EXPERIMENTAL = {
    "code": "EXPERIMENTAL_METHOD",
    "message": "This configuration describes an unvalidated experimental method.",
}
_RESEARCH_PRESET = {"id": "alg01-research-baseline", "version": "1"}
_RESEARCH_ALGORITHM = {
    "id": ALG01_METHOD[0],
    "version": ALG01_METHOD[1],
    "required_geometry": "CENTROID",
}
_UNAVAILABLE = issue("CAPABILITY_UNAVAILABLE", "Numerical execution is unavailable.")


def _core_issue(error: ScientificError, field: str) -> dict[str, str]:
    diagnostic = error.diagnostic
    if diagnostic.code == "IDENTITY_MISMATCH" and diagnostic.pointer == "/config_id":
        return issue(
            "CONFIG_ID_MISMATCH",
            "The configuration ID does not match the supplied configuration.",
            field + "/config_id",
        )
    # Core diagnostics carry fixed messages. Keep pointers at the admitted request fields.
    return issue("INVALID_PARAMETER", diagnostic.message, field)


def _dataset_issue(
    configuration: dict, dataset: DatasetSnapshot, algorithms: tuple[dict, ...], field: str
) -> dict[str, str] | None:
    method = (configuration["algorithm"], configuration["algorithm_version"])
    algorithm = next((row for row in algorithms if (row["id"], row["version"]) == method), None)
    if algorithm is None:
        return issue("UNSUPPORTED_ALGORITHM", "The algorithm version is unknown.", field)
    descriptors = configuration.get("product_descriptor_ids", dataset.products)
    if not set(descriptors) <= dataset.products.keys():
        return issue("UNSUPPORTED_PRODUCT", "A descriptor is outside the dataset revision.", field)
    if not has_modis_viirs_pair(dataset.products[key]["instrument"] for key in descriptors):
        return issue(
            "INCOMPATIBLE_PRODUCT_PAIR",
            "The selected descriptor scope must include both sensors.",
            field,
        )
    if configuration.get("native_confidence_filters"):
        return issue(
            "UNSUPPORTED_PRODUCT",
            "This deployment has no qualified native confidence schemes.",
            field,
        )
    if algorithm["required_geometry"] == "FOOTPRINT":
        sensors = {
            dataset.products[row["descriptor_id"]]["instrument"]
            for row in dataset.observations
            if row["descriptor_id"] in descriptors
            if (geometry := dataset.selected_geometry(row["observation_id"])) is not None
            if geometry["geometry"] is not None
            and geometry["geometry"]["type"] in {"Polygon", "MultiPolygon"}
            and footprint_meets_config(geometry, configuration)
        }
    else:
        sensors = {
            dataset.products[row["descriptor_id"]]["instrument"]
            for row in dataset.observations
            if row["descriptor_id"] in descriptors and row["position"] is not None
        }
    if not has_modis_viirs_pair(sensors):
        return issue(
            "MISSING_REQUIRED_GEOMETRY",
            "The dataset lacks required geometry for both sensors.",
            field,
        )
    return None


def resolve_research_preset(
    repository: DurableRepository,
    body: dict,
    check_binding: Callable[[ScientificBundle, dict], None] | None,
) -> dict:
    """Preview a preset against an immutable, verified, in-scope dataset revision."""
    dataset_id = body["dataset_id"]
    if body["preset"] != _RESEARCH_PRESET or dataset_id in repository.fixture_ids:
        raise not_found()
    inputs = repository.store.resolution_inputs(dataset_id, ALG01_METHOD)
    if inputs is None:
        raise not_found()
    dataset, revision, qualified, bundle = inputs
    try:
        config = haversine_configuration(
            earth_radius_m=6_371_000,
            algorithm_version=ALG01_METHOD[1],
            **body.get("overrides", {}),
        ).to_dict()
    except ScientificError as error:
        review = {
            "configuration": None,
            "verdict": "INCOMPATIBLE",
            "issues": [_core_issue(error, "/overrides")],
            "warnings": [],
        }
    else:
        constraint = _dataset_issue(config, dataset, (_RESEARCH_ALGORITHM,), "/configuration")
        verdict = "INCOMPATIBLE" if constraint else "ADMISSIBLE"
        if constraint is None and not qualified:
            verdict = "BLOCKED"
            constraint = issue(
                "UNVERIFIED_METHOD", "The dataset has no verified method qualification."
            )
        elif constraint is None and check_binding is None:
            verdict = "BLOCKED"
            constraint = _UNAVAILABLE
        elif constraint is None:
            try:
                check_binding(bundle, config)
            except ProblemError as error:
                verdict = "BLOCKED"
                constraint = issue(error.code, str(error))
        review = {
            "configuration": config,
            "verdict": verdict,
            "issues": [constraint] if constraint else [],
            "warnings": [_EXPERIMENTAL],
        }
    return {
        "dataset_id": dataset_id,
        "dataset_revision": revision,
        "preset": dict(_RESEARCH_PRESET),
        "units": {"max_centroid_distance_m": "m", "max_acquisition_delta_s": "s"},
        "review": review,
    }


class Configurations:
    def __init__(
        self,
        repository: ReadRepository,
        can_execute: Callable[[str, dict], bool] | None = None,
    ) -> None:
        self._repository = repository
        self._can_execute = can_execute
        self._algorithms = tuple(repository.catalog("listAlgorithms"))
        self._presets = {
            row["id"]: row["configuration"] for row in repository.catalog("listPresets")
        }

    def _review(
        self,
        dataset: DatasetSnapshot,
        configuration: dict,
        field: str,
        *,
        available_in_snapshot: bool | None = None,
    ) -> dict:
        try:
            resolved = validate_configuration(configuration).to_dict()
        except ScientificError as error:
            return {
                "configuration": None,
                "verdict": "INCOMPATIBLE",
                "issues": [_core_issue(error, field)],
                "warnings": [],
            }

        constraint = _dataset_issue(resolved, dataset, self._algorithms, field)
        if constraint is None and (
            available_in_snapshot
            if available_in_snapshot is not None
            else (
                self._can_execute is not None
                and self._can_execute(dataset.detail["item"]["id"], resolved)
            )
        ):
            return {
                "configuration": resolved,
                "verdict": "ADMISSIBLE",
                "issues": [],
                "warnings": [_EXPERIMENTAL],
            }
        return {
            "configuration": resolved,
            "verdict": "BLOCKED" if constraint is None else "INCOMPATIBLE",
            "issues": [_UNAVAILABLE if constraint is None else constraint],
            "warnings": [_EXPERIMENTAL],
        }

    def review(self, body: dict) -> dict:
        dataset = resolve_dataset(self._repository, body["dataset_id"])
        selection = body["selection"]
        if "configuration" in selection:
            return self._review(dataset, selection["configuration"], "/selection/configuration")

        preset = self._presets.get(selection["preset_id"])
        if preset is None:
            raise not_found()
        candidate = {key: value for key, value in preset.items() if key != "config_id"}
        candidate.update({pointer[1:]: value for pointer, value in selection["overrides"].items()})
        return self._review(dataset, candidate, "/selection/overrides")

    def submission(
        self,
        dataset: DatasetSnapshot,
        configuration: dict,
        *,
        allow_replay: bool = False,
        available_in_snapshot: bool | None = None,
    ) -> dict:
        result = self._review(
            dataset, configuration, "/configuration", available_in_snapshot=available_in_snapshot
        )
        if result["verdict"] == "ADMISSIBLE" or (allow_replay and result["verdict"] == "BLOCKED"):
            return result["configuration"]
        problem = result["issues"][0]
        raise ProblemError(problem["code"], problem["message"], issues=(problem,))
