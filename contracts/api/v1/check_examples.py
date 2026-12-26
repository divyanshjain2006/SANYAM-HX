"""Offline transport/fixture checks. Formal OpenAPI document validation is separate."""

import csv
import re
import sys
from copy import deepcopy
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin

from jsonschema import Draft202012Validator, ValidationError
from jsonschema_path import SchemaPath
from openapi_spec_validator import OpenAPIV31SpecValidator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "validation/contracts"))
from conformance import FORMATS  # noqa: E402 - resolve the shared offline checker first
from identity_vectors import parse_input  # noqa: E402 - use the shared strict loader


def load(path):
    return parse_input(path.read_text())


api_path = HERE / "openapi.json"
science_path = ROOT / "contracts/schemas/common_observation_0.1.0.schema.json"
api, science = load(api_path), load(science_path)
fixtures = load(ROOT / "contracts/examples/synthetic_api_v1.json")
api02_fixtures = load(ROOT / "contracts/examples/synthetic_api_v1_api02.json")
api03_fixtures = load(ROOT / "contracts/examples/synthetic_api_v1_api03.json")
bundle = load(ROOT / "contracts/examples/synthetic_observation_bundle.json")
docs = {api_path.as_uri(): api, science_path.as_uri(): science}
base = api_path.as_uri()
registry = Registry().with_resources(
    (uri, Resource.from_contents(doc, default_specification=DRAFT202012))
    for uri, doc in docs.items()
)


def resolve(ref, source=base):
    uri, pointer = urldefrag(urljoin(source, ref))
    node = docs[uri]
    for part in unquote(pointer).split("/")[1:]:
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def verify_refs(node, source):
    if isinstance(node, list):
        return sum(verify_refs(v, source) for v in node)
    if not isinstance(node, dict):
        return 0
    if "$ref" in node:
        resolve(node["$ref"], source)
    return int("$ref" in node) + sum(verify_refs(v, source) for v in node.values())


def validate(schema, instance):
    validator = Draft202012Validator(
        {"$ref": base + "#/components/schemas/FixtureTarget"},
        registry=registry.with_resource(
            base,
            Resource.from_contents(
                dict(
                    api,
                    components=dict(
                        api["components"],
                        schemas={
                            **api["components"]["schemas"],
                            "FixtureTarget": schema,
                        },
                    ),
                ),
                default_specification=DRAFT202012,
            ),
        ),
        format_checker=FORMATS,
    )
    validator.validate(instance)


def deref(node):
    return resolve(node["$ref"]) if "$ref" in node else node


def content_schema(node):
    return node["content"]["application/json"]["schema"]


def verify_inventory():
    with (ROOT / "docs/requirements/requirements_traceability.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    ids = {row["id"] for row in rows}
    assert len(ids) == len(rows) == 38
    inventory = (ROOT / "docs/api/v1.md").read_text()
    operations = {}
    for route, methods in api["paths"].items():
        for method, operation in methods.items():
            op_id = operation["operationId"]
            assert op_id not in operations
            operations[op_id] = (method.upper(), route, operation)
            params = [deref(p) for p in operation["parameters"]]
            required = {p["name"] for p in params if p["in"] == "path" and p["required"]}
            assert required == set(re.findall(r"\{([^}]+)\}", route))
            assert len({(p["in"], p["name"]) for p in params}) == len(params)
            requirements = operation["x-requirement-ids"]
            assert requirements and set(requirements) <= ids
            expected_priority = "P1" if op_id in {"submitExperiment", "getExperiment"} else "P0"
            assert (
                operation["x-priority"] == expected_priority
                and operation["x-implementation-milestone"]
            )
            assert (
                f"| {method.upper()} {route} | {op_id} | {', '.join(requirements)} |" in inventory
            )
    errors = api["x-error-status"]
    enum = api["components"]["schemas"]["ProblemCode"]["enum"]
    assert len(enum) == len(set(enum)) and set(enum) == set(errors)
    published_statuses = {
        int(code)
        for _, _, op in operations.values()
        for code in op["responses"]
        if int(code) >= 400
    }
    assert set(errors.values()) == published_statuses
    for model, subschema in api["components"]["schemas"].items():
        Draft202012Validator.check_schema(subschema)
        if model in (
            "Observation",
            "ProductDescriptor",
            "ProcessingRun",
            "AssociationConfig",
            "CandidateAssociation",
            "AssociationDisposition",
        ):
            assert (
                set(subschema) == {"$ref"} and resolve(subschema["$ref"]) == science["$defs"][model]
            )
    return operations


def verify_exchange(case, operations):
    method, route, operation = operations[case["operation_id"]]
    request, response = case["request"], case["response"]
    pattern = re.escape(route).replace(r"\{id\}", r"(?P<id>[^/]+)")
    match = re.fullmatch(pattern, request["path"])
    assert request["method"] == method and match and case["data_origin"] == "SYNTHETIC"
    params = [deref(p) for p in operation["parameters"]]
    sources = {
        "path": match.groupdict(),
        "query": request.get("query", {}),
        "header": request.get("headers", {}),
    }
    for location, values in sources.items():
        location_params = {p["name"]: p for p in params if p["in"] == location}
        assert set(values) <= location_params.keys()
        for name, p in location_params.items():
            assert not p["required"] or name in values
            if name in values:
                validate(p["schema"] if "schema" in p else content_schema(p), values[name])
    if "requestBody" in operation:
        validate(content_schema(operation["requestBody"]), request["body"])
    else:
        assert "body" not in request
    status = response["status"]
    described = deref(operation["responses"][str(status)])
    for name, header in described.get("headers", {}).items():
        values = response.get("headers", {})
        assert not header.get("required") or name in values
        if name in values:
            validate(header["schema"], values[name])
    body = response["body"]
    validate(content_schema(described), body)
    if status >= 400:
        assert body["status"] == status == api["x-error-status"][body["code"]]
    return body


def verify_science(named):
    transitions = api["x-run-transitions"]
    assert set(transitions) == set(
        science["$defs"]["ProcessingRun"]["properties"]["status"]["enum"]
    )
    assert set(transitions["PLANNED"]) == {"RUNNING", "FAILED", "ABORTED"}
    assert set(transitions["RUNNING"]) == {"COMPLETED", "FAILED", "ABORTED"}
    assert all(transitions[s] == [] for s in ("COMPLETED", "FAILED", "ABORTED"))
    receipt = named["synthetic_run_accepted"]
    pending, complete = named["synthetic_run_planned"], named["synthetic_run_completed"]
    run = complete["run"]
    assert receipt["status"] == pending["run"]["status"] == "PLANNED"
    assert run["status"] in transitions["RUNNING"]
    assert receipt["run_id"] == run["run_id"] == pending["run"]["run_id"]
    assert run in bundle["runs"] and complete["configuration"] in bundle["configs"]
    assert run["config_id"] == complete["configuration"]["config_id"]
    assert named["synthetic_admissible_configuration"]["configuration"] in bundle["configs"]
    assert named["synthetic_unavailable_footprint"]["verdict"] == "BLOCKED"
    assert named["synthetic_incompatible_configuration"]["configuration"] is None
    detail = named["synthetic_observation_detail"]
    assert detail["observation"] in bundle["observations"]
    assert detail["source_record"] in bundle["source_records"]
    assert detail["observation"]["source_record_id"] == detail["source_record"]["record_id"]
    assert detail["geometry"] in bundle["geometries"]
    assert detail["geometry"]["observation_id"] == detail["observation"]["observation_id"]
    edges = named["synthetic_many_to_many"]["items"]
    dispositions = named["synthetic_dispositions"]["items"]
    assert edges == sorted(bundle["candidate_associations"], key=lambda edge: edge["edge_id"])
    assert dispositions == sorted(bundle["dispositions"], key=lambda row: row["disposition_id"])
    assert all(row["run_id"] == run["run_id"] for row in edges + dispositions)
    assert all(edge["association_probability"] is None for edge in edges)
    assert {row["state"] for row in dispositions} >= {"UNMATCHED", "NOT_EVALUATED"}
    assert complete["summary"] == {
        "association_count": len(edges),
        "eligible_association_count": sum(e["outcome"] == "ELIGIBLE" for e in edges),
        "disposition_count": len(dispositions),
        "unmatched_observation_count": sum(d["state"] == "UNMATCHED" for d in dispositions),
        "unevaluated_observation_count": sum(d["state"] == "NOT_EVALUATED" for d in dispositions),
    }
    pages = [
        named[f"synthetic_observations_{stage}"]
        for stage in ("first_page", "continued", "last_page")
    ]
    assert [o for page in pages for o in page["items"]] == sorted(
        [o for o in bundle["observations"] if o["acquisition"]["utc"] == "2000-01-01T00:00:00Z"],
        key=lambda o: o["observation_id"],
    )
    assert pages[-1]["next_cursor"] is None
    for algo in named["synthetic_algorithms"]["items"]:
        for hint in algo["parameters"]:
            schema = resolve(hint["schema_ref"])
            if "default" in hint:
                validate({"$ref": hint["schema_ref"]}, hint["default"])
            assert schema
    export_rows = named["synthetic_export_metadata"]["items"]
    assert all(row["run_id"] == run["run_id"] and row["artifact"] is None for row in export_rows)


def main():
    if not __debug__:
        raise RuntimeError("Run API checks without -O")
    reference_counts = {uri: verify_refs(doc, uri) for uri, doc in docs.items()}
    operations = verify_inventory()
    cases = (
        fixtures["cases"]
        + api02_fixtures["cases"]
        + [{"data_origin": "SYNTHETIC", **case} for case in api03_fixtures["cases"]]
    )
    named = {case["name"]: verify_exchange(case, operations) for case in cases}
    assert len(named) == len(cases)
    assert set(operations) == {case["operation_id"] for case in cases}
    verify_science(named)
    mutations = [
        (
            "synthetic_observations_first_page",
            lambda c: c["request"]["query"].update(limit=201),
        ),
        (
            "synthetic_observation_detail",
            lambda c: c["request"]["query"].pop("dataset_id"),
        ),
        ("synthetic_run_accepted", lambda c: c["request"]["headers"].clear()),
        ("synthetic_run_accepted", lambda c: c["response"]["headers"].clear()),
        (
            "synthetic_run_completed",
            lambda c: c["response"]["body"].update(summary=None),
        ),
        (
            "synthetic_results_pending",
            lambda c: c["response"]["body"].update(code="CURSOR_EXPIRED"),
        ),
        (
            "synthetic_many_to_many",
            lambda c: c["response"]["body"]["items"][0].update(association_probability=0.5),
        ),
        (
            "synthetic_export_metadata",
            lambda c: c["response"]["body"]["items"][0].update(status="AVAILABLE"),
        ),
    ]
    for name, mutate in mutations:
        case = deepcopy(next(c for c in cases if c["name"] == name))
        mutate(case)
        try:
            verify_exchange(case, operations)
        except (AssertionError, ValidationError):
            continue
        raise AssertionError(f"Invalid mutation passed for {name}")
    print(
        f"{len(operations)} operation IDs and requirement links; {sum(reference_counts.values())} local reference occurrences."
    )
    print(
        f"{len(cases)} synthetic exchanges and {len(mutations)} rejecting mutations passed. Fixture graph, run states, page ordering and schema aliases passed."
    )


def verify_openapi():
    """Validate OpenAPI 3.1 with only the checked-in contract URI registry."""
    for uri, document in docs.items():
        verify_refs(document, uri)
    source = SchemaPath.from_dict(
        api,
        base_uri=base,
        handlers={scheme: docs.__getitem__ for scheme in ("file", "http", "https")},
    )
    OpenAPIV31SpecValidator(source).validate()
    print("OpenAPI 3.1 formal validation passed with local contract references.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--formal"]:
        verify_openapi()
    elif sys.argv[1:]:
        raise SystemExit("Usage: python check_examples.py [--formal]")
    else:
        main()
