"""Start the Task 010B synthetic application on the IPv4 loopback interface."""

import uvicorn

from .api.application import create_app
from .api.uvicorn_protocol import WireTargetHTTPProtocol
from .config import DEVELOPMENT_HOST


def main() -> None:
    uvicorn.run(
        create_app(),
        host=DEVELOPMENT_HOST,
        port=8000,
        http=WireTargetHTTPProtocol,
        ws="none",
        proxy_headers=False,
        access_log=False,
    )


if __name__ == "__main__":
    main()
