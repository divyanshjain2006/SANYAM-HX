"""Run the browser demo against a private synthetic SQLite store."""

import json
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
from uuid import UUID

import uvicorn

from backend.app.api.application import create_app
from backend.app.api.uvicorn_protocol import WireTargetHTTPProtocol
from backend.app.config import DEVELOPMENT_HOST, Settings
from backend.app.persistence.attempt_inputs import ALG01_METHOD
from backend.app.persistence.execution_origin import ALG01_COMPUTED, ORIGIN_FIELD
from backend.app.services.int01 import SyntheticVerification
from backend.scientific_core.fixtures import load_synthetic_bundle

DATASET = "dataset:alg01-local-demo"


def initialize(environment: SyntheticVerification) -> None:
    detail = deepcopy(environment.catalog.dataset("dataset:synthetic-006").detail)
    detail["item"].update(id=DATASET, label="Computed ALG-01 demo (synthetic)")
    environment.register_fixture(detail, load_synthetic_bundle())
    print(f"Registered {DATASET} in {environment.store.filename}")


def inspect(environment: SyntheticVerification, run_id: str) -> dict:
    store = environment.store
    view, edges = store.read_run(run_id, "listAssociations")
    _, dispositions = store.read_run(run_id, "listDispositions")
    _, evidence = store.read_run(run_id, "listEvidence")
    with store.transaction() as db:
        if (
            db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchall()
        ):
            raise ValueError("Demo database integrity check failed.")
    return {
        "run": view["run"],
        "association_count": len(edges),
        "disposition_count": len(dispositions),
        "evidence": evidence,
        "sqlite_integrity": "ok",
    }


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Register the fixture in a new database.")
    commands.add_parser("serve", help="Serve the demo API on IPv4 loopback.")
    for name in ("execute", "inspect"):
        commands.add_parser(name).add_argument("run_id")
    options = parser.parse_args()

    database = options.database
    if options.command == "init":
        if database.exists() or database.is_symlink():
            parser.error("Choose a new demo database path for init.")
        initialize(SyntheticVerification(database))
        return
    if not database.is_file() or database.is_symlink():
        parser.error("Use the existing private demo database created by init.")
    environment = SyntheticVerification(database)
    if (DATASET, *ALG01_METHOD) not in environment.store.qualified_synthetic():
        parser.error("This database has no qualified demo fixture.")

    if options.command == "serve":
        app = create_app(
            store=environment.store,
            repository=environment.catalog,
            methods=(environment.method,),
            settings=Settings(configuration_resolution=True, run_discovery=True),
        )
        uvicorn.run(
            app,
            host=DEVELOPMENT_HOST,
            port=8000,
            http=WireTargetHTTPProtocol,
            ws="none",
            proxy_headers=False,
            workers=1,
            access_log=False,
        )
        return

    try:
        valid = (
            options.run_id.startswith("run:")
            and str(UUID(options.run_id[4:])) == (options.run_id[4:])
        )
    except ValueError:
        valid = False
    if not valid:
        parser.error("Use the run ID from the browser receipt.")
    view = environment.store.run(options.run_id)
    if (
        not view
        or view["dataset_id"] != DATASET
        or view["run"]["execution_parameters"].get(ORIGIN_FIELD) != ALG01_COMPUTED
    ):
        parser.error("The run must belong to the computed synthetic demo.")
    if options.command == "execute":
        if view["run"]["status"] != "PLANNED":
            parser.error("Execute a planned run once. Use inspect for completed runs.")
        result = environment.worker.execute(options.run_id)
        if result["run"]["status"] != "COMPLETED":
            parser.exit(1, json.dumps(result) + "\n")
    print(json.dumps(inspect(environment, options.run_id), indent=2))


if __name__ == "__main__":
    main()
