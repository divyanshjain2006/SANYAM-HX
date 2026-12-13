"""FastAPI transport for the authoritative v1 routes."""

import logging
from collections.abc import Callable, Sequence

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import ClientDisconnect

from backend.app.config import Settings
from backend.app.persistence.repository import DurableRepository
from backend.app.persistence.sqlite import SQLiteStore
from backend.app.repositories import CATALOG_KEYS, RESULT_KEYS, ReadRepository
from backend.app.repositories.fixtures import FixtureRepository
from backend.app.schemas.contract import Contract, get_contract
from backend.app.services.catalog import Catalog
from backend.app.services.configuration import Configurations
from backend.app.services.errors import ProblemError, not_found
from backend.app.services.execution import Execution, Method
from backend.app.services.pagination import Pages
from backend.scientific_core import SCHEMA_VERSION

from .http import HTTPIntake, new_request_id, parameters, problem_response, request_body

_LOG = logging.getLogger(__name__)
_CATALOG = frozenset(CATALOG_KEYS)
_RESULTS = frozenset(RESULT_KEYS)


def _features(execution: Execution | None) -> list[dict]:
    features = [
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
    active = execution.active_methods() if execution is not None else set()
    for feature in features:
        if (
            (feature["key"] == "run-submission" and active)
            or (feature["key"] == "association:haversine" and "HAVERSINE_BASELINE" in active)
            or (feature["key"] == "association:footprint" and "DETERMINISTIC_FOOTPRINT" in active)
        ):
            feature.update(
                status="AVAILABLE", reason="Available for a qualified synthetic dataset."
            )
    return features


class Operations:
    def __init__(
        self,
        contract: Contract,
        repository: ReadRepository,
        pages: Pages,
        execution: Execution | None = None,
    ) -> None:
        self.contract = contract
        self.execution = execution
        self.catalog = Catalog(repository, pages)
        self.configurations = execution.configurations if execution else Configurations(repository)

    def dispatch(
        self,
        operation: str,
        path_id: str | None,
        query: dict,
        body: dict | None,
        idempotency_key: str | None = None,
    ) -> dict:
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
                    "features": _features(self.execution),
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
                if self.execution is None:
                    return self.configurations.submission(
                        self.catalog.dataset(body["dataset_id"]), body["configuration"]
                    )
                assert idempotency_key is not None
                return self.execution.admit(
                    body["dataset_id"],
                    body["configuration"],
                    body.get("experiment_label"),
                    idempotency_key,
                )
        raise RuntimeError("Operation dispatch has no response.")


def _endpoint(operation: str, ops: Operations) -> Callable:
    contract = ops.contract

    async def handle(request: Request) -> Response:
        request_id = new_request_id()
        try:
            query = parameters(request, operation, contract)
            body = await request_body(request, operation, contract)
            key = request.headers.get("idempotency-key") if operation == "submitRun" else None
            result = await run_in_threadpool(
                ops.dispatch, operation, request.path_params.get("id"), query, body, key
            )
            status = 202 if operation == "submitRun" else 200
            if not contract.accepts(contract.response_schema(operation, status), result):
                raise ValueError("Response violates the local contract.")
            headers = {"Cache-Control": "no-store"}
            if operation != "getHealth":
                headers["X-Sanyam-Data-Origin"] = "SYNTHETIC"
            if status == 202:
                headers["Location"] = f"/api/v1/runs/{result['run_id']}"
            return JSONResponse(result, status_code=status, headers=headers)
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
    store: SQLiteStore | None = None,
    methods: Sequence[Method] = (),
) -> FastAPI:
    """Construct the loopback synthetic application without database or network access."""
    settings = settings if settings is not None else Settings()
    contract = get_contract()
    if methods and store is None:
        raise ValueError("Execution methods require a durable store.")
    reads = repository if repository is not None else FixtureRepository()
    execution = None
    if store is not None:
        reads = DurableRepository(
            store, reads, {(method.algorithm, method.version) for method in methods if method.ready}
        )
        execution = Execution(reads, methods)
    ops = Operations(contract, reads, pages or Pages(settings.cursor_ttl_seconds), execution)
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
