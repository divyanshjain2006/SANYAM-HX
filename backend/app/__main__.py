"""Start the synthetic application on the IPv4 loopback interface."""

from argparse import ArgumentParser
from pathlib import Path

import uvicorn

from .api.application import create_app
from .api.uvicorn_protocol import WireTargetHTTPProtocol
from .config import DEVELOPMENT_HOST, Settings
from .persistence.sqlite import SQLiteStore


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, help="Optional local SQLite database file")
    parser.add_argument("--configuration-resolution", action="store_true")
    parser.add_argument("--run-discovery", action="store_true")
    options = parser.parse_args()
    if options.database is None and (options.configuration_resolution or options.run_discovery):
        parser.error("API-02 operations require --database.")
    uvicorn.run(
        create_app(
            store=SQLiteStore(options.database) if options.database is not None else None,
            settings=Settings(
                configuration_resolution=options.configuration_resolution,
                run_discovery=options.run_discovery,
            ),
        ),
        host=DEVELOPMENT_HOST,
        port=8000,
        http=WireTargetHTTPProtocol,
        ws="none",
        proxy_headers=False,
        workers=1,
        access_log=False,
    )


if __name__ == "__main__":
    main()
