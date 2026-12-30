"""Canonical synthetic authority, trusted registry and scientific identities."""

from dataclasses import dataclass, replace
import json
import os
from pathlib import Path
import stat
from types import MappingProxyType

from ._geometry import CLASSES, area_ledger, atoms, contains, support, valid_interval

HERE = Path(__file__).resolve().parent
MASK_QUALITY = "synthetic-mask-v1"
# These pins are part of the protected verifier release, outside registry data.
TRUSTED_REGISTRY_PATH = HERE / "trusted-registry.json"
HISTORICAL_REGISTRY_PATH = HERE / "trusted-registry-agg003.json"
HISTORICAL_REGISTRY_SIZE = 13623
HISTORICAL_REGISTRY_SHA256 = "210dadeebd539fab3969388d9c47049bba69b4fcdd3a9ba9f835775a03abbb41"
TRUSTED_REGISTRY_CAP = 32768
TRUSTED_REGISTRY_SIZE = 11289
TRUSTED_REGISTRY_SHA256 = "c0594cc0149c52113dd8b88b585450a5c21590425142cf395e06746a90980881"
AXES = ("x", "y")
POLICIES = (
    "synthetic-mask-v1",
    "half-open-query-v1",
    "rect-union-v1",
    "fixed-target-v1",
    "exact-alias-v1",
    "evidence-completeness-v1",
)


def canonical(value):
    return json.dumps(
        value, ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode("ascii")


@dataclass(frozen=True)
class InvalidValue:
    raw_json: bytes


@dataclass(frozen=True)
class Certificate:
    ref: str
    visit: tuple
    role: str
    envelope: tuple


@dataclass(frozen=True)
class Authority:
    target: tuple
    window: tuple
    envelope: tuple | None
    complete: bool
    rows: tuple
    identities: tuple
    visit: tuple
    certificate: Certificate | None
    grid_cell: tuple | None = None
    inventory_ref: str = "fixture-inventory-1"
    source_references: tuple = ()
    registry_sha256: str | None = None


def is_unknown(value):
    return value is None or (type(value) is str and value == "UNKNOWN")


def normalized(value, is_valid):
    if is_unknown(value):
        return None
    if is_valid(value):
        return tuple(value)
    return InvalidValue(canonical(value))


def recipe_value(value):
    if isinstance(value, InvalidValue):
        return {"invalid_raw_json": value.raw_json.decode("ascii")}
    return value


def row_values(row):
    if type(row) is dict:
        keys = {"occurrence", "locator", "raw_code"}
        if not keys <= row.keys() <= keys | {"support_m", "interval_us"}:
            raise ValueError("ROW_SHAPE_INVALID")
        return (
            row["occurrence"],
            row["locator"],
            row["raw_code"],
            row.get("support_m"),
            row.get("interval_us"),
        )
    if type(row) not in (tuple, list) or len(row) != 5:
        raise ValueError("ROW_SHAPE_INVALID")
    return row


def normalized_envelope(envelope):
    if is_unknown(envelope):
        return None
    if (
        type(envelope) not in (list, tuple)
        or len(envelope) > 8
        or any(support(rect) != "SUPPORTED" for rect in envelope)
    ):
        raise ValueError("ENVELOPE_INVALID")
    return tuple(sorted(set(map(tuple, envelope))))


def token(value):
    return (
        type(value) is str
        and 1 <= len(value) <= 96
        and all(32 <= ord(char) <= 126 for char in value)
    )


def visit_key(value):
    if type(value) not in (list, tuple) or len(value) != 10 or not all(map(token, value)):
        raise ValueError("VISIT_INVALID")
    return tuple(value)


def certify(visit, envelope, ref, certificates):
    if envelope is None:
        if ref is not None:
            raise ValueError("CERTIFICATE_WITHOUT_ENVELOPE")
        return None
    if ref is None:
        raise ValueError("CERTIFICATE_REQUIRED")
    if not token(ref):
        raise ValueError("CERTIFICATE_INVALID")
    selected = {record for record in certificates if record.ref == ref}
    scoped = {
        record
        for record in certificates
        if record.visit == visit and record.role == "COMPLETE_SWATH"
    }
    if len(selected) > 1 or len({record.envelope for record in scoped}) > 1:
        raise ValueError("CERTIFICATE_CONFLICT")
    if not selected:
        raise ValueError("CERTIFICATE_UNKNOWN")
    certificate = selected.pop()
    if certificate.role != "COMPLETE_SWATH":
        raise ValueError("CERTIFICATE_ROLE_MISMATCH")
    if certificate.visit != visit:
        raise ValueError("CERTIFICATE_VISIT_MISMATCH")
    if certificate.envelope != envelope:
        raise ValueError("CERTIFICATE_ENVELOPE_MISMATCH")
    return certificate


@dataclass(frozen=True)
class Source:
    visit: tuple
    row: tuple
    quality: str


@dataclass(frozen=True)
class Inventory:
    visit: tuple
    complete: bool
    certificate_ref: str | None
    members: tuple


@dataclass(frozen=True)
class Registry:
    sha256: str
    sources: MappingProxyType
    inventories: MappingProxyType
    certificates: MappingProxyType
    certificates_by_ref: MappingProxyType


def registry_anchor(*, historical=False):
    expected, size = (
        (HISTORICAL_REGISTRY_SHA256, HISTORICAL_REGISTRY_SIZE)
        if historical
        else (TRUSTED_REGISTRY_SHA256, TRUSTED_REGISTRY_SIZE)
    )
    if expected is None:
        raise ValueError("REGISTRY_IDENTITY_REQUIRED")
    if (
        type(expected) is not str
        or len(expected) != 64
        or any(char not in "0123456789abcdef" for char in expected)
        or type(size) is not int
        or not 0 < size <= TRUSTED_REGISTRY_CAP
    ):
        raise ValueError("REGISTRY_ANCHOR_INVALID")
    return expected, size


def read_registry(size, *, historical=False):
    # One descriptor, fixed release path, regular file only, bounded byte read.
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        path = HISTORICAL_REGISTRY_PATH if historical else TRUSTED_REGISTRY_PATH
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb", buffering=0) as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("REGISTRY_FILE_INVALID")
            if info.st_size != size:
                raise ValueError("REGISTRY_EXTENT_MISMATCH")
            raw = source.read(size + 1)
    except OSError as error:
        raise ValueError("REGISTRY_UNAVAILABLE") from error
    if len(raw) != size:
        raise ValueError("REGISTRY_EXTENT_MISMATCH")
    return raw


def decode_registry(raw):
    return bounded_json(raw, TRUSTED_REGISTRY_CAP)


def registry_snapshot(contents, identity):
    if (
        type(contents) is not dict
        or contents.keys() != {"schema", "sources", "inventories", "certificates"}
        or contents["schema"] != "OBS-001-SYNTHETIC-REGISTRY-V1"
    ):
        raise ValueError("REGISTRY_SCHEMA_INVALID")
    catalogs = (
        ("sources", 32),
        ("inventories", 16),
        ("certificates", 32),
    )
    if any(type(contents[key]) is not dict or len(contents[key]) > cap for key, cap in catalogs):
        raise ValueError("REGISTRY_SCHEMA_INVALID")

    certificates, by_ref, visits = {}, {}, {}
    for name, data in contents["certificates"].items():
        if (
            not token(name)
            or type(data) is not dict
            or data.keys() != {"ref", "visit", "role", "envelope"}
            or not token(data["ref"])
            or data["role"] != "COMPLETE_SWATH"
            or type(data["envelope"]) is not list
        ):
            raise ValueError("REGISTRY_CERTIFICATE_INVALID")
        envelope = normalized_envelope(data["envelope"])
        visit = visit_key(data["visit"])
        if (
            data["ref"] in by_ref
            or visit in visits
            or tuple(map(tuple, data["envelope"])) != envelope
        ):
            raise ValueError("REGISTRY_CERTIFICATE_CONFLICT")
        record = Certificate(data["ref"], visit, data["role"], envelope)
        certificates[name] = record
        by_ref[record.ref] = record
        visits[visit] = record.ref

    sources = {}
    for reference, data in contents["sources"].items():
        if (
            not token(reference)
            or type(data) is not dict
            or data.keys() != {"visit", "row", "quality"}
            or data["quality"] != MASK_QUALITY
            or type(data["row"]) is not list
            or len(data["row"]) != 5
        ):
            raise ValueError("REGISTRY_SOURCE_INVALID")
        occurrence, locator, name, box, interval = data["row"]
        if (
            not all(map(token, (occurrence, locator, name)))
            or name not in CLASSES
            and name != "DETECTION_ONLY"
            or box is not None
            and support(box) != "SUPPORTED"
            or interval is not None
            and not valid_interval(interval)
        ):
            raise ValueError("REGISTRY_SOURCE_INVALID")
        row = (
            occurrence,
            locator,
            name,
            None if box is None else tuple(box),
            None if interval is None else tuple(interval),
        )
        sources[reference] = Source(visit_key(data["visit"]), row, MASK_QUALITY)

    inventories = {}
    for reference, data in contents["inventories"].items():
        if (
            not token(reference)
            or type(data) is not dict
            or data.keys() != {"visit", "complete", "certificate_ref", "members"}
            or type(data["complete"]) is not bool
            or type(data["members"]) is not list
            or len(data["members"]) > 32
        ):
            raise ValueError("REGISTRY_INVENTORY_INVALID")
        visit = visit_key(data["visit"])
        certificate = data["certificate_ref"]
        if certificate is not None and (not token(certificate) or visits.get(visit) != certificate):
            raise ValueError("REGISTRY_INVENTORY_INVALID")
        members = []
        for pair in data["members"]:
            if type(pair) is not list or len(pair) != 2 or not all(map(token, pair)):
                raise ValueError("REGISTRY_MEMBERSHIP_INVALID")
            occurrence, source_ref = pair
            source = sources.get(source_ref)
            if source is None or source.visit != visit or source.row[0] != occurrence:
                raise ValueError("REGISTRY_MEMBERSHIP_INVALID")
            members.append((occurrence, source_ref))
        if members != sorted(members) or len({pair[0] for pair in members}) != len(members):
            raise ValueError("REGISTRY_MEMBERSHIP_INVALID")
        inventories[reference] = Inventory(visit, data["complete"], certificate, tuple(members))

    return Registry(
        identity,
        MappingProxyType(sources),
        MappingProxyType(inventories),
        MappingProxyType(certificates),
        MappingProxyType(by_ref),
    )


def validate(case, target, window, *, certificates):
    allowed = {"complete", "rows", "envelope", "visit", "envelope_evidence_ref"}
    if not {"complete", "rows"} <= case.keys() <= allowed:
        raise ValueError("AUTHORITY_SHAPE_INVALID")
    if support(target) != "SUPPORTED":
        raise ValueError("TARGET_INVALID")
    if not valid_interval(window) or window[0] == window[1]:
        raise ValueError("WINDOW_INVALID")
    if type(case["complete"]) is not bool:
        raise ValueError("INVENTORY_INVALID")
    visit = visit_key(case["visit"])
    envelope = normalized_envelope(case.get("envelope"))
    certificate = certify(visit, envelope, case.get("envelope_evidence_ref"), certificates)

    records = case["rows"]
    if type(records) not in (list, tuple) or len(records) > 32:
        raise ValueError("ROW_SHAPE_INVALID")

    occurrences = set()
    for row in records:
        occurrence, locator, code, box, interval = row_values(row)
        if any(
            type(key) is not str
            or not 1 <= len(key) <= 96
            or any(not 32 <= ord(ch) <= 126 for ch in key)
            for key in (occurrence, locator, code)
        ):
            raise ValueError("ROW_SHAPE_INVALID")
        if code not in CLASSES and code != "DETECTION_ONLY":
            raise ValueError("ROW_CLASS_INVALID")
        occurrences.add(
            (
                occurrence,
                locator,
                code,
                normalized(box, lambda v: support(v) == "SUPPORTED"),
                normalized(interval, valid_interval),
            )
        )

    # Fixed precedence when multiple types of conflict coexist in one batch.
    if len({row[0] for row in occurrences}) != len(occurrences):
        raise ValueError("OCCURRENCE_CONFLICT")
    identities = {row[1:] for row in occurrences}
    if len({row[0] for row in identities}) != len(identities):
        raise ValueError("LOCATOR_CONFLICT")
    if envelope is not None:
        for _, code, box, _ in identities:
            if code == "DETECTION_ONLY" or support(box) != "SUPPORTED":
                continue
            for x, y, _ in atoms(box, envelope):
                if not any(contains(shape, x, y) for shape in envelope):
                    raise ValueError("ENVELOPE_CONTRADICTION")
    return Authority(
        tuple(target),
        tuple(window),
        envelope,
        case["complete"],
        tuple(sorted(occurrences, key=lambda row: row[0])),
        tuple(sorted(identities, key=lambda row: row[0])),
        visit,
        certificate,
    )


def chart():
    return {"id": "plane-1", "axis_order": list(AXES), "unit": "m"}


def recipe_from_authority(authority):
    references = dict(authority.source_references)
    normalized_authority = {
        "origin": "SYNTHETIC",
        "chart": chart(),
        "visit": authority.visit,
        "inventory": {"evidence_ref": authority.inventory_ref, "complete": authority.complete},
        "window_us": authority.window,
        "target_m": authority.target,
        "envelope_m": authority.envelope,
        "envelope_evidence_ref": (
            authority.certificate.ref if authority.certificate is not None else None
        ),
        "policies": list(POLICIES),
        "occurrences": [
            {
                "occurrence": key,
                "locator": locator,
                "raw_code": code,
                "support_m": recipe_value(box),
                "interval_us": recipe_value(interval),
                "raw_evidence_ref": references.get(key, "fixture-source-" + key),
            }
            for key, locator, code, box, interval in authority.rows
        ],
    }
    if authority.grid_cell is not None:
        normalized_authority["grid_cell"] = authority.grid_cell
    return [
        "SANYAM-HX/ALG05/recipe",
        1,
        "ALG05-ASCII-JSON-1",
        "ALG05_SYNTHETIC_RECT_V1",
        "OBS-001-A1",
        authority.registry_sha256,
        normalized_authority,
    ]


def ledger_from_authority(authority, recipe_digest):
    return {
        "format": "SANYAM-HX/ALG05/ledger",
        "version": 2,
        "recipe_sha256": recipe_digest.hex(),
        **area_ledger(authority),
    }


def wire_integer(value):
    limit = str(2**50)
    digits = value.removeprefix("-")
    if value == "-0" or len(digits) > len(limit) or (len(digits) == len(limit) and digits > limit):
        raise ValueError("AUTHORITY_INTEGER_INVALID")
    return int(value)


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("AUTHORITY_DUPLICATE_FIELD")
    return fields


def unsupported_number(_):
    raise ValueError("AUTHORITY_NUMBER_INVALID")


def bounded_json(raw, cap):
    """Bound the lexical walk before JSON conversion or structural validation."""
    if type(raw) is not bytes or len(raw) > cap:
        raise ValueError("AUTHORITY_BYTES_INVALID")
    depth = 0
    quoted = escaped = False
    for byte in raw:
        if not 32 <= byte <= 126:
            raise ValueError("AUTHORITY_BYTE_INVALID")
        if quoted:
            if escaped:
                escaped = False
            elif byte == 92:
                escaped = True
            elif byte == 34:
                quoted = False
        elif byte == 34:
            quoted = True
        elif byte in (91, 123):
            depth += 1
            if depth > 12:
                raise ValueError("AUTHORITY_NESTING_INVALID")
        elif byte in (93, 125):
            depth -= 1
            if depth < 0:
                raise ValueError("AUTHORITY_SHAPE_INVALID")
    return json.loads(
        raw,
        parse_int=wire_integer,
        parse_float=unsupported_number,
        parse_constant=unsupported_number,
        object_pairs_hook=unique_fields,
    )


def decode_authority(raw):
    wire = bounded_json(raw, 65536)
    fields = {
        "origin",
        "chart",
        "visit",
        "inventory",
        "window_us",
        "target_m",
        "envelope_m",
        "envelope_evidence_ref",
        "policies",
        "occurrences",
    }
    optional = {"grid_cell", "envelope_m", "envelope_evidence_ref"}
    if type(wire) is not dict or not fields - optional <= wire.keys() <= fields | optional:
        raise ValueError("AUTHORITY_SHAPE_INVALID")
    rows = wire["occurrences"]
    envelope = wire.get("envelope_m")
    if type(rows) is not list or len(rows) > 32:
        raise ValueError("ROW_SHAPE_INVALID")
    if not is_unknown(envelope) and (type(envelope) is not list or len(envelope) > 8):
        raise ValueError("ENVELOPE_INVALID")
    return wire, len(rows), 0 if is_unknown(envelope) else len(envelope)


def admit_fixture_authority(wire, registry):
    """Resolve provenance and normalize one decoded immutable fixture snapshot."""
    if (wire["origin"], wire["chart"], wire["policies"]) != ("SYNTHETIC", chart(), list(POLICIES)):
        raise ValueError("AUTHORITY_SCOPE_INVALID")
    grid = wire.get("grid_cell")
    if grid is not None and (type(grid) is not list or len(grid) != 2 or not all(map(token, grid))):
        raise ValueError("GRID_CELL_INVALID")

    scope = wire["inventory"]
    if (
        type(scope) is not dict
        or scope.keys() != {"evidence_ref", "complete"}
        or type(scope["complete"]) is not bool
    ):
        raise ValueError("INVENTORY_PROVENANCE_INVALID")

    inventory_ref = scope["evidence_ref"]
    if not token(inventory_ref):
        raise ValueError("INVENTORY_PROVENANCE_REQUIRED")

    rows = []
    provenance = {}
    required = {"occurrence", "locator", "raw_code"}
    for row in wire["occurrences"]:
        if type(row) is not dict or not required <= row.keys() <= required | {
            "support_m",
            "interval_us",
            "raw_evidence_ref",
            "quality",
        }:
            raise ValueError("ROW_SHAPE_INVALID")
        occurrence = row["occurrence"]
        if not token(occurrence):
            raise ValueError("ROW_SHAPE_INVALID")
        ref = row.get("raw_evidence_ref")
        if not token(ref):
            raise ValueError("SOURCE_PROVENANCE_REQUIRED")
        quality = row.get("quality", MASK_QUALITY)
        if not token(quality):
            raise ValueError("SOURCE_CONTENT_MISMATCH")
        if provenance.setdefault(occurrence, (ref, quality)) != (ref, quality):
            raise ValueError("SOURCE_REFERENCE_CONFLICT")
        rows.append(
            {key: value for key, value in row.items() if key not in {"raw_evidence_ref", "quality"}}
        )
    ref = wire.get("envelope_evidence_ref")
    certificate = registry.certificates_by_ref.get(ref) if token(ref) else None
    certificates = () if certificate is None else (certificate,)
    authority = validate(
        {
            "complete": scope["complete"],
            "visit": wire["visit"],
            "envelope": wire.get("envelope_m"),
            "envelope_evidence_ref": wire.get("envelope_evidence_ref"),
            "rows": rows,
        },
        wire["target_m"],
        wire["window_us"],
        certificates=certificates,
    )

    refs = []
    for row in authority.rows:
        occurrence = row[0]
        reference, quality = provenance[occurrence]
        trusted_source = registry.sources.get(reference)
        if trusted_source is None:
            raise ValueError("SOURCE_PROVENANCE_UNKNOWN")
        if trusted_source.visit != authority.visit:
            raise ValueError("SOURCE_VISIT_MISMATCH")
        if trusted_source.row != row or trusted_source.quality != quality:
            raise ValueError("SOURCE_CONTENT_MISMATCH")
        refs.append((occurrence, reference))

    inventory = registry.inventories.get(inventory_ref)
    if inventory is None:
        raise ValueError("INVENTORY_PROVENANCE_UNKNOWN")
    if inventory.visit != authority.visit:
        raise ValueError("INVENTORY_VISIT_MISMATCH")
    if inventory.complete != authority.complete:
        raise ValueError("INVENTORY_COMPLETENESS_MISMATCH")
    certificate_ref = authority.certificate.ref if authority.certificate is not None else None
    if inventory.certificate_ref != certificate_ref or inventory.members != tuple(refs):
        raise ValueError("INVENTORY_CONTENT_MISMATCH")
    return replace(
        authority,
        grid_cell=None if grid is None else tuple(grid),
        inventory_ref=inventory_ref,
        source_references=tuple(refs),
        registry_sha256=registry.sha256,
    )
