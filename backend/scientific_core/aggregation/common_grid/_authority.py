"""Load the protected synthetic authority and replay its accepted upstream publications."""

import json
import os
from pathlib import Path
import stat

from ...harmonization.frp import Budget, Incomplete, evaluate
from ...observation_opportunity import (
    PublishedOpportunity,
    StagedOpportunity,
    publish_opportunity,
    stage_opportunity,
)
from ...observation_opportunity._authority import HISTORICAL_REGISTRY_SHA256 as HISTORICAL_OBS_PIN
from ._obs_work import verify_work
from ._work import MAX_AUTHORITY, MAX_INPUT, MAX_STREAM, Stop, blocks, digest, require, wire

REGISTRY = Path(__file__).resolve().parent / "trusted-registry.json"
REGISTRY_SIZE = 25433
REGISTRY_DIGEST = "c180379d2b25e16d342b5e7fdb833678a1c45a89a86905b8e1fb573576afffd3"
HISTORICAL_REGISTRY = Path(__file__).resolve().parent / "trusted-registry-agg003.json"
HISTORICAL_REGISTRY_SIZE = 21617
HISTORICAL_REGISTRY_DIGEST = "6734000bbb07e71f65a9437e6bd19c3e3b6a8cf4605d0419fd9cf56e2c4b38d9"
HISTORICAL_CONTEXT_PREFIX = "agg003-"
OBS_PIN = "c0594cc0149c52113dd8b88b585450a5c21590425142cf395e06746a90980881"
BASE = "6a9fcd037527b3cfae095bd2a2a0d53d05c2085b"
METHODS = {"obs": "OBS-001-A1", "frp": "ALG04-RUNTIME-F1"}


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "INVALID_REPEATED_FIELD")
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def load_registry(meter, *, historical=False):
    path, size, identity, obs_pin, count = (
        (
            HISTORICAL_REGISTRY,
            HISTORICAL_REGISTRY_SIZE,
            HISTORICAL_REGISTRY_DIGEST,
            HISTORICAL_OBS_PIN,
            7,
        )
        if historical
        else (REGISTRY, REGISTRY_SIZE, REGISTRY_DIGEST, OBS_PIN, 21)
    )
    meter.charge("protected-anchor", 4)
    meter.charge("registry-open-and-read", 2 + blocks(size + 1))
    try:
        if historical:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                status = os.fstat(stream.fileno())
                require(
                    stat.S_ISREG(status.st_mode) and status.st_size == size,
                    "REGISTRY_EXTENT_MISMATCH",
                )
                data = stream.read(size + 1)
        else:
            with path.open("rb") as stream:
                data = stream.read(size + 1)
    except OSError as exc:
        raise Stop("UNVERIFIABLE_REGISTRY") from exc
    require(len(data) == size, "REGISTRY_EXTENT_MISMATCH")
    meter.charge("registry-hash-and-pin", blocks(size) + 1)
    require(digest(data) == identity, "REGISTRY_IDENTITY_MISMATCH")
    meter.charge("registry-parse", 64 + blocks(size))
    registry = parse(data)
    meter.charge("registry-canonical-and-schema", 128 + 3 * blocks(size))
    require(wire(registry) == data, "INVALID_REGISTRY_ENCODING")
    require(
        set(registry)
        == {
            "schema",
            "source_git",
            "upstream_methods",
            "obs_registry_sha256",
            "scenarios",
            "role_pins",
        },
        "INVALID_REGISTRY_SCHEMA",
    )
    require(
        registry["schema"] == "SANYAM-HX/AGG002-PREP/fixture-authority-f2"
        and registry["source_git"] == BASE
        and registry["upstream_methods"] == METHODS
        and registry["obs_registry_sha256"] == obs_pin,
        "INCOMPATIBLE_UPSTREAM_METHOD",
    )
    require(
        type(registry["scenarios"]) is dict and len(registry["scenarios"]) == count,
        "INVALID_REGISTRY_SCHEMA",
    )
    require(type(registry["role_pins"]) is list, "INVALID_REGISTRY_SCHEMA")
    return registry


def preflight(meter, context, slots):
    meter.charge("admission-fixed", 16)
    require(
        type(context) is str
        and len(context) <= 32
        and type(slots) is tuple
        and 1 <= len(slots) <= 17,
        "INVALID_AUTHORITY_SHAPE",
    )
    meter.charge("admission-headers", 8 * len(slots))
    total = 0
    found = {}
    for item in slots:
        require(type(item) is tuple and len(item) == 2, "INVALID_AUTHORITY_SHAPE")
        role, fields = item
        require(
            type(role) is str
            and len(role) <= 16
            and type(fields) is tuple
            and 2 <= len(fields) <= 3,
            "INVALID_AUTHORITY_SHAPE",
        )
        require(role not in found, "DUPLICATE_ROLE")
        streams = {}
        for item in fields:
            require(type(item) is tuple and len(item) == 2, "INVALID_AUTHORITY_SHAPE")
            field, raw = item
            require(
                type(field) is str
                and field in ("authority", "recipe", "ledger")
                and field not in streams
                and type(raw) is bytes,
                "INVALID_STREAM_SHAPE",
            )
            require(
                len(raw) <= (MAX_AUTHORITY if field == "authority" else MAX_STREAM), "EXTENT_LIMIT"
            )
            total += len(raw)
            streams[field] = raw
        found[role] = streams
    require(total <= MAX_INPUT, "EXTENT_LIMIT")
    return found


def check_streams(meter, streams, roles):
    meter.charge("canonical-role-plan", 64 + 12 * len(roles))
    require(streams.keys() == roles.keys(), "UNVERIFIED_ROLE_SET")
    for role in sorted(roles):
        expected = roles[role]["streams"]
        pieces = streams[role]
        require(pieces.keys() == expected.keys(), "UNVERIFIED_STREAM_SET")
        for name in sorted(expected):
            raw, pin = pieces[name], expected[name]
            require(len(raw) == pin["bytes"], "UPSTREAM_EXTENT_MISMATCH")
            meter.charge("bind:" + role + ":" + name, 2 * blocks(len(raw)) + 1)
            require(digest(raw) == pin["sha256"], "UPSTREAM_CONTENT_MISMATCH")


def settle_opportunity(
    meter, operation, result, ceiling, parts, pin, completed_type, *, historical=False
):
    meter.op = operation
    spent, interrupted = verify_work(
        result,
        ceiling,
        pin["streams"],
        completed_type,
        **(
            {"historical": True, "rows": pin["rows"], "envelopes": pin["envelopes"]}
            if historical
            else {}
        ),
    )
    if type(result) is completed_type:
        require(
            type(result.recipe) is bytes
            and type(result.ledger) is bytes
            and result.recipe == parts["recipe"]
            and result.ledger == parts["ledger"],
            "UPSTREAM_WORK_MISMATCH",
        )
        if completed_type is PublishedOpportunity:
            require(
                type(result.registry_sha256) is str
                and type(result.recipe_sha256) is str
                and type(result.ledger_sha256) is str
                and result.registry_sha256 == (HISTORICAL_OBS_PIN if historical else OBS_PIN)
                and result.recipe_sha256 == pin["recipe_identity"]
                and result.ledger_sha256 == pin["streams"]["ledger"]["sha256"],
                "UPSTREAM_WORK_MISMATCH",
            )
    if interrupted:
        # Includes any child-local release exactly once, plus the unreserved child capacity.
        meter.interrupt(operation, release=ceiling - spent)
    meter.require_active(operation)


def checked_child(meter, role, parts, pin, *, historical=False):
    raw = parts["authority"]
    if role == "frp":
        ceiling = pin["evaluate_publish_units"]
        require(0 < ceiling <= 200_000, "CHILD_ALLOWANCE_INVALID")
        meter.charge("replay:" + role, ceiling)
        try:
            attempt = evaluate(raw, Budget(work_units=ceiling, arithmetic_bits=2048))
            publication = attempt.publish(parts["ledger"], staged=parts["ledger"])
        except Incomplete as exc:
            raise Stop("UPSTREAM_INCOMPLETE") from exc
        except ValueError as exc:
            raise Stop("UPSTREAM_ARTIFACT_MISMATCH") from exc
        observed_units = publication.execution.spent
        common = publication.recipe_sha256
        trusted_ledger = publication.ledger
    else:
        staging, publication_budget = pin["stage_units"], pin["publish_units"]
        require(0 < staging + publication_budget <= 200_000, "CHILD_ALLOWANCE_INVALID")
        meter.charge("replay:" + role + ":stage", staging)
        profile = {"historical": True} if historical else {}
        staged = stage_opportunity(raw, budget=staging, cancel=meter.cancel, **profile)
        settle_opportunity(
            meter,
            "child-stage-result:" + role,
            staged,
            staging,
            parts,
            pin,
            StagedOpportunity,
            **profile,
        )
        require(isinstance(staged, StagedOpportunity), "UPSTREAM_INCOMPLETE")
        meter.charge("replay:" + role + ":publish", publication_budget)
        publication = publish_opportunity(
            raw,
            staged_ledger=staged.ledger,
            submitted_recipe=parts["recipe"],
            submitted_ledger=parts["ledger"],
            budget=publication_budget,
            cancel=meter.cancel,
            **profile,
        )
        settle_opportunity(
            meter,
            "child-publication-result:" + role,
            publication,
            publication_budget,
            parts,
            pin,
            PublishedOpportunity,
            **profile,
        )
        require(isinstance(publication, PublishedOpportunity), "UPSTREAM_INCOMPLETE_OR_INVALID")
        common, trusted_ledger = publication.recipe_sha256, publication.ledger
        ceiling, observed_units = publication_budget, publication.work.spent
    meter.require_active("child-publication-result:" + role)
    require(observed_units == ceiling, "UPSTREAM_WORK_MISMATCH")
    require(common == pin["recipe_identity"], "UPSTREAM_RECIPE_MISMATCH")
    require(len(trusted_ledger) == pin["streams"]["ledger"]["bytes"], "UPSTREAM_RESULT_EXTENT")
    meter.charge("child-result:" + role, 3 * blocks(len(trusted_ledger)) + 8)
    require(
        digest(trusted_ledger) == pin["streams"]["ledger"]["sha256"], "UPSTREAM_RESULT_MISMATCH"
    )
    meter.charge("child-decode:" + role, 64 + 2 * blocks(len(trusted_ledger) + len(raw)))
    authority = parse(raw)
    ledger = parse(trusted_ledger)
    require(ledger["recipe_sha256"] == common, "UPSTREAM_LEDGER_LINK_MISMATCH")
    if role == "frp":
        require(ledger["format"] == "SANYAM-HX/ALG04/ledger-v1", "INCOMPATIBLE_UPSTREAM_METHOD")
    else:
        meter.charge("child-recipe-schema:" + role, 64 + 2 * blocks(len(parts["recipe"])))
        recipe_value = parse(parts["recipe"])
        require(
            recipe_value[:6]
            == [
                "SANYAM-HX/ALG05/recipe",
                1,
                "ALG05-ASCII-JSON-1",
                "ALG05_SYNTHETIC_RECT_V1",
                METHODS["obs"],
                HISTORICAL_OBS_PIN if historical else OBS_PIN,
            ],
            "INCOMPATIBLE_UPSTREAM_METHOD",
        )
        require(
            ledger["format"] == "SANYAM-HX/ALG05/ledger" and ledger["version"] == 2,
            "INCOMPATIBLE_UPSTREAM_METHOD",
        )
    return authority, ledger
