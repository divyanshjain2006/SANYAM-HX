"""Repository read interfaces and stable collection comparators."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

CATALOG_KEYS = {
    "listProducts": ("descriptor_id",),
    "listDatasets": ("id",),
    "listAlgorithms": ("id", "version"),
    "listPresets": ("id",),
}
RESULT_KEYS = {
    "listAssociations": ("edge_id",),
    "listDispositions": ("disposition_id",),
    "listEvidence": ("id",),
    "listExports": ("format",),
}


@dataclass(frozen=True, slots=True)
class DatasetSnapshot:
    """Revision-bound observation membership, metadata and selected geometry."""

    detail: dict
    observations: Sequence[dict]
    products: dict[str, dict]
    source_records: dict[str, dict]
    geometries: dict[str, dict]

    def selected_geometry(self, observation_id: str) -> dict | None:
        """Use only the selection pinned to this revision, when the index exists."""
        if self.detail["item"]["geometry_index_available"]:
            return self.geometries.get(observation_id)
        return None


class ReadRepository(Protocol):
    """Deployment-scoped immutable reads, independent of a database dialect."""

    snapshot: str

    def catalog(self, operation: str) -> Sequence[dict]: ...

    def dataset(self, dataset_id: str) -> DatasetSnapshot | None: ...

    def run(self, run_id: str) -> dict | None: ...

    def results(self, operation: str, run_id: str) -> Sequence[dict]: ...

    def run_results(self, operation: str, run_id: str) -> tuple[dict, Sequence[dict]] | None: ...
