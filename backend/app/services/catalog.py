"""Scope and filter immutable discovery records without changing scientific data."""

from collections.abc import Iterable
from datetime import datetime, timedelta

from backend.app.config import MAX_TIME_WINDOW_DAYS
from backend.app.repositories import (
    CATALOG_KEYS,
    RESULT_KEYS,
    DatasetSnapshot,
    ReadRepository,
)
from backend.scientific_core.timestamps import parse_utc

from .errors import ProblemError, issue, not_found
from .pagination import Pages, SortKey

_PRODUCT_FILTER_FIELDS = {
    "instrument": "instrument",
    "platform": "platform",
    "product": "product_code",
    "descriptor_id": "descriptor_id",
    "collection": "collection",
    "processing_mode": "processing_mode",
}


def position_in_bbox(position: list[float] | None, bounds: list[float]) -> bool:
    """Test a CRS84 point against inclusive boundaries, including the shared seam."""
    if position is None:
        return False
    west, south, east, north = bounds
    lon, lat = position
    if not south <= lat <= north:
        return False
    if east < west:
        return lon >= west or lon <= east
    return west <= lon <= east or (east == 180 and lon == -180)


def _observation_key(row: dict) -> SortKey:
    utc = row["acquisition"]["utc"]
    return (
        utc is None,
        parse_utc(utc).isoformat(timespec="microseconds") if utc is not None else "",
        row["observation_id"],
    )


def _geometry_class(row: dict, dataset: DatasetSnapshot) -> str:
    selected = dataset.selected_geometry(row["observation_id"])
    geometry = selected["geometry"] if selected is not None else None
    if geometry is not None and geometry["type"] in {"Polygon", "MultiPolygon"}:
        return "FOOTPRINT_AVAILABLE"
    if row["position"] is not None or (geometry is not None and geometry["type"] == "Point"):
        return "POINT_ONLY"
    return "NONE"


def _time_filter(filters: dict) -> tuple[datetime | None, datetime | None]:
    start, end = (filters.get(key) for key in ("acquired_from", "acquired_to"))
    if start is None and end is None:
        return None, None
    if start is None or end is None:
        raise ProblemError("INVALID_REQUEST", "Provide both acquisition bounds.")
    start, end = parse_utc(start), parse_utc(end)
    if end <= start:
        raise ProblemError("INVALID_REQUEST", "Acquisition bounds must be increasing.")
    if end - start > timedelta(days=MAX_TIME_WINDOW_DAYS):
        raise ProblemError("INVALID_PARAMETER", "The acquisition window exceeds 366 days.")
    return start, end


def _filter_observations(dataset: DatasetSnapshot, filters: dict) -> Iterable[dict]:
    start, end = _time_filter(filters)
    bbox = filters.get("bbox")
    if bbox is not None and (bbox[0] == bbox[2] or bbox[1] >= bbox[3]):
        raise ProblemError("INVALID_REQUEST", "The bounding box must have positive extent.")
    geometry = filters.get("geometry")
    if geometry and not dataset.detail["item"]["geometry_index_available"]:
        raise ProblemError("UNSUPPORTED_FILTER", "This dataset has no selected geometry index.")
    native = filters.get("native_confidence")
    if native is not None:
        if filters.get("descriptor_id") != native["descriptor_id"]:
            raise ProblemError(
                "UNSUPPORTED_FILTER", "Native confidence requires the exact descriptor filter."
            )
        raise ProblemError(
            "UNSUPPORTED_FILTER", "This deployment has no qualified native confidence schemes."
        )

    for row in dataset.observations:
        product = dataset.products[row["descriptor_id"]]
        if any(
            product[column] != filters[name]
            for name, column in _PRODUCT_FILTER_FIELDS.items()
            if name in filters
        ):
            continue
        utc = row["acquisition"]["utc"]
        if start is not None and (utc is None or not start <= parse_utc(utc) < end):
            continue
        if bbox is not None and not position_in_bbox(row["position"], bbox):
            continue
        if geometry and geometry != _geometry_class(row, dataset):
            continue
        yield row


def resolve_dataset(repository: ReadRepository, dataset_id: str) -> DatasetSnapshot:
    value = repository.dataset(dataset_id)
    if value is None:
        raise not_found()
    return value


class Catalog:
    def __init__(self, repository: ReadRepository, pages: Pages) -> None:
        self._repository = repository
        self._pages = pages

    def dataset(self, dataset_id: str) -> DatasetSnapshot:
        return resolve_dataset(self._repository, dataset_id)

    def catalog_page(self, operation: str, *, limit: int, cursor: str | None) -> dict:
        columns = CATALOG_KEYS[operation]
        return self._pages.page(
            lambda: self._repository.catalog(operation),
            key=lambda row: tuple(row[column] for column in columns),
            scope=(
                operation,
                self._repository.snapshot,
                list(columns),
            ),
            limit=limit,
            cursor=cursor,
            retain_snapshot=True,
        )

    def observation_page(
        self, dataset_id: str, filters: dict, *, limit: int, cursor: str | None
    ) -> dict:
        dataset = self.dataset(dataset_id)
        rows = tuple(_filter_observations(dataset, filters))
        return self._pages.page(
            rows,
            key=_observation_key,
            scope=(
                "listObservations",
                self._repository.snapshot,
                "utc-then-id-v1",
                dataset_id,
                filters,
            ),
            limit=limit,
            cursor=cursor,
        )

    def observation(self, dataset_id: str, observation_id: str) -> dict:
        dataset = self.dataset(dataset_id)
        for row in dataset.observations:
            if row["observation_id"] != observation_id:
                continue
            warnings = list(dataset.detail["warnings"])
            if row["acquisition"]["precision"] == "MINUTE":
                warnings.append(
                    issue("TIMESTAMP_PRECISION", "The synthetic source reports minute precision.")
                )
            return {
                "observation": row,
                "source_record": dataset.source_records[row["source_record_id"]],
                "geometry": dataset.selected_geometry(observation_id),
                "warnings": warnings,
            }
        raise not_found()

    def run(self, run_id: str) -> dict:
        view = self._repository.run(run_id)
        if view is None:
            raise not_found()
        self.dataset(view["dataset_id"])
        return view

    def result_page(self, operation: str, run_id: str, *, limit: int, cursor: str | None) -> dict:
        snapshot = self._repository.run_results(operation, run_id)
        if snapshot is None:
            raise not_found()
        view, rows = snapshot
        self.dataset(view["dataset_id"])
        if (
            operation in {"listAssociations", "listDispositions"}
            and view["run"]["status"] != "COMPLETED"
        ):
            raise ProblemError("RESULTS_NOT_READY", "Published results are unavailable.")
        columns = RESULT_KEYS[operation]
        return self._pages.page(
            rows,
            key=lambda row: tuple(row[column] for column in columns),
            scope=(
                operation,
                self._repository.snapshot,
                list(columns),
                view["dataset_id"],
                run_id,
            ),
            limit=limit,
            cursor=cursor,
            retain_snapshot=operation == "listEvidence",
        )
