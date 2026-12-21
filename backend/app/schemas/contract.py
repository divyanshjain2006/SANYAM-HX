"""Validate HTTP payloads using the authoritative checkout-local schema tree."""

import re
from functools import cache
from urllib.parse import urljoin

from jsonschema import Draft202012Validator, FormatChecker, ValidationError
from jsonschema.validators import extend
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from backend.scientific_core import ScientificError, read_json
from backend.scientific_core.schema import ROOT, SCHEMA_PATH
from backend.scientific_core.timestamps import parse_utc

API_PATH = ROOT / "contracts/api/v1/openapi.json"


def _contract_pattern(validator, pattern, value, _schema):
    # The approved whole-value patterns use an unescaped terminal dollar.
    # ECMAScript without multiline mode requires the true end of input there.
    # Preserve search semantics for the other patterns, including Location.
    if pattern.startswith("^") and pattern.endswith("$") and not pattern.endswith(r"\$"):
        pattern = pattern[:-1] + r"\Z"
    if validator.is_type(value, "string") and not re.search(pattern, value, flags=re.ASCII):
        yield ValidationError("String does not match the contract pattern.")


_ContractValidator = extend(Draft202012Validator, {"pattern": _contract_pattern})


class Contract:
    def __init__(self) -> None:
        self.document = read_json(API_PATH)
        self.base = API_PATH.as_uri()
        self.operations = {
            operation["operationId"]: (path, method.upper(), operation)
            for path, methods in self.document["paths"].items()
            for method, operation in methods.items()
        }
        self.error_status = self.document["x-error-status"]
        # Registry() denies every unresolved URI. Local references preserve their source base.
        self.registry = Registry().with_resources(
            (uri, Resource.from_contents(doc, default_specification=DRAFT202012))
            for uri, doc in (
                (self.base, self.document),
                (SCHEMA_PATH.as_uri(), read_json(SCHEMA_PATH)),
            )
        )
        self.formats = FormatChecker(formats=())
        self.formats.checks("date-time", raises=ScientificError)(parse_utc)

    def dereference(self, node: dict) -> dict:
        if "$ref" in node:
            return self.registry.resolver(self.base).lookup(node["$ref"]).contents
        return node

    def validator(self, shape: dict) -> Draft202012Validator:
        if "$ref" in shape:
            shape = {"$ref": urljoin(self.base, shape["$ref"])}
        return _ContractValidator(shape, registry=self.registry, format_checker=self.formats)

    def accepts(self, shape: dict, value: object) -> bool:
        return self.validator(shape).is_valid(value)

    def parameters(self, operation_id: str) -> tuple[dict, ...]:
        operation = self.operations[operation_id][2]
        return tuple(self.dereference(param) for param in operation["parameters"])

    def request_schema(self, operation_id: str) -> dict:
        operation = self.operations[operation_id][2]
        return operation["requestBody"]["content"]["application/json"]["schema"]

    def response_schema(self, operation_id: str, status: int) -> dict:
        operation = self.operations[operation_id][2]
        response = self.dereference(operation["responses"][str(status)])
        return response["content"]["application/json"]["schema"]


@cache
def get_contract() -> Contract:
    """Load the validation inventory once per process."""
    return Contract()
