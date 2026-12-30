"""Independently pinned historical authority and immutable input admission."""

from dataclasses import dataclass
from hashlib import sha256
from itertools import pairwise
import json
import os
from pathlib import Path
import re
import stat
from types import MappingProxyType

from ..common_grid import (
    AggregationFailure,
    AuthorityStreams,
    PublishedAggregation,
    publish_aggregation,
)
from ..common_grid._authority import HISTORICAL_OBS_PIN, HISTORICAL_REGISTRY_DIGEST
from ._work import Stopped, blocks, require, wire

REGISTRY = Path(__file__).resolve().with_name("trusted-registry.json")
REGISTRY_SIZE = 38961
REGISTRY_SHA256 = "7d1573350a6869bbcf1f763b6c539e367949e77379115403afb8abeecbaed448"
BASE = "691135702fde3781ec9cab1e7e1db9fe3b70fea8"
UPSTREAM = {"common_grid": HISTORICAL_REGISTRY_DIGEST, "opportunity": HISTORICAL_OBS_PIN}
TOKEN = re.compile(r"[A-Za-z0-9_.:+-]{1,96}")
MAX_DELIVERIES = 256
MAX_INPUT = 64 * 1024 * 1024
MAX_STREAM = 131072
MAX_WINDOW = 2**50


@dataclass(frozen=True, slots=True)
class Delivery:
    """Evidence transported under a declared acquisition and an optional display alias."""

    acquisition: tuple[str, ...]
    context: str
    sources: AuthorityStreams
    recipe: bytes
    ledger: bytes
    label: str = ""


@dataclass(frozen=True, slots=True)
class Captured:
    frame: MappingProxyType
    periods: tuple
    plans: MappingProxyType


def token(value):
    return type(value) is str and len(value) <= 96 and TOKEN.fullmatch(value) is not None


def freeze(value):
    if type(value) is dict:
        return MappingProxyType({key: freeze(item) for key, item in value.items()})
    if type(value) is list:
        return tuple(map(freeze, value))
    return value


def plain(value):
    if type(value) in (MappingProxyType, dict):
        return {key: plain(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return list(map(plain, value))
    return value


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "REGISTRY_REPEATED_KEY")
        result[key] = value
    return result


def checked_window(window):
    return (
        type(window) is list
        and len(window) == 2
        and all(type(t) is int for t in window)
        and 0 <= window[0] < window[1] <= MAX_WINDOW
    )


def capture(meter, selection):
    meter.charge("registry-anchor", 16)
    require(token(selection), "INVALID_SELECTION")
    meter.charge("registry-open-read", 2 + blocks(REGISTRY_SIZE + 1))
    try:
        fd = os.open(REGISTRY, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb", buffering=0) as file:
            status = os.fstat(file.fileno())
            require(
                stat.S_ISREG(status.st_mode) and status.st_size == REGISTRY_SIZE,
                "REGISTRY_EXTENT_MISMATCH",
            )
            raw = file.read(REGISTRY_SIZE + 1)
    except OSError as error:
        raise Stopped("REGISTRY_UNAVAILABLE") from error
    require(len(raw) == REGISTRY_SIZE, "REGISTRY_EXTENT_MISMATCH")
    meter.charge("registry-integrity", blocks(len(raw)) + 1)
    require(sha256(raw).hexdigest() == REGISTRY_SHA256, "REGISTRY_IDENTITY_MISMATCH")
    meter.charge("registry-parse-normalize-freeze", 192 + 5 * blocks(len(raw)))
    data = json.loads(raw, object_pairs_hook=unique)
    require(
        wire(data) == raw
        and data.keys() == {"schema", "source_git", "frame", "selections", "upstream", "plans"}
        and data["schema"] == "AGG003-SYNTHETIC-REGISTRY-1"
        and data["source_git"] == BASE
        and data["upstream"] == UPSTREAM,
        "INVALID_REGISTRY",
    )
    meter.charge("registered-selection-and-scope", 128 + 32 * len(data["frame"]["roster"]))
    require(selection in data["selections"], "UNKNOWN_SELECTION")
    periods = data["selections"][selection]
    require(
        1 <= len(periods) <= 16 and all(checked_window(p["window"]) for p in periods),
        "INVALID_REGISTRY_PERIODS",
    )
    ordered = sorted(periods, key=lambda period: period["window"])
    require(
        all(left["window"][1] <= right["window"][0] for left, right in pairwise(ordered)),
        "OVERLAPPING_REGISTRY_PERIODS",
    )
    frame = data["frame"]
    require(
        frame["grid"]
        == {"cell_size_m": 2, "columns": 2, "origin_m": [0, 0], "rows": 2, "unusable_cells": []}
        and frame["chart"] == {"axis_order": ["x", "y"], "id": "plane-1", "unit": "m"}
        and frame["target_m"] == [0, 0, 2, 2],
        "INVALID_REGISTERED_GRID",
    )
    roster = frame["roster"]
    require(
        len({tuple(row["acquisition"]) for row in roster}) == len(roster) <= 128
        and len({row["source_pin"] for row in roster}) == len(roster)
        and all(
            len(row["acquisition"]) == 6
            and checked_window(row["window"])
            and row["acquisition"][-1] == frame["epoch_utc"]
            and row["stratum"] in frame["strata"]
            for row in roster
        )
        and len(data["plans"]) == 7
        and all(row["availability"] == "LISTED" for row in roster if row["label"] in data["plans"]),
        "INVALID_REGISTERED_ROSTER",
    )
    return Captured(freeze(frame), freeze(periods), freeze(data["plans"]))


def delivery_headers(meter, deliveries, roster):
    meter.charge("delivery-admission", 16)
    require(type(deliveries) is tuple and len(deliveries) <= MAX_DELIVERIES, "INVALID_DELIVERY_SET")
    meter.charge("bounded-delivery-headers", 512 * len(deliveries))
    size = 0
    snapshot = []
    for submitted in deliveries:
        require(type(submitted) is Delivery, "INVALID_DELIVERY_HEADER")
        row = Delivery(
            submitted.acquisition,
            submitted.context,
            submitted.sources,
            submitted.recipe,
            submitted.ledger,
            submitted.label,
        )
        require(
            type(row.acquisition) is tuple
            and len(row.acquisition) == 6
            and all(map(token, row.acquisition))
            and token(row.context)
            and type(row.label) is str
            and (row.label == "" or token(row.label)),
            "INVALID_DELIVERY_HEADER",
        )
        require(row.acquisition in roster, "UNREGISTERED_ACQUISITION")
        require(type(row.sources) is tuple and len(row.sources) == 5, "INVALID_SOURCE_SET")
        roles = set()
        blobs = [row.recipe, row.ledger]
        for role_and_fields in row.sources:
            require(
                type(role_and_fields) is tuple and len(role_and_fields) == 2,
                "INVALID_SOURCE_HEADER",
            )
            role, fields = role_and_fields
            require(
                type(role) is str
                and role in ("obs:0:0", "obs:0:1", "obs:1:0", "obs:1:1", "frp")
                and role not in roles
                and type(fields) is tuple
                and len(fields) == (2 if role == "frp" else 3),
                "INVALID_SOURCE_HEADER",
            )
            roles.add(role)
            names = set()
            for name_and_raw in fields:
                require(
                    type(name_and_raw) is tuple and len(name_and_raw) == 2, "INVALID_SOURCE_STREAM"
                )
                name, raw = name_and_raw
                require(
                    type(name) is str
                    and name in ("authority", "ledger", "recipe")
                    and (name != "recipe" or role != "frp")
                    and name not in names,
                    "INVALID_SOURCE_STREAM",
                )
                names.add(name)
                blobs.append(raw)
        require(
            all(type(blob) is bytes and len(blob) <= MAX_STREAM for blob in blobs),
            "INVALID_SOURCE_EXTENT",
        )
        size += sum(map(len, blobs))
        snapshot.append(row)
    require(size <= MAX_INPUT, "AGGREGATE_INPUT_EXTENT")
    return tuple(snapshot)


def stream_pin(meter, content):
    meter.charge("bind-immutable-stream", 2 * blocks(len(content)) + 1)
    return {"bytes": len(content), "sha256": sha256(content).hexdigest()}


def indexed_deliveries(meter, deliveries, roster):
    deliveries = delivery_headers(meter, deliveries, roster)
    count = len(deliveries)
    sort_bound = count * max(1, (count - 1).bit_length())
    meter.charge("delivery-order-plan", 64 + 112 * count + 16 * sort_bound)
    result = {}
    # A metered, length-only pass fixes evaluation order independently of delivery ordering.
    candidates = sorted(
        deliveries,
        key=lambda row: (
            row.acquisition,
            row.context,
            len(row.recipe),
            len(row.ledger),
            tuple(
                sorted(
                    (role, tuple(sorted((name, len(raw)) for name, raw in fields)))
                    for role, fields in row.sources
                )
            ),
        ),
    )
    for row in candidates:
        sources = {
            role: {name: stream_pin(meter, raw) for name, raw in sorted(fields)}
            for role, fields in sorted(row.sources)
        }
        artifacts = {
            "recipe": stream_pin(meter, row.recipe),
            "ledger": stream_pin(meter, row.ledger),
        }
        meter.charge("canonical-delivery-descriptor", 224)
        identity = sha256(wire((row.context, sources, artifacts))).hexdigest()
        result.setdefault(row.acquisition, {})[identity] = (row, sources, artifacts)
    return result


def verify_child(meter, row, plan):
    # An admitted child runs to its own terminal boundary. Reserve its complete
    # allowance and receipt verification before entering the child.
    ceiling = plan["work"]
    proof = 64 + 16 * plan["trace_count"] + 2 * (blocks(len(row.ledger)) + blocks(len(row.recipe)))
    meter.hold("common-grid-replay-and-receipt", ceiling + proof)
    answer = publish_aggregation(
        row.context,
        row.sources,
        staged_ledger=row.ledger,
        submitted_recipe=row.recipe,
        submitted_ledger=row.ledger,
        limit=ceiling,
    )
    meter.consume(proof)
    try:
        spent = validate_child(answer, row, plan)
    except Stopped:
        # Unproved usage cannot release any of the child allowance.
        meter.consume(ceiling)
        meter.settle()
        raise
    meter.consume(spent)
    meter.settle()
    meter.active("verified-child-terminal")
    require(type(answer) is PublishedAggregation, "UPSTREAM_INCOMPLETE")
    return answer


def validate_child(answer, row, plan):
    failure = type(answer) is AggregationFailure
    require(failure or type(answer) is PublishedAggregation, "UPSTREAM_WORK_MISMATCH")
    charges = answer.charges
    require(
        type(charges) is tuple and len(charges) <= plan["trace_count"], "UPSTREAM_WORK_MISMATCH"
    )
    for item in charges:
        require(
            type(item) is tuple
            and len(item) == 3
            and type(item[0]) is str
            and item[0] in ("evaluation", "replay", "publication")
            and token(item[1])
            and type(item[2]) is int
            and 0 < item[2] <= plan["work"],
            "UPSTREAM_WORK_MISMATCH",
        )
    spent = sum(item[2] for item in charges)
    trace = sha256(wire(charges)).hexdigest()
    if failure:
        require(
            type(answer.spent) is int
            and answer.spent == spent
            and type(answer.released) is int
            and answer.released == 0
            and type(answer.limit) is int
            and answer.limit == plan["work"]
            and answer.required is None
            and all(map(token, (answer.outcome, answer.operation, answer.phase)))
            and (answer.outcome, answer.phase, answer.operation, spent, len(charges), trace)
            in plan["failures"],
            "UPSTREAM_WORK_MISMATCH",
        )
        return spent
    require(
        type(answer.work) is int
        and answer.work == spent == plan["work"]
        and len(charges) == plan["trace_count"]
        and trace == plan["trace_sha256"]
        and type(answer.recipe) is bytes
        and len(answer.recipe) == len(row.recipe)
        and type(answer.ledger) is bytes
        and len(answer.ledger) == len(row.ledger)
        and answer.recipe == row.recipe
        and answer.ledger == row.ledger,
        "UPSTREAM_WORK_MISMATCH",
    )
    return spent
