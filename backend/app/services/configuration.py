"""Resolve and validate scientific configuration, including the execution gate."""

from collections.abc import Callable

from backend.app.repositories import DatasetSnapshot, ReadRepository
from backend.scientific_core import ScientificError, validate_configuration
from backend.scientific_core.configuration import footprint_meets_config, has_modis_viirs_pair

from .catalog import resolve_dataset
from .errors import ProblemError, issue, not_found

_EXPERIMENTAL = {
    "code": "EXPERIMENTAL_METHOD",
    "message": "This configuration describes an unvalidated experimental method.",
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

    def _review(self, dataset: DatasetSnapshot, configuration: dict, field: str) -> dict:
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
        if (
            constraint is None
            and self._can_execute is not None
            and self._can_execute(dataset.detail["item"]["id"], resolved)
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
        self, dataset: DatasetSnapshot, configuration: dict, *, allow_replay: bool = False
    ) -> dict:
        result = self._review(dataset, configuration, "/configuration")
        if result["verdict"] == "ADMISSIBLE" or (allow_replay and result["verdict"] == "BLOCKED"):
            return result["configuration"]
        problem = result["issues"][0]
        raise ProblemError(problem["code"], problem["message"], issues=(problem,))
