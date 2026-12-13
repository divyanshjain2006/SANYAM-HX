"""Start the synthetic application on the IPv4 loopback interface."""

from argparse import ArgumentParser
from pathlib import Path

import uvicorn

from .api.application import create_app
from .api.uvicorn_protocol import WireTargetHTTPProtocol
from .config import DEVELOPMENT_HOST
from .persistence.sqlite import SQLiteStore


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, help="Optional local SQLite database file")
    database = parser.parse_args().database
    uvicorn.run(
        create_app(store=SQLiteStore(database) if database is not None else None),
        host=DEVELOPMENT_HOST,
        port=8000,
        http=WireTargetHTTPProtocol,
        ws="none",
        proxy_headers=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
