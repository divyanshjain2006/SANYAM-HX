"""Record-local rules that supplement the exchange structure."""

from collections.abc import Iterator
from typing import Any

from . import identity
from .errors import Diagnostic, ScientificError, require
from .schema import declares_field
from .timestamps import parse_utc, validate_acquisition


def _pointer(parts: tuple[str | int, ...]) -> str:
    return Diagnostic("", "", "", parts).pointer


def _missing_pointers(record_type: str, value: Any, path: tuple[str | int, ...]) -> Iterator[str]:
    if value is None:
        yield _pointer(path)
    elif isinstance(value, dict):
        if record_type == "Observation" and len(path) == 2 and path[0] == "native_measurements":
            check_missing("NativeMeasurement", value)
        else:
            for key, item in value.items():
                yield from _missing_pointers(record_type, item, (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _missing_pointers(record_type, item, (*path, index))


def _reason_targets_missing(record_type: str, row: dict[str, Any], pointer: str) -> bool:
    tokens = [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]
    if tokens[0] == "missing_reasons" or (
        record_type == "Observation" and tokens[0] == "native_measurements"
    ):
        return False
    current = row
    path: list[str | int] = []
    for index, token in enumerate(tokens):
        at_field = index == len(tokens) - 1
        if isinstance(current, dict):
            path.append(token)
            if at_field:
                if token in current:
                    return current[token] is None
                return declares_field(record_type, row, tuple(path))
            current = current.get(token)
        elif isinstance(current, list):
            if not token.isascii() or not token.isdigit() or len(token) > len(str(len(current))):
                return False
            position = int(token)
            if str(position) != token or position >= len(current):
                return False
            path.append(position)
            current = current[position]
            if at_field:
                return current is None
        else:
            return False
    return False


def check_missing(record_type: str, row: dict[str, Any]) -> None:
    reasons = row["missing_reasons"]
    for pointer in reasons:
        require(
            _reason_targets_missing(record_type, row, pointer),
            "CONFLICTING_MISSING_REASON",
            "A missing reason must target an unavailable field.",
            "missing_reasons",
        )
    for key, item in row.items():
        if key != "missing_reasons":
            for pointer in _missing_pointers(record_type, item, (key,)):
                require(
                    pointer in reasons,
                    "MISSING_REASON_REQUIRED",
                    "An explicit null requires a missing-value reason.",
                    "missing_reasons",
                )


def check_identity(actual: str, expected: str, field: str) -> None:
    require(
        actual == expected,
        "IDENTITY_MISMATCH",
        "Declared identity differs from the approved recipe.",
        field,
    )


def _product(row: dict[str, Any]) -> None:
    modis_platforms = {"TERRA", "AQUA"}
    require(
        (row["instrument"] == "MODIS") == (row["platform"] in modis_platforms),
        "INSTRUMENT_PLATFORM_MISMATCH",
        "Instrument is incompatible with the platform.",
        "platform",
    )
    require(
        (row["verification"] == "SYNTHETIC") == (row["data_origin"] == "SYNTHETIC"),
        "ORIGIN_MISMATCH",
        "Descriptor verification conflicts with its data origin.",
        "verification",
    )
    check_identity(
        row["product_version_id"], identity.product_version_id(row), "product_version_id"
    )
    check_identity(row["descriptor_id"], identity.descriptor_id(row), "descriptor_id")


def _geometry(row: dict[str, Any]) -> None:
    check_identity(row["geometry_id"], identity.geometry_id(row), "geometry_id")
    geometry = row["geometry"]
    if geometry is None:
        return
    if geometry["type"] == "Point":
        require(
            geometry["coordinates"][0] < 180,
            "POINT_LONGITUDE",
            "Standardized point longitude must be below +180 degrees.",
            "geometry",
        )
        return
    coordinates = geometry["coordinates"]
    polygons = [coordinates] if geometry["type"] == "Polygon" else coordinates
    require(
        all(ring[0] == ring[-1] for polygon in polygons for ring in polygon),
        "UNCLOSED_RING",
        "Polygon rings must close.",
        "geometry",
    )


def _run(row: dict[str, Any]) -> None:
    check_identity(row["recipe_id"], identity.recipe_id(row), "recipe_id")
    timeline = [parse_utc(row[k]) for k in ("created_at", "started_at", "finished_at") if row[k]]
    require(timeline == sorted(timeline), "RUN_TIME_ORDER", "Run timestamps must be chronological.")
    require(
        row["status"] != "RUNNING" or row["started_at"] is not None,
        "RUN_TIME_STATE",
        "A running attempt requires a start timestamp.",
        "started_at",
    )
    require(
        row["status"] not in {"PLANNED", "RUNNING"} or row["finished_at"] is None,
        "RUN_TIME_STATE",
        "An active attempt cannot have a finish timestamp.",
        "finished_at",
    )
    require(
        not row["outputs"] or row["status"] == "COMPLETED",
        "UNPUBLISHED_OUTPUTS",
        "Published outputs require a completed attempt.",
        "outputs",
    )


def _observation(row: dict[str, Any]) -> None:
    try:
        validate_acquisition(row["acquisition"])
    except ScientificError as error:
        detail = error.diagnostic
        raise ScientificError(
            Diagnostic(detail.category, detail.code, detail.message, ("acquisition", *detail.path))
        ) from None
    require(
        row["position"] is None or row["position"][0] < 180,
        "POINT_LONGITUDE",
        "Standardized point longitude must be below +180 degrees.",
        "position",
        0,
    )
    seen = set()
    for pos, measurement in enumerate(row["native_measurements"]):
        key = measurement["source_key"]
        require(
            key not in seen,
            "DUPLICATE_MEASUREMENT",
            "An observation contains duplicate source measurement occurrences.",
            "native_measurements",
            pos,
            "source_key",
        )
        seen.add(key)
        require(
            measurement["measurement_id"] == identity.measurement_id(row["observation_id"], key),
            "IDENTITY_MISMATCH",
            "Measurement identity differs from the approved recipe.",
            "native_measurements",
            pos,
            "measurement_id",
        )
        _measurement(measurement)


def _measurement(row: dict[str, Any]) -> None:
    require(
        not row.get("retrieval_support_key") or row.get("retrieval_lineage"),
        "MISSING_RETRIEVAL_LINEAGE",
        "Shared retrieval support requires lineage evidence.",
        "retrieval_lineage",
    )
    require(
        row["measurement_id"] not in row.get("retrieval_lineage", ()),
        "SELF_REFERENTIAL_LINEAGE",
        "A measurement cannot serve as its own retrieval evidence.",
        "retrieval_lineage",
    )


def _config(row: dict[str, Any]) -> None:
    check_identity(row["config_id"], identity.config_id(row), "config_id")
    if "product_descriptor_ids" in row:
        allowed = set(row["product_descriptor_ids"])
        require(
            all(
                rule["descriptor_id"] in allowed
                for rule in row.get("native_confidence_filters", [])
            ),
            "FILTER_OUTSIDE_PRODUCT_SCOPE",
            "A confidence filter targets an excluded descriptor.",
            "native_confidence_filters",
        )


def _association(row: dict[str, Any]) -> None:
    check_identity(row["edge_id"], identity.edge_id(row), "edge_id")
    require(
        row["association_probability"] is None,
        "UNCALIBRATED_PROBABILITY",
        "Uncalibrated P0 associations cannot report a probability.",
        "association_probability",
    )
    require(
        row["modis_observation_id"] != row["viirs_observation_id"],
        "DUPLICATE_ENDPOINT",
        "Candidate endpoints must be distinct observations.",
    )
    area = row.get("intersection_area_m2")
    separation = row.get("polygon_separation_m")
    require(
        area is None or area == 0 or separation is None or separation == 0,
        "CONTRADICTORY_FOOTPRINT_METRICS",
        "A positive footprint intersection requires zero separation when both metrics are present.",
        "polygon_separation_m",
    )
    if row["outcome"] == "ELIGIBLE":
        require(
            row["acquisition_delta_s"] is not None,
            "MISSING_TIME_EVIDENCE",
            "An eligible association requires a reported time difference.",
            "acquisition_delta_s",
        )
    if any(
        row.get(k) is not None
        for k in (
            "intersection_area_m2",
            "iou",
            "smaller_footprint_overlap",
            "modis_overlap",
            "viirs_overlap",
            "polygon_separation_m",
        )
    ):
        require(
            row.get("area_distance_basis"),
            "MISSING_GEOMETRY_BASIS",
            "Footprint metrics require a declared measurement basis.",
            "area_distance_basis",
        )


def validate_local(record_type: str, row: dict[str, Any]) -> None:
    """Check a structurally valid individual record. Bundle links are checked separately."""
    if "missing_reasons" in row:
        check_missing(record_type, row)
    match record_type:
        case "RawAsset":
            check_identity(row["asset_id"], "asset:" + row["sha256"], "asset_id")
        case "ProductDescriptor":
            _product(row)
        case "SourceRecordReference":
            expected = identity.record_id(row["asset_id"], row["locator"], row["member_key"])
            check_identity(row["record_id"], expected, "record_id")
        case "Observation":
            _observation(row)
        case "NativeMeasurement":
            _measurement(row)
        case "GeometryRecord":
            _geometry(row)
        case "QCResult":
            check_identity(row["qc_id"], identity.qc_id(row), "qc_id")
        case "AssociationConfig":
            _config(row)
        case "ProcessingRun":
            _run(row)
        case "CandidateAssociation":
            _association(row)
        case "AssociationDisposition":
            expected = identity.disposition_id(row["run_id"], row["observation_id"])
            check_identity(row["disposition_id"], expected, "disposition_id")
        case "IdentityAssessment":
            require(
                row["first_observation_id"] < row["second_observation_id"],
                "IDENTITY_ENDPOINT_ORDER",
                "Equivalence endpoints must be distinct and ordered.",
            )
