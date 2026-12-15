"""Explicit local synthetic-only INT-01 composition, separate from the default launcher."""

from collections.abc import Sequence
from importlib.metadata import version
from pathlib import Path
from platform import python_version

from fastapi import FastAPI

from backend.app.api.application import create_app
from backend.app.persistence.attempt_inputs import ALG01_METHOD
from backend.app.persistence.repository import DurableRepository
from backend.app.persistence.sqlite import SQLiteStore
from backend.app.repositories.fixtures import FixtureRepository
from backend.scientific_core import ScientificBundle
from backend.scientific_core.matching.baseline import prepare_input_fingerprint, run_baseline

from .execution import Execution, Method, ScientificCoreAdapter

# Source of the accepted, unchanged numerical core.
_SCIENCE_SOURCE = "24fe18da05d2d0f9ad7f74a5b76bd7074e68fa2a"


class VerificationCatalog(FixtureRepository):
    """Extend the existing catalog in the isolated synthetic composition."""

    def __init__(self, store: SQLiteStore) -> None:
        super().__init__()
        self._store = store

    def catalog(self, operation: str) -> Sequence[dict]:
        rows = super().catalog(operation)
        if operation != "listAlgorithms":
            return rows
        baseline = next(row for row in rows if row["id"] == ALG01_METHOD[0])
        qualified = {
            dataset
            for dataset, *method in self._store.qualified_synthetic()
            if tuple(method) == ALG01_METHOD
        }
        descriptors = sorted(
            {
                descriptor
                for dataset in self._store.datasets("SYNTHETIC")
                if dataset["id"] in qualified
                for descriptor in dataset["product_descriptor_ids"]
            }
        )
        return (
            *rows,
            dict(
                baseline,
                version=ALG01_METHOD[1],
                description="Accepted experimental baseline for qualified synthetic verification.",
                verification="SOFTWARE_TESTED",
                supported_product_descriptor_ids=descriptors,
                parameters=[
                    row
                    for row in baseline["parameters"]
                    if row["field"] != "/native_confidence_filters"
                ],
                warnings=[
                    {
                        "code": "EXPERIMENTAL_METHOD",
                        "message": "Experimental thresholds and reported times.",
                    }
                ],
            ),
        )


class SyntheticVerification:
    """Opt-in ASGI application and worker sharing one explicitly selected local database."""

    def __init__(self, database: Path, *, qc_exclusion_ids: tuple[str, ...] = ()) -> None:
        self.store = SQLiteStore(database)
        self.catalog = VerificationCatalog(self.store)
        self.method = Method(
            *ALG01_METHOD,
            _SCIENCE_SOURCE,
            (
                ("python", python_version()),
                *((dep, version(dep)) for dep in ("jsonschema", "referencing", "rfc8785")),
            ),
            ScientificCoreAdapter(run_baseline, prepare_input_fingerprint),
            qc_exclusion_ids=qc_exclusion_ids,
        )
        self.worker = Execution(
            DurableRepository(self.store, self.catalog, {ALG01_METHOD}), (self.method,)
        )

    def application(self) -> FastAPI:
        """Build the existing v1 application for an isolated loopback or ASGI test."""
        return create_app(repository=self.catalog, store=self.store, methods=(self.method,))

    def register_fixture(self, detail: dict, bundle: ScientificBundle) -> dict:
        """Register and explicitly qualify a checksummed, locally supplied synthetic fixture."""
        if (
            detail["item"]["data_origin"] != "SYNTHETIC"
            or bundle.data["data_origin"] != "SYNTHETIC"
        ):
            raise ValueError("INT-01 verification only admits synthetic datasets.")
        if detail["item"]["id"] in self.worker.repository.fixture_ids:
            raise ValueError("Use a dedicated revision ID for the verification fixture.")
        admitted = self.store.register(detail, bundle)
        self.store.qualify(detail["item"]["id"], ALG01_METHOD, detail["item"]["manifest"])
        return admitted
