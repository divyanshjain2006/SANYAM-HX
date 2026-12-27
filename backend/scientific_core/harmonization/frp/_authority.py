"""Admission and canonical projection for the bounded synthetic authority."""

from datetime import datetime
from itertools import product
import re

from ._codec import IntegerToken

KEY_FIELDS = (
    "provider_profile",
    "platform",
    "instrument",
    "product",
    "collection",
    "processing_build",
    "processing_mode",
    "quantity",
    "unit",
    "retrieval_method",
    "channel_set",
    "calibration",
    "scaling",
    "support_policy",
    "time_policy",
    "eligibility_policy",
    "stratum",
)
COORD = 524288
TIME = 2**50
OWNER_REQUIRED = ("id", "locator", "component_coverage")
OWNER_TEXT = (*KEY_FIELDS, "snapshot")
OWNER_SCALARS = ("qa", "day_night", "view_angle_mdeg", "power_w", "variance_w2", "validity")
FIXED_POLICIES = {
    "allocation": "uniform-density-v1",
    "support": "identical-qualified-rectangle-v1",
    "day_night": "known-equal-v1",
    "time": "closed-retrieval-v1",
}
POLICY_TEXT = (*FIXED_POLICIES, "calibration", "qa")
POLICY_INTEGERS = ("frp_gate_us", "angle_gate_mdeg")
ASSOCIATION_FIELDS = ("format", "input_sha256", "output_sha256")
OCCURRENCE_FIELDS = ("id", "owner_id", "role", "component_id", "reported_w", "source_ref")


def known(value):
    return None if value == "UNKNOWN" else value


def fields(row, required, optional=()):
    if type(row) is not dict or not set(required) <= row.keys() <= set(required) | set(optional):
        raise ValueError("Unexpected authority fields")


def rows(value, maximum):
    if type(value) is not list or len(value) > maximum:
        raise ValueError("Authority row count exceeds the profile")
    return value


def text(value):
    if type(value) is not str or not 1 <= len(value) <= 96:
        raise ValueError("Expected a bounded identifier")
    return value


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Integer outside the profile domain")
    return value


def identifiers(value, maximum=32):
    ids = [text(item) for item in rows(value, maximum)]
    if len(set(ids)) != len(ids):
        raise ValueError("Repeated authority identifier")
    return sorted(ids)


def scalar(value):
    if type(value) not in (str, int, bool, type(None)):
        raise ValueError("Expected a bounded scalar")
    return text(value) if type(value) is str else value


def named(field, authority, maximum):
    items = rows(authority[field], maximum)
    if any(type(row) is not dict or "id" not in row for row in items):
        raise ValueError("Expected named authority records")
    identifiers([row["id"] for row in items], maximum)
    items.sort(key=lambda row: row["id"])
    return items


def structural_cost(authority):
    """Read row counts and small grid dimensions before scientific int conversion."""
    fields(
        authority,
        (
            "origin",
            "chart",
            "utc_epoch",
            "grid",
            "policies",
            "owners",
            "occurrences",
            "groups",
            "comparison",
            "covariances",
        ),
        ("association",),
    )
    grid = authority["grid"]
    fields(grid, ("origin_m", "cell_size_m", "columns", "rows", "unusable_cells"))
    dims = []
    for field in ("columns", "rows"):
        value = grid[field]
        if type(value) is not IntegerToken or value not in "12345678" or len(value) != 1:
            raise ValueError("Grid dimensions must be integer values in 1..8")
        dims.append(ord(value) - ord("0"))
    cells = dims[0] * dims[1]
    occurrences = len(rows(authority["occurrences"], 128))
    owners = len(rows(authority["owners"], 32))
    field = authority["comparison"]
    fields(field, ("modis_owner_ids", "viirs_owner_ids"))
    pairs = len(rows(field["modis_owner_ids"], 32)) * len(rows(field["viirs_owner_ids"], 32))
    groups = 0
    for row in rows(authority["groups"], 32):
        fields(row, ("id", "owner_ids"))
        count = len(rows(row["owner_ids"], 32))
        groups += count * (count - 1) // 2
    if pairs > 256 or groups > 496:
        raise ValueError("Too many comparison or within-group pairs")
    rows(authority["covariances"], pairs)
    rows(grid["unusable_cells"], cells)
    return (
        16 * occurrences + 64 * owners + 8 * cells + 24 * owners * cells + 16 * pairs + 16 * groups
    )


def _token(value):
    if type(value) is not IntegerToken:
        raise ValueError("Expected an exact integer token")


def _scalar_shape(value):
    if type(value) is str:
        text(value)
    elif type(value) not in (IntegerToken, bool, type(None)):
        raise ValueError("Expected a bounded scalar")


def _fixed_list(value, length):
    if type(value) is not list or len(value) != length:
        raise ValueError(f"Expected an array of length {length}")
    return value


def _check_owner_shape(owner):
    fields(owner, OWNER_REQUIRED, (*OWNER_TEXT, *OWNER_SCALARS, "interval_us", "support_m"))
    for key in ("id", "component_coverage"):
        text(owner[key])
    for key in OWNER_TEXT:
        value = known(owner.get(key))
        if value is not None:
            text(value)
    for key in OWNER_SCALARS:
        _scalar_shape(owner.get(key))

    locator = owner["locator"]
    fields(locator, ("asset_sha256", "field", "sample"))
    text(locator["asset_sha256"])
    text(locator["field"])
    for token in _fixed_list(locator["sample"], 2):
        _token(token)

    interval = known(owner.get("interval_us"))
    if interval is not None:
        for endpoint in _fixed_list(interval, 2):
            if known(endpoint) is not None:
                _token(endpoint)

    support = known(owner.get("support_m"))
    if support is not None and (
        type(support) is not list
        or len(support) != 4
        or any(type(bound) is not IntegerToken for bound in support)
    ):
        # Bound this field before conversion and retain the owner-local disposition.
        support = "SUPPORT_INVALID"
    owner["support_m"] = support


def check_shapes(authority):
    """Validate the bounded wire shape before materializing scientific integers."""
    for key in ("origin", "chart", "utc_epoch"):
        text(authority[key])

    grid = authority["grid"]
    for token in _fixed_list(grid["origin_m"], 2):
        _token(token)
    _token(grid["cell_size_m"])
    for cell in grid["unusable_cells"]:
        for token in _fixed_list(cell, 2):
            _token(token)

    policies = authority["policies"]
    fields(policies, (*POLICY_TEXT, *POLICY_INTEGERS))
    for key in POLICY_TEXT:
        text(policies[key])
    for key in POLICY_INTEGERS:
        _token(policies[key])

    for owner in authority["owners"]:
        _check_owner_shape(owner)
    for row in authority["occurrences"]:
        fields(row, OCCURRENCE_FIELDS)
        for key in ("id", "owner_id", "role", "source_ref"):
            text(row[key])
        if row["component_id"] is not None:
            text(row["component_id"])
        _scalar_shape(row["reported_w"])

    for group in authority["groups"]:
        text(group["id"])
        for key in group["owner_ids"]:
            text(key)
    for ids in authority["comparison"].values():
        for key in ids:
            text(key)
    for row in authority["covariances"]:
        fields(row, ("pair",), ("covariance_w2", "evidence_ref"))
        for key in _fixed_list(row["pair"], 2):
            text(key)
        _scalar_shape(row.get("covariance_w2"))
        if known(row.get("evidence_ref")) is not None:
            text(row["evidence_ref"])

    association = authority.get("association")
    if association is not None:
        fields(association, ASSOCIATION_FIELDS)
        for key in ASSOCIATION_FIELDS:
            text(association[key])


def _grid(grid):
    x, y = rows(grid["origin_m"], 2)
    step = integer(grid["cell_size_m"], 1, 2 * COORD)
    cols, height = grid["columns"], grid["rows"]
    integer(x, -COORD, COORD)
    integer(y, -COORD, COORD)
    integer(x + step * cols, -COORD, COORD)
    integer(y + step * height, -COORD, COORD)
    mask = []
    for cell in grid["unusable_cells"]:
        r, c = rows(cell, 2)
        mask.append((integer(r, 0, height - 1), integer(c, 0, cols - 1)))
    if len(set(mask)) != len(mask):
        raise ValueError("Duplicate masked cell")
    grid["unusable_cells"] = [list(cell) for cell in sorted(mask)]


def _interval(value):
    if known(value) is None:
        return [None, None]
    if type(value) is not list or len(value) != 2:
        raise ValueError("Expected a closed retrieval interval")
    a, b = (known(endpoint) for endpoint in value)
    for endpoint in (a, b):
        if endpoint is not None:
            integer(endpoint, 0, TIME)
    if a is not None and b is not None and a > b:
        raise ValueError("Inverted retrieval interval")
    return [a, b]


def _locator(locator):
    asset = text(locator["asset_sha256"])
    if re.fullmatch(r"[0-9a-f]{64}", asset) is None:
        raise ValueError("Invalid synthetic source digest spelling")
    line, column = rows(locator["sample"], 2)
    return (
        asset,
        text(locator["field"]),
        integer(line, 0, 2**31 - 1),
        integer(column, 0, 2**31 - 1),
    )


def _owners(authority):
    owners = {}
    locators = set()
    for owner in named("owners", authority, 32):
        for key in OWNER_TEXT:
            owner[key] = known(owner.get(key))
        for key in ("qa", "power_w"):
            owner.setdefault(key, None)
        for key in ("day_night", "view_angle_mdeg", "variance_w2"):
            owner[key] = known(owner.get(key))
        owner["interval_us"] = _interval(owner.get("interval_us"))
        if owner["component_coverage"] not in ("COMPLETE", "PARTIAL", "NONE"):
            raise ValueError("Unknown component coverage")
        locator = _locator(owner["locator"])
        if locator in locators:
            raise ValueError("Conflicting retrieval owners for one locator")
        locators.add(locator)
        owners[owner["id"]] = owner
    return owners


def _occurrences(authority, owners):
    sources = {}
    components = {key: {} for key in owners}
    for row in named("occurrences", authority, 128):
        key = text(row["owner_id"])
        if key not in owners:
            raise ValueError("Occurrence has no retrieval owner")
        value = scalar(row["reported_w"])
        ref = text(row["source_ref"])
        signature = key, row["role"], row["component_id"], type(value), value
        if sources.setdefault(ref, signature) != signature:
            raise ValueError("Conflicting source occurrence")
        if row["role"] == "COMPONENT":
            component = text(row["component_id"])
            value = integer(value, 0, 999_999_999_999)
            if components[key].setdefault(component, value) != value:
                raise ValueError("Conflicting retrieval component values")
        elif row["role"] not in ("OWNER_VALUE", "ALIAS") or row["component_id"] is not None:
            raise ValueError("Invalid occurrence role")
        elif type(value) is not type(owners[key]["power_w"]) or value != owners[key]["power_w"]:
            raise ValueError("Conflicting retrieval total")
    for key, owner in owners.items():
        parts = components[key]
        coverage, total = owner["component_coverage"], owner["power_w"]
        if (coverage == "NONE" and parts) or (coverage != "NONE" and not parts):
            raise ValueError("Component coverage and supplied components disagree")
        if parts and type(total) is int:
            part_total = sum(parts.values())
            if part_total > total or (coverage == "COMPLETE" and total != part_total):
                raise ValueError("Components do not reconcile to the declared retrieval total")
    return components


def _requests(authority, owners):
    used = set()
    for group in named("groups", authority, 32):
        group["owner_ids"] = identifiers(group["owner_ids"])
        if set(group["owner_ids"]) & used or any(key not in owners for key in group["owner_ids"]):
            raise ValueError("Unresolved or repeated roll-up owner")
        used.update(group["owner_ids"])
    request = authority["comparison"]
    for field, sensor in (("modis_owner_ids", "MODIS"), ("viirs_owner_ids", "VIIRS")):
        request[field] = identifiers(request[field])
        for key in request[field]:
            if key not in owners or owners[key]["instrument"] != sensor:
                raise ValueError("Unresolved or incorrectly polarized comparison owner")
    pairs = set(product(request["modis_owner_ids"], request["viirs_owner_ids"]))
    seen = set()
    for row in authority["covariances"]:
        pair = tuple(text(key) for key in rows(row["pair"], 2))
        if pair not in pairs or pair in seen:
            raise ValueError("Unexpected or repeated covariance pair")
        seen.add(pair)
        row["covariance_w2"] = scalar(known(row.get("covariance_w2")))
        ref = known(row.get("evidence_ref"))
        row["evidence_ref"] = None if ref is None else text(ref)
    authority["covariances"].sort(key=lambda row: row["pair"])


def normalize(authority):
    if authority["origin"] != "SYNTHETIC":
        raise ValueError("ALG-04 requires explicitly synthetic authority")
    text(authority["chart"])
    epoch = text(authority["utc_epoch"])
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", epoch) is None:
        raise ValueError("Expected a canonical synthetic UTC epoch")
    datetime.fromisoformat(epoch)
    policies = authority["policies"]
    if any(policies[key] != value for key, value in FIXED_POLICIES.items()):
        raise ValueError("Unsupported synthetic policy")
    text(policies["calibration"])
    if policies["qa"] != "synthetic-qa-v1":
        raise ValueError("Unsupported synthetic QA policy")
    integer(policies["angle_gate_mdeg"], 0, 90000)
    integer(policies["frp_gate_us"], 0, TIME)
    _grid(authority["grid"])
    owners = _owners(authority)
    components = _occurrences(authority, owners)
    _requests(authority, owners)
    authority.setdefault("association", None)
    association = authority["association"]
    if association is not None:
        for role in ("input_sha256", "output_sha256"):
            if re.fullmatch(r"[0-9a-f]{64}", text(association[role])) is None:
                raise ValueError("Invalid association digest spelling")
    return owners, components
