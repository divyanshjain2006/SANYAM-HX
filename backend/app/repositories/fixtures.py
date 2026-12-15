"""Read-only repository backed by the approved synthetic bundle and API fixtures."""

from collections.abc import Sequence
from copy import deepcopy

from backend.scientific_core import load_synthetic_bundle, read_json, sha256_file
from backend.scientific_core.fixtures import DEFAULT_ARTIFACTS, DEFAULT_BUNDLE, EXAMPLES
from backend.scientific_core.provenance import artifact_bytes, verify_bytes

from . import DatasetSnapshot

API_FIXTURES = EXAMPLES / "synthetic_api_v1.json"


def _validate_run_summary(
    summary: dict | None,
    observations: Sequence[dict],
    associations: Sequence[dict],
    dispositions: Sequence[dict],
) -> None:
    observation_ids = {row["observation_id"] for row in observations}
    disposition_ids = {row["observation_id"] for row in dispositions}
    endpoint_ids = {
        edge[field]
        for edge in associations
        for field in ("modis_observation_id", "viirs_observation_id")
    }
    if disposition_ids != observation_ids or len(dispositions) != len(observations):
        raise ValueError("The run fixture must contain one disposition per dataset observation.")
    if not endpoint_ids <= observation_ids:
        raise ValueError("The run fixture contains an association outside the dataset.")

    counts = {
        "association_count": len(associations),
        "eligible_association_count": sum(row["outcome"] == "ELIGIBLE" for row in associations),
        "disposition_count": len(dispositions),
        "unmatched_observation_count": sum(row["state"] == "UNMATCHED" for row in dispositions),
        "unevaluated_observation_count": sum(
            row["state"] == "NOT_EVALUATED" for row in dispositions
        ),
    }
    if (
        not isinstance(summary, dict)
        or summary != counts
        or any(type(value) is not int for value in summary.values())
    ):
        raise ValueError("The run fixture summary disagrees with its published results.")


class FixtureRepository:
    """Expose the approved fixture snapshots with deployment-specific availability."""

    def __init__(self) -> None:
        admitted = load_synthetic_bundle(DEFAULT_BUNDLE, DEFAULT_ARTIFACTS)
        bundle = admitted.to_dict()
        cases = read_json(API_FIXTURES)["cases"]
        approved = {case["name"]: case["response"]["body"] for case in cases}
        self.snapshot = "/".join(
            map(sha256_file, (DEFAULT_BUNDLE, DEFAULT_ARTIFACTS, API_FIXTURES))
        )

        detail = approved["synthetic_dataset_detail"]
        dataset = detail["item"]
        products = {row["descriptor_id"]: row for row in bundle["products"]}
        artifacts = admitted.artifacts
        manifest = dataset["manifest"]
        verify_bytes(artifact_bytes(artifacts, manifest["ref"]), manifest["sha256"])
        if dataset["data_origin"] != "SYNTHETIC" or set(dataset["product_descriptor_ids"]) != set(
            products
        ):
            raise ValueError("Dataset fixture metadata is inconsistent with the scientific bundle.")

        geometries = {row["observation_id"]: row for row in bundle["geometries"]}
        if len(geometries) != len(bundle["geometries"]):
            raise ValueError("The fixture must identify at most one selected geometry per record.")
        self._dataset = DatasetSnapshot(
            detail=detail,
            observations=tuple(bundle["observations"]),
            products=products,
            source_records={row["record_id"]: row for row in bundle["source_records"]},
            geometries=geometries,
        )
        algorithms = tuple(
            dict(
                row,
                availability="NOT_IMPLEMENTED",
                description="Experimental comparator specification. Execution is unavailable."
                if row["id"] == "HAVERSINE_BASELINE"
                else row["description"],
            )
            for row in approved["synthetic_algorithms"]["items"]
        )
        presets = tuple(approved["synthetic_presets"]["items"])
        scientific_configs = {row["config_id"]: row for row in bundle["configs"]}
        if any(
            row["configuration"] != scientific_configs[row["configuration"]["config_id"]]
            for row in presets
        ):
            raise ValueError(
                "The preset configurations differ from the approved scientific bundle."
            )
        self._catalogs = {
            "listProducts": tuple(products.values()),
            "listDatasets": (dataset,),
            "listAlgorithms": algorithms,
            "listPresets": presets,
        }

        view = approved["synthetic_run_completed"]
        run = view["run"]
        if (
            run not in bundle["runs"]
            or run["data_origin"] != "SYNTHETIC"
            or run["status"] != "COMPLETED"
            or view["dataset_id"] != dataset["id"]
            or view["configuration"] != scientific_configs[run["config_id"]]
        ):
            raise ValueError("The run fixture is inconsistent with the scientific bundle.")

        associations = tuple(
            row for row in bundle["candidate_associations"] if row["run_id"] == run["run_id"]
        )
        dispositions = tuple(
            row for row in bundle["dispositions"] if row["run_id"] == run["run_id"]
        )
        _validate_run_summary(
            view["summary"], self._dataset.observations, associations, dispositions
        )
        if (
            sorted(associations, key=lambda row: row["edge_id"])
            != approved["synthetic_many_to_many"]["items"]
            or sorted(dispositions, key=lambda row: row["disposition_id"])
            != approved["synthetic_dispositions"]["items"]
        ):
            raise ValueError(
                "The API fixture result membership disagrees with the scientific bundle."
            )
        self._run = view
        evidence = approved["synthetic_manifest_metadata"]["items"]
        exports = approved["synthetic_export_metadata"]["items"]
        if any(
            row["data_origin"] != "SYNTHETIC" or row["run_id"] != run["run_id"]
            for row in (*evidence, *exports)
        ) or any(row["artifact"] is not None for row in exports):
            raise ValueError("Fixture metadata is outside the synthetic read-only run scope.")
        for row in evidence:
            artifact = row["artifact"]
            verify_bytes(artifact_bytes(artifacts, artifact["ref"]), artifact["sha256"])
        self._results = {
            "listAssociations": associations,
            "listDispositions": dispositions,
            "listEvidence": tuple(evidence),
            "listExports": tuple(exports),
        }

    def catalog(self, operation: str) -> Sequence[dict]:
        return deepcopy(self._catalogs[operation])

    def dataset(self, dataset_id: str) -> DatasetSnapshot | None:
        if self._dataset.detail["item"]["id"] == dataset_id:
            return deepcopy(self._dataset)
        return None

    def run(self, run_id: str) -> dict | None:
        if self._run["run"]["run_id"] == run_id:
            return deepcopy(self._run)
        return None

    def results(self, operation: str, run_id: str) -> Sequence[dict]:
        if self._run["run"]["run_id"] != run_id:
            return ()
        return deepcopy(self._results[operation])

    def run_results(self, operation: str, run_id: str) -> tuple[dict, Sequence[dict]] | None:
        view = self.run(run_id)
        return (view, self.results(operation, run_id)) if view is not None else None
