"""ALG-01 offline candidate generation and sensitivity experiments."""

from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from math import inf, nextafter
from typing import Any, Protocol
from uuid import UUID

from ... import identity
from ...configuration import validate_configuration
from ...errors import require
from ...graph import ScientificBundle, _Links, _check_config, _in_scope, _passes_confidence
from ...models import Record, freeze, thaw
from ...timestamps import has_reported_time, parse_utc
from .distance import Position, _distance_m, haversine_distance_m, validate_radius

__all__ = [
    "ALGORITHM_VERSION",
    "REFERENCE_RADIUS_M",
    "AssociationMethod",
    "AssociationResult",
    "haversine_distance_m",
    "prepare_input_fingerprint",
    "run_baseline",
    "sensitivity_grid",
]

ALGORITHM_VERSION = "alg-01-v1"
REFERENCE_RADIUS_M = 6_371_000
SPATIAL_THRESHOLDS_M = (500, 1000, 2000, 5000)
TEMPORAL_THRESHOLDS_S = (300, 900, 1800, 3600)
_DISTANCE_METHOD = "CRS84 spherical Haversine (radius_m from configuration)"
_EPOCH = datetime(1, 1, 1, tzinfo=UTC)
_MICROSECONDS = 1_000_000
_MAX_WINDOW_US = (datetime.max.replace(tzinfo=UTC) - _EPOCH).days * 86_400 * _MICROSECONDS
_MAX_WINDOW_US += 86_400 * _MICROSECONDS - 1


@dataclass(frozen=True, slots=True)
class AssociationResult:
    """Immutable execution output with contract-compatible records and local provenance."""

    provenance: Mapping[str, Any]
    candidate_associations: tuple[Mapping[str, Any], ...]
    dispositions: tuple[Mapping[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        """Return detached JSON data. The provenance envelope is internal to the core."""
        return thaw(
            {
                "provenance": self.provenance,
                "candidate_associations": self.candidate_associations,
                "dispositions": self.dispositions,
            }
        )


class AssociationMethod(Protocol):
    """Scientific execution shape for future geometry-based methods."""

    def __call__(
        self,
        bundle: ScientificBundle,
        config: Record,
        *,
        run_id: str,
        qc_exclusion_ids: Iterable[str] = (),
    ) -> AssociationResult: ...


@dataclass(frozen=True, slots=True)
class _Point:
    observation_id: str
    source_record_id: str
    position: Position
    utc: datetime
    time_us: int


@dataclass(frozen=True, slots=True)
class _Inputs:
    modis: tuple[_Point, ...]
    viirs: tuple[_Point, ...]
    viirs_times: tuple[int, ...]
    dispositions: dict[str, tuple[str, ...]]
    provenance: dict[str, Any]


@dataclass(frozen=True, slots=True)
class _Pair:
    modis: _Point
    viirs: _Point
    distance_m: float
    delta_s: float


def _run_id_is_valid(run_id: str) -> bool:
    if not isinstance(run_id, str) or not run_id.startswith("run:") or len(run_id) != 40:
        return False
    try:
        uid = UUID(run_id[4:])
    except ValueError:
        return False
    return uid.version == 4 and run_id == f"run:{uid}"


def _check_run_ids(bundle: ScientificBundle, run_ids: Sequence[str]) -> None:
    require(
        all(_run_id_is_valid(run_id) for run_id in run_ids),
        "INVALID_RUN_ID",
        "Expected canonical UUIDv4 association attempt identifiers.",
    )
    require(
        len(set(run_ids)) == len(run_ids)
        and all(run_id not in bundle.records for run_id in run_ids),
        "DUPLICATE_ASSOCIATION_ATTEMPT",
        "Each execution requires an unused attempt identifier within the supplied input.",
    )


def _prepare(bundle: ScientificBundle, config: Record, qc_exclusion_ids: Iterable[str]) -> _Inputs:
    require(
        isinstance(bundle, ScientificBundle),
        "UNADMITTED_OBSERVATION_BUNDLE",
        "Expected a validated scientific observation bundle.",
    )
    require(
        isinstance(config, Record)
        and config.record_type == "AssociationConfig"
        and config.data["algorithm"] == "HAVERSINE_BASELINE"
        and config.data["algorithm_version"] == ALGORITHM_VERSION,
        "UNSUPPORTED_ASSOCIATION_METHOD",
        "Expected a validated ALG-01 Haversine configuration for the implemented method version.",
    )
    scope = config.data
    validate_radius(scope["parameters"]["earth_radius_m"])
    links = _Links(bundle.records, bundle.artifacts)
    _check_config(scope, links)

    blocking = set()
    touched = set(scope.get("product_descriptor_ids", ()))
    touched.update(rule["descriptor_id"] for rule in scope.get("native_confidence_filters", ()))
    for identifier in qc_exclusion_ids:
        require(isinstance(identifier, str), "INVALID_QC_SELECTION", "Expected QC result IDs.")
        qc = links.get(identifier, "QCResult")
        require(
            qc["outcome"] == "FAIL",
            "INVALID_QC_SELECTION",
            "Only explicitly selected FAIL results can exclude observations.",
        )
        touched.update((identifier, qc["run_id"]))
        blocking.add(qc["observation_id"])

    by_sensor: dict[str, list[_Point]] = {"MODIS": [], "VIIRS": []}
    dispositions = {}
    assets = {}
    for row in sorted(bundle.data["observations"], key=lambda item: item["observation_id"]):
        observation_id = row["observation_id"]
        source_id = row["source_record_id"]
        product = bundle.records[row["descriptor_id"]].data
        asset_id = bundle.records[source_id].data["asset_id"]
        assets[asset_id] = bundle.records[asset_id].data["sha256"]
        touched.update(
            (observation_id, source_id, asset_id, row["descriptor_id"], row["ingestion_run_id"])
        )
        reasons = _exclusions(row, product, scope, observation_id in blocking)
        dispositions[observation_id] = reasons
        if reasons:
            continue

        instant = parse_utc(row["acquisition"]["utc"])
        delta = instant - _EPOCH
        time_us = (delta.days * 86_400 + delta.seconds) * _MICROSECONDS + delta.microseconds
        by_sensor[product["instrument"]].append(
            _Point(observation_id, source_id, row["position"], instant, time_us)
        )

    # Hash canonical records incrementally. LF separates JSON values (embedded LF is escaped).
    digest = sha256()
    for identifier in sorted(touched):
        digest.update(identity.canonical_bytes(bundle.records[identifier].to_dict()))
        digest.update(b"\n")
    viirs = tuple(
        sorted(by_sensor["VIIRS"], key=lambda point: (point.time_us, point.observation_id))
    )
    return _Inputs(
        tuple(by_sensor["MODIS"]),
        viirs,
        tuple(point.time_us for point in viirs),
        dispositions,
        {
            "data_origin": bundle.data["data_origin"],
            "input_records_encoding": "RFC8785-jsonl-by-record-id-v1",
            "input_records_sha256": digest.hexdigest(),
            "source_assets": [
                {"asset_id": asset_id, "sha256": assets[asset_id]} for asset_id in sorted(assets)
            ],
            "selected_qc_exclusion_ids": [
                identifier for identifier in sorted(touched) if identifier.startswith("qc:")
            ],
        },
    )


def _exclusions(
    row: Mapping[str, Any],
    product: Mapping[str, Any],
    config: Mapping[str, Any],
    qc_blocked: bool,
) -> tuple[str, ...]:
    checks = (
        ("OUTSIDE_PRODUCT_SCOPE", not _in_scope(row, config)),
        (
            "UNQUALIFIED_PRODUCT",
            product["verification"] not in {"SYNTHETIC", "VERIFIED_WITHIN_SCOPE"},
        ),
        ("SOURCE_NON_DETECTION", row.get("source_detection") is False),
        ("SELECTED_QC_FAILURE", qc_blocked),
        ("NATIVE_CONFIDENCE_GATE", not _passes_confidence(row, config)),
        ("MISSING_STANDARD_POSITION", row["position"] is None),
        ("UNUSABLE_ACQUISITION_TIME", not has_reported_time(row["acquisition"])),
    )
    return tuple(code for code, exclude in checks if exclude)


def _time_window_us(limit_s: float) -> int:
    # Widen by one float step for the index only, then use integer bounds and recheck seconds.
    if limit_s >= _MAX_WINDOW_US // _MICROSECONDS:
        return _MAX_WINDOW_US
    numerator, denominator = nextafter(limit_s, inf).as_integer_ratio()
    return (numerator * _MICROSECONDS) // denominator


def _pairs(inputs: _Inputs, distance_m: float, time_s: float, radius_m: float) -> Iterator[_Pair]:
    window = _time_window_us(time_s)
    for modis in inputs.modis:
        start = bisect_left(inputs.viirs_times, modis.time_us - window)
        end = bisect_right(inputs.viirs_times, modis.time_us + window)
        for index in range(start, end):
            viirs = inputs.viirs[index]
            delta = abs((viirs.utc - modis.utc).total_seconds())
            if delta <= time_s:
                distance = _distance_m(modis.position, viirs.position, radius_m)
                if distance <= distance_m:
                    yield _Pair(modis, viirs, distance, delta)


def _result(
    inputs: _Inputs, config: Record, run_id: str, pairs: Iterable[_Pair]
) -> AssociationResult:
    degree: Counter[str] = Counter()
    edges = []
    common = {
        "run_id": run_id,
        "config_id": config.identifier,
        "algorithm": config.data["algorithm"],
        "algorithm_version": config.data["algorithm_version"],
    }
    for pair in pairs:
        left, right = pair.modis, pair.viirs
        edge = {
            **common,
            "modis_observation_id": left.observation_id,
            "viirs_observation_id": right.observation_id,
            "centroid_distance_m": pair.distance_m,
            "acquisition_delta_s": pair.delta_s,
            "outcome": "ELIGIBLE",
            "evidence_refs": list(dict.fromkeys((left.source_record_id, right.source_record_id))),
            "reason_codes": ["INCLUSIVE_SPATIAL_AND_TEMPORAL_GATES"],
            "association_probability": None,
            "missing_reasons": {"/association_probability": "NOT_APPLICABLE"},
            "centroid_distance_method": _DISTANCE_METHOD,
        }
        edge["edge_id"] = identity.edge_id(edge)
        edges.append(edge)
        degree.update((left.observation_id, right.observation_id))

    dispositions = []
    for observation_id, exclusions in inputs.dispositions.items():
        count = degree[observation_id]
        if exclusions:
            state, reasons = "NOT_EVALUATED", list(exclusions)
        elif count > 1:
            state, reasons = "AMBIGUOUS", ["MULTIPLE_ELIGIBLE_EDGES"]
        elif count == 1:
            state, reasons = "HAS_ELIGIBLE_EDGE", ["ELIGIBLE_EDGE_PRESENT"]
        else:
            state, reasons = "UNMATCHED", ["NO_ELIGIBLE_EDGE_IN_SEARCH_SCOPE"]
        dispositions.append(
            {
                "run_id": run_id,
                "disposition_id": identity.disposition_id(run_id, observation_id),
                "observation_id": observation_id,
                "state": state,
                "reason_codes": reasons,
            }
        )
    edges.sort(key=lambda edge: (edge["modis_observation_id"], edge["viirs_observation_id"]))
    effective_config = identity.config_identity_payload(config.to_dict())
    effective_config["config_id"] = config.identifier
    return AssociationResult(
        freeze({**inputs.provenance, "run_id": run_id, "configuration": effective_config}),
        freeze(edges),
        freeze(dispositions),
    )


def prepare_input_fingerprint(
    bundle: ScientificBundle,
    config: Record,
    *,
    qc_exclusion_ids: Iterable[str] = (),
) -> tuple[str, str]:
    """Return the ALG-01 input encoding identifier and SHA-256 before pair search."""
    provenance = _prepare(bundle, config, qc_exclusion_ids).provenance
    return provenance["input_records_encoding"], provenance["input_records_sha256"]


def run_baseline(
    bundle: ScientificBundle,
    config: Record,
    *,
    run_id: str,
    qc_exclusion_ids: Iterable[str] = (),
) -> AssociationResult:
    """Evaluate the declared ALG-01 gates over every eligible point in the supplied bundle."""
    inputs = _prepare(bundle, config, qc_exclusion_ids)
    _check_run_ids(bundle, (run_id,))
    params = config.data["parameters"]
    pairs = _pairs(
        inputs,
        params["max_centroid_distance_m"],
        config.data["max_acquisition_delta_s"],
        params["earth_radius_m"],
    )
    return _result(inputs, config, run_id, pairs)


def sensitivity_grid(
    bundle: ScientificBundle,
    config: Record,
    *,
    run_ids: Sequence[str],
    qc_exclusion_ids: Iterable[str] = (),
) -> Iterator[AssociationResult]:
    """Evaluate 16 grids in distance-major order with fixed input and eligibility policy."""
    inputs = _prepare(bundle, config, qc_exclusion_ids)
    run_ids = tuple(run_ids)
    require(len(run_ids) == 16, "INVALID_SENSITIVITY_RUN_COUNT", "Expected 16 attempt identifiers.")
    _check_run_ids(bundle, run_ids)
    radius = config.data["parameters"]["earth_radius_m"]
    widest = tuple(_pairs(inputs, SPATIAL_THRESHOLDS_M[-1], TEMPORAL_THRESHOLDS_S[-1], radius))
    settings = (
        (distance, seconds)
        for distance in SPATIAL_THRESHOLDS_M
        for seconds in TEMPORAL_THRESHOLDS_S
    )
    for run_id, (distance, seconds) in zip(run_ids, settings, strict=True):
        payload = config.to_dict()
        del payload["config_id"]
        payload["parameters"]["max_centroid_distance_m"] = distance
        payload["max_acquisition_delta_s"] = seconds
        effective = validate_configuration(payload)
        pairs = (pair for pair in widest if pair.distance_m <= distance and pair.delta_s <= seconds)
        yield _result(inputs, effective, run_id, pairs)
