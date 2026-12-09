"""FastAPI transport for the authoritative v1 routes."""

import logging
from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import ClientDisconnect

from backend.app.config import Settings
from backend.app.repositories import CATALOG_KEYS, RESULT_KEYS, ReadRepository
from backend.app.repositories.fixtures import FixtureRepository
from backend.app.schemas.contract import Contract, get_contract
from backend.app.services.catalog import Catalog
from backend.app.services.configuration import Configurations
from backend.app.services.errors import ProblemError, not_found
from backend.app.services.pagination import Pages
from backend.scientific_core import SCHEMA_VERSION

from .http import HTTPIntake, new_request_id, parameters, problem_response, request_body

_LOG = logging.getLogger(__name__)
_CATALOG = frozenset(CATALOG_KEYS)
_RESULTS = frozenset(RESULT_KEYS)


def _features() -> list[dict]:
    return [
        {"key": key, "status": status, "reason": reason}
        for key, status, reason in (
            ("synthetic-fixtures", "AVAILABLE", "Immutable, synthetic fixtures over HTTP."),
            ("association:haversine", "NOT_IMPLEMENTED", "Experimental specification only."),
            ("association:footprint", "NOT_IMPLEMENTED", "Proposed specification only."),
            ("run-submission", "DISABLED", "This deployment admits no numerical runs."),
            ("live-ingestion", "DISABLED", "Only the local synthetic dataset is exposed."),
            (
                "export-generation",
                "NOT_IMPLEMENTED",
                "Only synthetic export metadata is available.",
            ),
        )
    ]


class Operations:
    def __init__(self, contract: Contract, repository: ReadRepository, pages: Pages) -> None:
        self.contract = contract
        self.catalog = Catalog(repository, pages)
        self.configurations = Configurations(repository, self.catalog)

    def dispatch(self, operation: str, path_id: str | None, query: dict, body: dict | None) -> dict:
        if operation in _CATALOG or operation in _RESULTS or operation == "listObservations":
            limit, cursor = query.pop("limit"), query.pop("cursor", None)
            if operation in _CATALOG:
                return self.catalog.catalog_page(operation, limit=limit, cursor=cursor)
            if operation in _RESULTS:
                return self.catalog.result_page(operation, path_id, limit=limit, cursor=cursor)
            return self.catalog.observation_page(
                query.pop("dataset_id"), query, limit=limit, cursor=cursor
            )
        match operation:
            case "getHealth":
                return {"status": "ok"}
            case "getCapabilities":
                return {
                    "api_major": 1,
                    "contract_version": self.contract.document["info"]["version"],
                    "scientific_schema_versions": [SCHEMA_VERSION],
                    "environment": "SYNTHETIC_MOCK",
                    "features": _features(),
                }
            case "getDataset":
                return self.catalog.dataset(path_id).detail
            case "getObservation":
                return self.catalog.observation(query["dataset_id"], path_id)
            case "validateConfiguration":
                return self.configurations.review(body)
            case "getRun":
                return self.catalog.run(path_id)
            case "submitRun":
                self.configurations.reject_submission(body)
        raise RuntimeError("Operation dispatch has no response.")


def _endpoint(operation: str, ops: Operations) -> Callable:
    contract = ops.contract

    async def handle(request: Request) -> Response:
        request_id = new_request_id()
        try:
            query = parameters(request, operation, contract)
            body = await request_body(request, operation, contract)
            result = ops.dispatch(operation, request.path_params.get("id"), query, body)
            if not contract.accepts(contract.response_schema(operation, 200), result):
                raise ValueError("Response violates the local contract.")
            headers = {"Cache-Control": "no-store"}
            if operation != "getHealth":
                headers["X-Sanyam-Data-Origin"] = "SYNTHETIC"
            return JSONResponse(result, headers=headers)
        except ProblemError as error:
            _LOG.info("request_id=%s code=%s", request_id, error.code)
            return problem_response(error, contract, request_id=request_id)
        except ClientDisconnect:
            error = ProblemError("INVALID_REQUEST", "The request body was interrupted.")
            return problem_response(error, contract, request_id=request_id)
        except Exception:
            code = "TEMPORARY_LIMITATION" if operation == "getHealth" else "INTERNAL_ERROR"
            _LOG.error("request_id=%s code=%s", request_id, code)
            return problem_response(
                ProblemError(code, "The service could not handle the request."),
                contract,
                request_id=request_id,
            )

    return handle


def create_app(
    *,
    settings: Settings | None = None,
    repository: ReadRepository | None = None,
    pages: Pages | None = None,
) -> FastAPI:
    """Construct the loopback synthetic application without database or network access."""
    settings = settings if settings is not None else Settings()
    contract = get_contract()
    ops = Operations(
        contract,
        repository if repository is not None else FixtureRepository(),
        pages if pages is not None else Pages(settings.cursor_ttl_seconds),
    )
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None, redirect_slashes=False)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Accept", "Content-Type", "Idempotency-Key"],
        expose_headers=["Location", "Retry-After"],
    )
    # Starlette wraps previously added middleware. Check Host and target before CORS.
    app.add_middleware(HTTPIntake, contract=contract)

    @app.exception_handler(HTTPException)
    async def routing_problem(_request: Request, exc: HTTPException) -> Response:
        if exc.status_code == 405:
            return Response(status_code=405, headers=exc.headers)
        return problem_response(not_found(), contract, request_id=new_request_id())

    for operation, (path, method, _) in contract.operations.items():
        app.add_api_route(
            path, _endpoint(operation, ops), methods=[method], name=operation, response_model=None
        )
    return app
