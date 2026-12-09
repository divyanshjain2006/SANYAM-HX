"""Strict request admission and safe Problem responses for FastAPI."""

import re
from urllib.parse import parse_qsl
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from backend.app.config import (
    DEVELOPMENT_HOST,
    MAX_JSON_BYTES,
    MAX_TARGET_BYTES,
    WIRE_TARGET_LENGTH,
)
from backend.app.schemas.contract import Contract
from backend.app.services.errors import ProblemError, issue
from backend.scientific_core import ScientificError, parse_json

_BAD_ESCAPE = re.compile(rb"%(?![0-9a-fA-F]{2})")
_DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")


class HTTPIntake:
    """Enforce the local Host policy and target bound on all HTTP requests."""

    def __init__(self, app: ASGIApp, contract: Contract) -> None:
        self.app = app
        self.contract = contract

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            problem = _intake_problem(scope)
            if problem is not None:
                response = problem_response(problem, self.contract, request_id=new_request_id())
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)


def _intake_problem(scope: Scope) -> ProblemError | None:
    hosts = Headers(scope=scope).getlist("host")
    if len(hosts) != 1:
        return ProblemError("INVALID_REQUEST", "Invalid Host header.")
    host, separator, port = hosts[0].partition(":")
    if host.lower() not in {DEVELOPMENT_HOST, "localhost"} or (
        separator and not re.fullmatch(r"[0-9]+", port)
    ):
        return ProblemError("INVALID_REQUEST", "Invalid Host header.")
    length = scope.get("extensions", {}).get(WIRE_TARGET_LENGTH, {}).get("bytes")
    if type(length) is not int or length < 1:
        return ProblemError("TEMPORARY_LIMITATION", "Request target length is unavailable.")
    if length > MAX_TARGET_BYTES:
        return ProblemError("REQUEST_TOO_LARGE", "Request target exceeds 8 KiB.")
    return None


def _query_pairs(raw: bytes) -> list[tuple[str, str]]:
    try:
        if _BAD_ESCAPE.search(raw):
            raise ValueError
        return parse_qsl(
            raw.decode("ascii"), keep_blank_values=True, strict_parsing=True, errors="strict"
        )
    except (UnicodeError, ValueError):
        raise ProblemError("INVALID_REQUEST", "Malformed query string.") from None


def _query_value(name: str, raw: str, parameter: dict, contract: Contract) -> object:
    shape = parameter.get("schema")
    try:
        if name == "limit":
            if not re.fullmatch(r"[0-9]{1,3}", raw):
                raise ValueError
            value = int(raw)
        elif name == "bbox":
            components = raw.split(",")
            if len(components) != 4 or not all(_DECIMAL.fullmatch(v) for v in components):
                raise ValueError
            value = parse_json("[" + raw + "]")
        elif "content" in parameter:
            shape = parameter["content"]["application/json"]["schema"]
            value = parse_json(raw)
        else:
            value = raw
        if not contract.accepts(shape, value):
            raise ValueError
        return value
    except (ScientificError, ValueError):
        code = "INVALID_CURSOR" if name == "cursor" else "INVALID_REQUEST"
        message = "A query value violates the approved format or range."
        raise ProblemError(code, message, issues=(issue(code, message, name),)) from None


def parameters(request: Request, operation: str, contract: Contract) -> dict:
    """Validate exactly the query, path and required header parameters in OpenAPI."""
    raw_query = request.scope["query_string"]
    definitions = contract.parameters(operation)
    permitted = {param["name"]: param for param in definitions if param["in"] == "query"}
    parsed = {}
    for name, raw in _query_pairs(raw_query) if raw_query else ():
        if name not in permitted or name in parsed:
            raise ProblemError("INVALID_REQUEST", "Unknown or repeated query parameter.")
        parsed[name] = _query_value(name, raw, permitted[name], contract)

    for parameter in definitions:
        name = parameter["name"]
        match parameter["in"]:
            case "query":
                if parameter["required"] and name not in parsed:
                    raise ProblemError("INVALID_REQUEST", "A required query parameter is missing.")
                if name == "limit":
                    parsed.setdefault(name, parameter["schema"]["default"])
            case "path":
                value = request.path_params[name]
                if not contract.accepts(parameter["schema"], value):
                    raise ProblemError("INVALID_REQUEST", "A path identifier is malformed.")
            case "header":
                values = request.headers.getlist(name)
                if len(values) != 1 or not contract.accepts(parameter["schema"], values[0]):
                    raise ProblemError(
                        "INVALID_REQUEST", "A required header is missing or invalid."
                    )
    return parsed


async def _bounded_body(request: Request) -> bytes:
    size = request.headers.get("content-length")
    if size is not None:
        if not re.fullmatch(r"[0-9]+", size):
            raise ProblemError("INVALID_REQUEST", "The request content length is invalid.")
        significant = size.lstrip("0") or "0"
        if len(significant) > 5 or int(significant) > MAX_JSON_BYTES:
            raise ProblemError("REQUEST_TOO_LARGE", "Request body exceeds 64 KiB.")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_JSON_BYTES:
            raise ProblemError("REQUEST_TOO_LARGE", "Request body exceeds 64 KiB.")
        body.extend(chunk)
    return bytes(body)


async def request_body(request: Request, operation: str, contract: Contract) -> dict | None:
    raw = await _bounded_body(request)
    if request.method == "GET":
        if raw:
            raise ProblemError("INVALID_REQUEST", "This operation accepts no request body.")
        return None

    media = request.headers.getlist("content-type")
    encoding = request.headers.get("content-encoding", "identity").strip().lower()
    if (
        len(media) != 1
        or media[0].split(";", 1)[0].strip().lower() != "application/json"
        or encoding != "identity"
    ):
        raise ProblemError("UNSUPPORTED_MEDIA_TYPE", "Send an uncompressed UTF-8 JSON body.")
    try:
        value = parse_json(raw)
    except ScientificError as error:
        raise ProblemError("INVALID_REQUEST", error.diagnostic.message) from None
    if not contract.accepts(contract.request_schema(operation), value):
        raise ProblemError("INVALID_PARAMETER", "The JSON body does not match the request schema.")
    return value


def problem_response(problem: ProblemError, contract: Contract, *, request_id: str) -> JSONResponse:
    status = contract.error_status[problem.code]
    return JSONResponse(
        {
            "code": problem.code,
            "message": problem.message,
            "status": status,
            "request_id": request_id,
            "issues": list(problem.issues),
        },
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )


def new_request_id() -> str:
    return uuid4().hex
