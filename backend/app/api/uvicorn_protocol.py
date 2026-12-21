"""Preserve the request-target byte count across Uvicorn's ASGI conversion."""

from asyncio import AbstractEventLoop
from typing import Any

import h11
from starlette.types import Receive, Scope, Send
from uvicorn import Config
from uvicorn.protocols.http.h11_impl import H11Protocol
from uvicorn.server import ServerState

from backend.app.config import DEVELOPMENT_HOST, TRUSTED_LOCAL_SYNTHETIC, WIRE_TARGET_LENGTH


class _WireConnection(h11.Connection):
    target_length: int | None = None

    def next_event(self) -> h11.Event | type[h11.NEED_DATA] | type[h11.PAUSED]:
        event = super().next_event()
        if isinstance(event, h11.Request):
            self.target_length = len(event.target)
        return event


class WireTargetHTTPProtocol(H11Protocol):
    """Bridge h11's intact request target to the application via an ASGI extension."""

    def __init__(
        self,
        config: Config,
        server_state: ServerState,
        app_state: dict[str, Any],
        _loop: AbstractEventLoop | None = None,
    ) -> None:
        super().__init__(config, server_state, app_state, _loop)
        # Uvicorn 0.56.0 reads events from self.conn and dispatches through self.app.
        # Its h11 handler starts the next request only after the current cycle completes.
        limit = config.h11_max_incomplete_event_size
        connection = (
            _WireConnection(h11.SERVER) if limit is None else _WireConnection(h11.SERVER, limit)
        )
        self.conn = connection
        application = self.app

        async def with_wire_length(scope: Scope, receive: Receive, send: Send) -> None:
            scope.setdefault("extensions", {})[WIRE_TARGET_LENGTH] = {
                "bytes": connection.target_length
            }
            if (
                config.host == DEVELOPMENT_HOST
                and not config.proxy_headers
                and not config.reload
                and config.workers == 1
                and self.client is not None
                and self.server is not None
                and self.client[0] == self.server[0] == DEVELOPMENT_HOST
            ):
                scope["extensions"][TRUSTED_LOCAL_SYNTHETIC] = True
            await application(scope, receive, send)

        self.app = with_wire_length
