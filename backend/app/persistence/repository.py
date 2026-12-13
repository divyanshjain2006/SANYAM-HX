"""Expose durable synthetic records through the accepted read repository port."""

from collections.abc import Sequence

from backend.app.repositories import DatasetSnapshot, ReadRepository

from .sqlite import SQLiteStore


class DurableRepository:
    def __init__(
        self, store: SQLiteStore, fixtures: ReadRepository, configured: set[tuple[str, str]]
    ) -> None:
        self.store = store
        self.fixtures = fixtures
        self.snapshot = fixtures.snapshot
        self.fixture_ids = {row["id"] for row in fixtures.catalog("listDatasets")}
        known = {(row["id"], row["version"]) for row in fixtures.catalog("listAlgorithms")}
        if not configured <= known:
            raise ValueError("Execution methods must match the existing method registry.")
        self.configured = frozenset(configured)

    def active_methods(self) -> set[tuple[str, str]]:
        return self.configured & {
            (method, version)
            for dataset, method, version in self.store.qualified_synthetic()
            if dataset not in self.fixture_ids
        }

    def catalog(self, operation: str) -> Sequence[dict]:
        base = self.fixtures.catalog(operation)
        if operation == "listAlgorithms":
            active = self.active_methods()
            return tuple(
                dict(
                    row,
                    availability="EXECUTABLE",
                    description="Available for qualified synthetic datasets.",
                )
                if (row["id"], row["version"]) in active
                else row
                for row in base
            )
        if operation not in {"listDatasets", "listProducts"}:
            return base
        datasets = [
            row for row in self.store.datasets("SYNTHETIC") if row["id"] not in self.fixture_ids
        ]
        if operation == "listDatasets":
            return (*base, *datasets)
        if operation == "listProducts":
            products = {row["descriptor_id"]: row for row in base}
            for item in datasets:
                snapshot = self.store.dataset(item["id"], "SYNTHETIC")
                assert snapshot is not None  # Dataset membership is append-only.
                products.update(snapshot.products)
            return tuple(products.values())
        return base

    def dataset(self, dataset_id: str) -> DatasetSnapshot | None:
        fixture = self.fixtures.dataset(dataset_id)
        return fixture if fixture is not None else self.store.dataset(dataset_id, "SYNTHETIC")

    def run(self, run_id: str) -> dict | None:
        fixture = self.fixtures.run(run_id)
        if fixture is not None:
            return fixture
        run = self.store.run(run_id)
        if run is not None and run["run"]["data_origin"] == "SYNTHETIC":
            return run
        return None

    def results(self, operation: str, run_id: str) -> Sequence[dict]:
        if self.fixtures.run(run_id) is not None:
            return self.fixtures.results(operation, run_id)
        if self.run(run_id) is None:
            return ()
        return self.store.results(operation, run_id)
