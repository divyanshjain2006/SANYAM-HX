"""FastAPI transport for the authoritative v1 routes."""

import asyncio
import logging
from collections.abc import Callable, Sequence
from contextlib import suppress
from threading import Event
from time import monotonic

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import ClientDisconnect

from backend.app.config import TRUSTED_LOCAL_SYNTHETIC, Settings
from backend.app.persistence.repository import DurableRepository
from backend.app.persistence.grouped_budget import ADMISSION_SECONDS, busy, require_time
from backend.app.persistence.sqlite import SQLiteStore
from backend.app.repositories import CATALOG_KEYS, RESULT_KEYS, ReadRepository
from backend.app.repositories.fixtures import FixtureRepository
from backend.app.schemas.contract import Contract, get_contract
from backend.app.services.catalog import Catalog
from backend.app.services.configuration import Configurations, resolve_research_preset
from backend.app.services.errors import ProblemError, not_found
from backend.app.services.execution import Execution, Method
from backend.app.services.experiments import Experiments
from backend.app.services.pagination import Pages
from backend.app.services.run_discovery import RunDiscovery, unavailable
from backend.scientific_core import SCHEMA_VERSION

from .http import HTTPIntake, new_request_id, parameters, problem_response, request_body

_LOG = logging.getLogger(__name__)
_CATALOG = frozenset(CATALOG_KEYS)
_RESULTS = frozenset(RESULT_KEYS)
_OPT_IN = {"resolveConfiguration": "configuration-resolution", "listRuns": "run-discovery"}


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
        *,
        discovery: RunDiscovery | None = None,
        resolver: DurableRepository | None = None,
        experiments: Experiments | None = None,
    ) -> None:
        self.contract = contract
        self.execution = execution
        self.resolver = resolver
        self.discovery = discovery
        self.experiments = experiments
        self.catalog = Catalog(repository, pages)
        self.configurations = execution.configurations if execution else Configurations(repository)

    def dispatch(
        self,
        operation: str,
        path_id: str | None,
        query: dict,
        body: dict | None,
        idempotency_key: str | None = None,
        trusted: bool = False,
        cancelled: Callable[[], bool] = lambda: False,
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
        enabled = {
            "resolveConfiguration": trusted and self.resolver is not None,
            "listRuns": trusted and self.discovery is not None,
        }
        if operation in _OPT_IN and not enabled[operation]:
            raise unavailable()
        match operation:
            case "getHealth":
                return {"status": "ok"}
            case "getCapabilities":
                return {
                    "api_major": 1,
                    "contract_version": self.contract.document["info"]["version"],
                    "scientific_schema_versions": [SCHEMA_VERSION],
                    "environment": "SYNTHETIC_MOCK",
                    "features": _features(self.execution)
                    + [
                        {
                            "key": capability,
                            "status": "AVAILABLE" if enabled[route] else "DISABLED",
                            "reason": (
                                "Enabled on the trusted local synthetic deployment."
                                if enabled[route]
                                else "Disabled for this deployment."
                            ),
                        }
                        for route, capability in _OPT_IN.items()
                    ]
                    + [
                        {
                            "key": "grouped-sensitivity",
                            "status": "AVAILABLE" if trusted and self.experiments else "DISABLED",
                            "reason": (
                                None
                                if trusted and self.experiments
                                else "Grouped sensitivity is disabled for this deployment."
                            ),
                        }
                    ],
                }
            case "getDataset":
                return self.catalog.dataset(path_id).detail
            case "getObservation":
                return self.catalog.observation(query["dataset_id"], path_id)
            case "resolveConfiguration":
                assert self.resolver is not None
                check_binding = self.execution.check_alg01_binding if self.execution else None
                return resolve_research_preset(self.resolver, body, check_binding)
            case "listRuns":
                assert self.discovery is not None
                return self.discovery.page(
                    query["limit"],
                    query.get("cursor"),
                    query.get("dataset_id"),
                    query.get("status"),
                    lambda: "local-synthetic-v1" if trusted else None,
                    cancelled=cancelled,
                )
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


async def _discover(request: Request, ops: Operations, query: dict, trusted: bool) -> dict:
    cancelled = Event()

    async def watch_disconnect() -> None:
        while (await request.receive())["type"] != "http.disconnect":
            pass
        cancelled.set()

    watcher = asyncio.create_task(watch_disconnect())
    try:
        return await run_in_threadpool(
            ops.dispatch, "listRuns", None, query, None, None, trusted, cancelled.is_set
        )
    finally:
        cancelled.set()
        watcher.cancel()
        with suppress(asyncio.CancelledError):
            await watcher


async def _submit_experiment(request: Request, ops: Operations) -> Response:
    deadline = monotonic() + ADMISSION_SECONDS
    try:
        async with asyncio.timeout(max(0, deadline - monotonic())):
            parameters(request, "submitExperiment", ops.contract)
            body = await request_body(request, "submitExperiment", ops.contract)
            trusted = request.scope.get("extensions", {}).get(TRUSTED_LOCAL_SYNTHETIC) is True
            if not trusted or ops.experiments is None:
                raise unavailable()
            encoded, uri = await asyncio.to_thread(
                ops.experiments.admit,
                body,
                request.headers["idempotency-key"],
                deadline=deadline,
            )
            response = Response(
                encoded,
                status_code=202,
                media_type="application/json",
                headers={
                    "Cache-Control": "no-store",
                    "X-Sanyam-Data-Origin": "SYNTHETIC",
                    "Location": uri,
                },
            )
            require_time(deadline)
            return response
    except TimeoutError:
        # A synchronous writer retains ownership until SQLite has settled.
        raise busy() from None


def _endpoint(operation: str, ops: Operations) -> Callable:
    contract = ops.contract

    async def handle(request: Request) -> Response:
        request_id = new_request_id()
        try:
            if operation == "submitExperiment":
                return await _submit_experiment(request, ops)
            query = parameters(request, operation, contract)
            body = await request_body(request, operation, contract)
            key = request.headers.get("idempotency-key") if operation == "submitRun" else None
            trusted = request.scope.get("extensions", {}).get(TRUSTED_LOCAL_SYNTHETIC) is True
            if operation == "getExperiment":
                if not trusted or ops.experiments is None:
                    raise unavailable()
                headers = {"Cache-Control": "no-store", "X-Sanyam-Data-Origin": "SYNTHETIC"}
                encoded = await run_in_threadpool(
                    ops.experiments.inspect, request.path_params["id"]
                )
                return Response(
                    encoded, status_code=200, media_type="application/json", headers=headers
                )
            if operation == "listRuns":
                result = await _discover(request, ops, query, trusted)
            else:
                result = await run_in_threadpool(
                    ops.dispatch,
                    operation,
                    request.path_params.get("id"),
                    query,
                    body,
                    key,
                    trusted,
                )
            status = 202 if operation == "submitRun" else 200
            # Discovery validates its page inside the construction deadline and before retention.
            if operation != "listRuns" and not contract.accepts(
                contract.response_schema(operation, status), result
            ):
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
    experiments: Experiments | None = None,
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
    if experiments is not None and experiments.store is not store:
        raise ValueError("Grouped operations require the same explicitly provisioned store.")
    durable = reads if isinstance(reads, DurableRepository) else None
    ops = Operations(
        contract,
        reads,
        pages or Pages(settings.cursor_ttl_seconds),
        execution,
        experiments=experiments,
        resolver=durable if settings.configuration_resolution else None,
        discovery=RunDiscovery(durable) if durable is not None and settings.run_discovery else None,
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
