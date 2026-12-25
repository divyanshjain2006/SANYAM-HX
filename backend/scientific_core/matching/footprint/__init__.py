"""Controlled offline ALG-02 association and guarded scientific readback."""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import datetime
from hashlib import sha256
from importlib.metadata import version
from itertools import chain, product
from math import sqrt
from typing import Any

from ... import identity
from ...configuration import footprint_meets_config
from ...errors import Diagnostic, ScientificError, require
from ...graph import ScientificBundle, _Links, _check_config, _in_scope, _passes_confidence
from ...models import Record, freeze, thaw
from ...timestamps import has_reported_time, parse_utc
from ..baseline import AssociationResult, _check_run_ids
from .metrics import (
    GRID_PER_METRE,
    FootprintPairMetrics,
    IndeterminateGeometry,
    InvalidSupport,
    QualifiedFootprint,
    measure_pair,
    qualify,
)

from .resources import (
    DEFAULT_BUDGET,
    ExecutionBudget,
    IncompleteFootprint,
    Meter,
    canonical_json,
    divide_exact,
    encode_exact,
    load_budgeted_json,
    reported_time_limit_us,
    reserve_canonical_numbers,
    wire_float,
)

ALGORITHM_VERSION = "alg-02-v1"
CHART = "SANYAM_SYNTHETIC_CARTESIAN_METRE_V1"
_SUPPORT_FORMAT = "ALG02_PLANAR_SUPPORTS_V1"
_GROUP_KEYS = {
    "raw_assets": "asset_id",
    "products": "descriptor_id",
    "source_records": "record_id",
    "observations": "observation_id",
    "geometries": "geometry_id",
    "qc_results": "qc_id",
    "runs": "run_id",
}


@dataclass(frozen=True, slots=True)
class FootprintMetricPolicy:
    """Versioned exact synthetic chart and numerical decision policy."""

    chart: str = CHART

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": "alg02-planar-exact-v1",
            "chart": self.chart,
            "axes": "XY",
            "linear_unit": "m",
            "grid_units_per_metre": GRID_PER_METRE,
            "axis_limit_m": 1_000_000,
            "edge_model": "STRAIGHT_SEGMENTS",
            "spatial_relation": "POSITIVE_AREA_INTERSECTION",
            "time_policy": "REPORTED_UTC_MINUTE_OR_FINER",
            "overlay": "EXACT_RATIONAL_VERTICAL_INTEGRATION",
            "separation": "CLOSED_SET_EUCLIDEAN",
        }


@dataclass(frozen=True, slots=True)
class PreparedFootprint:
    """Trusted immutable run inputs created by prepare_footprint before evaluation."""

    bundle: ScientificBundle
    config: Record
    manifest: bytes
    supports: bytes
    admission_inputs: Mapping[str, Any]
    support_geometries: Mapping[str, Any]
    time_limit_us: int
    run_template: Mapping[str, Any]
    budget: ExecutionBudget
    input_units: int
    preparation_work: int
    preparation_arithmetic_bits: int


@dataclass(frozen=True, slots=True)
class FootprintCandidate:
    """Unpublished run and checksummed artifact bytes."""

    run: Mapping[str, Any]
    artifacts: Mapping[str, bytes]


@dataclass(frozen=True, slots=True)
class FootprintPublication:
    """Verified offline readback and the existing scientific result projection."""

    bundle: ScientificBundle
    result: AssociationResult


@dataclass(frozen=True, slots=True)
class _Endpoint:
    observation_id: str
    geometry_id: str
    timestamp: datetime
    footprint: QualifiedFootprint


def _entry(ref: str, content: bytes) -> dict[str, str]:
    return {"ref": ref, "sha256": sha256(content).hexdigest()}


def _input_ref(kind: str, content: bytes) -> str:
    return f"alg02:{kind}:{sha256(content).hexdigest()}"


def _config_projection(payload: dict[str, Any], meter: Meter) -> dict[str, Any]:
    # Identity v1 orders filters using their canonical bytes as sort keys.
    reserve_canonical_numbers(payload.get("native_confidence_filters", ()), meter)
    return identity.config_identity_payload(payload)


def prepare_footprint(
    bundle: ScientificBundle,
    config: Record,
    *,
    run_id: str,
    geometry_ids_by_observation: Mapping[str, str | None],
    planar_supports: Mapping[str, Any],
    started_at: str,
    metric_policy: FootprintMetricPolicy = FootprintMetricPolicy(),
    qc_exclusion_ids: Iterable[str] = (),
    source_commit: str | None = None,
    budget: ExecutionBudget = DEFAULT_BUDGET,
) -> PreparedFootprint:
    """Bind the execution recipe and authoritative input snapshot before candidate search.

    Supply an ALG02_PLANAR_SUPPORTS_V1 artifact with kind, chart, units and
    geometries fields. Coordinates in the geometry mapping are integer µm.
    Missing observations in the selection map are equivalent to explicit nulls.
    """
    require(
        isinstance(bundle, ScientificBundle) and bundle.data["data_origin"] == "SYNTHETIC",
        "ALG02_SYNTHETIC_ONLY",
        "ALG-02 requires an admitted synthetic bundle.",
    )
    meter = Meter(budget, "preparation")
    meter.scan_input(
        bundle.data,
        bundle.artifacts,
        planar_supports,
        geometry_ids_by_observation,
        run_id,
        started_at,
        source_commit,
    )
    _check_run_ids(bundle, [run_id])
    parse_utc(started_at)
    require(
        isinstance(config, Record) and config.record_type == "AssociationConfig",
        "ALG02_CONFIG",
        "Expected an admitted association configuration.",
    )
    data = config.data
    meter.scan_input(data)
    params = data["parameters"]
    require(
        data["algorithm"] == "DETERMINISTIC_FOOTPRINT"
        and data["algorithm_version"] == ALGORITHM_VERSION
        and data["time_policy"] == "REPORTED_UTC_MINUTE_OR_FINER"
        and data.get("uncertainty_policy")
        in {None, "REPORT_WHEN_SUPPORTED", "REQUIRE_GEOMETRY_UNCERTAINTY"}
        and set(params) == {"spatial_relation", "allowed_geometry_qualities"}
        and params["spatial_relation"] == "POSITIVE_AREA_INTERSECTION"
        and set(params["allowed_geometry_qualities"]) <= {"SWATH_RECONSTRUCTED", "NATIVE_CORNERS"},
        "ALG02_CONFIG",
        "Configuration must select the supported synthetic positive-area policy.",
    )
    time_limit_us = reported_time_limit_us(
        canonical_json(data["max_acquisition_delta_s"], meter), meter
    )
    _check_config(data, _Links(bundle.records, bundle.artifacts))
    config_payload = config.to_dict()
    canonical_config = _config_projection(config_payload, meter)
    if config.identifier in bundle.records:
        require(
            _config_projection(bundle.records[config.identifier].to_dict(), meter)
            == canonical_config,
            "ALG02_CONFIG",
            "Configuration conflicts with the input bundle.",
        )
    canonical_config["config_id"] = config.identifier

    require(
        type(metric_policy) is FootprintMetricPolicy and metric_policy.chart == CHART,
        "ALG02_CHART",
        "Expected the supported synthetic Cartesian metre chart.",
    )
    policy = metric_policy.to_dict()
    try:
        support = thaw(planar_supports)
    except RecursionError as error:
        raise ScientificError(
            Diagnostic(
                "input",
                "ALG02_SUPPORT_SHAPE",
                "Expected bounded Polygon or MultiPolygon support nesting.",
            )
        ) from error
    require(
        isinstance(support, dict)
        and set(support) == {"kind", "chart", "units", "geometries"}
        and support["kind"] == _SUPPORT_FORMAT
        and support["chart"] == policy["chart"]
        and support["units"] == "m"
        and isinstance(support["geometries"], dict),
        "ALG02_CHART",
        "Planar support must declare the same metre chart and supported encoding.",
    )
    selected = dict(geometry_ids_by_observation)
    obs_ids = {row["observation_id"] for row in bundle.data["observations"]}
    require(
        selected.keys() <= obs_ids,
        "ALG02_SELECTION",
        "Selection references an unknown observation.",
    )
    for obs_id, geometry_id in selected.items():
        if geometry_id is None:
            continue
        record = bundle.records.get(geometry_id) if isinstance(geometry_id, str) else None
        require(
            record is not None
            and record.record_type == "GeometryRecord"
            and record.data["observation_id"] == obs_id,
            "ALG02_GEOMETRY_OWNER",
            "Selected geometry must belong to its observation.",
        )
    for geometry_id in support["geometries"]:
        record = bundle.records.get(geometry_id)
        require(
            record is not None and record.record_type == "GeometryRecord",
            "ALG02_SUPPORT_REF",
            "Planar support references an unknown geometry.",
        )
    qc_ids = set()
    for qc_id in qc_exclusion_ids:
        meter.scan_input(qc_id)
        meter.work(1)
        row = bundle.records.get(qc_id) if isinstance(qc_id, str) else None
        require(
            row is not None and row.record_type == "QCResult" and row.data["outcome"] == "FAIL",
            "ALG02_QC_SELECTION",
            "Only existing FAIL QC records may exclude observations.",
        )
        qc_ids.add(qc_id)

    for group in _GROUP_KEYS:
        size = len(bundle.data[group])
        meter.work(size * max(1, size.bit_length()))
    # ScientificBundle readback hashes each referenced artifact, including
    # repeated references, so reserve work per reference before assembly.
    for asset in bundle.data["raw_assets"]:
        meter.work((len(bundle.artifacts[asset["locator"]]) + 63) // 64)
    for prior_run in bundle.data["runs"]:
        for entry in chain((prior_run["manifest"],), prior_run["inputs"], prior_run["outputs"]):
            meter.work((len(bundle.artifacts[entry["ref"]]) + 63) // 64)
    original = bundle.to_dict()
    records = {
        group: sorted(original[group], key=lambda row: row[key])
        for group, key in _GROUP_KEYS.items()
    }
    records["runs"] = [run for run in records["runs"] if run["purpose"] != "ASSOCIATION"]
    for group, field in (("geometries", "source_refs"), ("qc_results", "evidence_refs")):
        for row in records[group]:
            row[field].sort()
    supports = canonical_json(support, meter)
    manifest = canonical_json(
        {
            "projection": "alg02-admission-v1",
            "origin": "SYNTHETIC",
            "configuration": canonical_config,
            "metric_policy": policy,
            "input_records": records,
            "selections": [
                {"observation_id": obs, "geometry_id": selected.get(obs)} for obs in sorted(obs_ids)
            ],
            "effective_qc_ids": sorted(qc_ids),
        },
        meter,
    )
    # Reuse immutable typed views of the exact bytes bound to the recipe.
    # Decode the complete support artifact, including unselected geometries.
    support_geometries = freeze(load_budgeted_json(supports, meter)["geometries"])
    admission_inputs = freeze(load_budgeted_json(manifest, meter))
    recipe = {
        "schema_version": "0.1.0",
        "data_origin": "SYNTHETIC",
        "purpose": "ASSOCIATION",
        "config_id": config.identifier,
        "manifest": _entry(_input_ref("admission", manifest), manifest),
        "inputs": [_entry(_input_ref("support", supports), supports)],
        "algorithm_versions": {data["algorithm"]: ALGORITHM_VERSION},
        "source_commit": source_commit,
        "dependency_versions": {lib: version(lib) for lib in ("jsonschema", "rfc8785")},
    }
    reserve_canonical_numbers(recipe, meter)
    template = {
        **recipe,
        "recipe_id": identity.recipe_id(recipe),
        "run_id": run_id,
        "status": "COMPLETED",
        "created_at": started_at,
        "started_at": started_at,
        "warnings": [],
        "failures": [],
        "missing_reasons": {"/source_commit": "NOT_PROVIDED"} if source_commit is None else {},
        "limitations": ["Synthetic planar support, exact reported UTC, exhaustive search."],
    }
    if canonical_config != config_payload:
        # Revalidating the normalized record hashes the config and its filter sort keys.
        reserve_canonical_numbers(canonical_config, meter)
        reserve_canonical_numbers(canonical_config.get("native_confidence_filters", ()), meter)
        config = Record("AssociationConfig", canonical_config)
    return PreparedFootprint(
        bundle,
        config,
        manifest,
        supports,
        admission_inputs,
        support_geometries,
        time_limit_us,
        freeze(template),
        budget,
        meter.usage["input_units"],
        meter.usage["work_units"],
        meter.usage["arithmetic_bits"],
    )


def _admit(
    manifest: Mapping[str, Any], supports: Mapping[str, Any], meter: Meter
) -> tuple[dict[str, list[_Endpoint]], dict[str, str]]:
    records, config = manifest["input_records"], manifest["configuration"]
    geometry = {row["geometry_id"]: row for row in records["geometries"]}
    sensors = {row["descriptor_id"]: row["instrument"] for row in records["products"]}
    qc_ids = set(manifest["effective_qc_ids"])
    blocked = {row["observation_id"] for row in records["qc_results"] if row["qc_id"] in qc_ids}
    selections = {row["observation_id"]: row["geometry_id"] for row in manifest["selections"]}
    by_sensor: dict[str, list[_Endpoint]] = {"MODIS": [], "VIIRS": []}
    excluded = {}
    for obs in records["observations"]:
        meter.work(1)
        obs_id, stamp = obs["observation_id"], obs["acquisition"]
        selection = selections[obs_id]
        sensor = sensors[obs["descriptor_id"]]
        if (
            sensor not in by_sensor
            or not _in_scope(obs, config)
            or not _passes_confidence(obs, config)
        ):
            excluded[obs_id] = "OUTSIDE_SEARCH_SCOPE"
        elif obs.get("source_detection") is False:
            excluded[obs_id] = "SOURCE_NON_DETECTION"
        elif obs_id in blocked:
            excluded[obs_id] = "QC_EXCLUDED"
        elif not has_reported_time(stamp):
            excluded[obs_id] = "REPORTED_TIME_UNAVAILABLE"
        elif selection is None or selection not in supports:
            excluded[obs_id] = "MISSING_SELECTED_GEOMETRY"
        elif not footprint_meets_config(geometry[selection], config):
            excluded[obs_id] = "UNSUPPORTED_GEOMETRY"
        else:
            try:
                qualified = qualify(thaw(supports[selection]), meter=meter)
            except InvalidSupport:
                excluded[obs_id] = "INVALID_SELECTED_GEOMETRY"
                continue
            except IndeterminateGeometry:
                excluded[obs_id] = "NUMERICAL_CLASSIFICATION_INDETERMINATE"
                continue
            by_sensor[sensor].append(
                _Endpoint(obs_id, selection, parse_utc(stamp["utc"]), qualified)
            )
    return by_sensor, excluded


def _metrics(metrics: FootprintPairMetrics, meter: Meter) -> tuple[dict, dict]:
    area = metrics.intersection_area_m2
    shared = {
        "intersection_area_m2": area,
        "iou": divide_exact(area, metrics.union_area_m2, meter),
        "modis_overlap": divide_exact(area, metrics.modis_area_m2, meter),
        "viirs_overlap": divide_exact(area, metrics.viirs_area_m2, meter),
        "smaller_footprint_overlap": divide_exact(
            area,
            min(metrics.modis_area_m2, metrics.viirs_area_m2),
            meter,
        ),
    }
    wire = {name: wire_float(value, meter) for name, value in shared.items()}
    if area.numerator > 0 and wire["intersection_area_m2"] == 0:
        raise IndeterminateGeometry(
            "Positive area cannot be represented in the accepted output units."
        )
    wire["polygon_separation_m"] = sqrt(wire_float(metrics.separation_squared_m2, meter))
    audit = {
        name: encode_exact(value, meter)
        for name, value in {
            **shared,
            "modis_area_m2": metrics.modis_area_m2,
            "viirs_area_m2": metrics.viirs_area_m2,
            "union_area_m2": metrics.union_area_m2,
            "separation_squared_m2": metrics.separation_squared_m2,
        }.items()
    }
    return wire, audit


def _exhaustive(prepared: PreparedFootprint, meter: Meter) -> tuple[dict, dict, dict]:
    manifest = prepared.admission_inputs
    config = manifest["configuration"]
    limit = prepared.time_limit_us
    sensors, excluded = _admit(manifest, prepared.support_geometries, meter)
    pair_count = len(sensors["MODIS"]) * len(sensors["VIIRS"])
    meter.peak("pairs", pair_count)
    if pair_count:
        # Gregorian separation fits 59 bits in microseconds. The additional
        # headroom covers the binary64 division by one million in the wire time.
        meter.peak("arithmetic_bits", 128)
    meter.work(pair_count + len(manifest["selections"]))
    meter.charge("evidence_bytes", len(b"[]") + len(b'{"dispositions":[],"edges":[]}'))
    run_id = prepared.run_template["run_id"]
    policy_hash = sha256(canonical_json(thaw(manifest["metric_policy"]), meter)).hexdigest()
    ledger, edges = {}, {}
    eligible, unresolved = Counter(), Counter()
    for modis, viirs in product(sensors["MODIS"], sensors["VIIRS"]):
        pair = (modis.observation_id, viirs.observation_id)
        delta = abs(modis.timestamp - viirs.timestamp)
        micros = (delta.days * 86_400 + delta.seconds) * GRID_PER_METRE + delta.microseconds
        wire, audit, contact = {}, {}, None
        if micros > limit:
            outcome, reason = "REJECTED", "TIME_GATE_EXCEEDED"
        else:
            try:
                measured = measure_pair(modis.footprint, viirs.footprint, meter=meter)
                wire, audit = _metrics(measured, meter)
                contact = measured.contact
            except IndeterminateGeometry:
                outcome, reason = "AMBIGUOUS", "NUMERICAL_CLASSIFICATION_INDETERMINATE"
                unresolved.update(pair)
            else:
                if measured.intersection_area_m2.numerator > 0:
                    outcome, reason = "ELIGIBLE", "POSITIVE_INTERSECTION_CERTIFIED"
                    eligible.update(pair)
                else:
                    outcome, reason = "REJECTED", "ZERO_INTERSECTION_CERTIFIED"
        ledger_row = {
            "endpoints": list(pair),
            "geometry_ids": [modis.geometry_id, viirs.geometry_id],
            "support": thaw(prepared.run_template["inputs"][0]),
            "policy_sha256": policy_hash,
            "outcome": outcome,
            "reason": reason,
            "acquisition_delta_us": str(micros),
            "contact": contact,
            "metrics_exact": audit,
        }
        edge = {
            "run_id": run_id,
            "config_id": config["config_id"],
            "algorithm": config["algorithm"],
            "algorithm_version": ALGORITHM_VERSION,
            "modis_observation_id": pair[0],
            "viirs_observation_id": pair[1],
            "modis_geometry_id": modis.geometry_id,
            "viirs_geometry_id": viirs.geometry_id,
            "outcome": outcome,
            "centroid_distance_m": None,
            "acquisition_delta_s": delta.total_seconds(),
            "association_probability": None,
            "reason_codes": [reason],
            "evidence_refs": [f"{run_id}:alg02-pair-ledger"],
            "missing_reasons": {
                "/centroid_distance_m": "NOT_APPLICABLE",
                "/association_probability": "NOT_APPLICABLE",
            },
            **wire,
        }
        if wire:
            edge["area_distance_basis"] = f"{CHART} planar m² and m; policy sha256:{policy_hash}"
        edge["edge_id"] = identity.edge_id(edge)
        # Serialize only a bounded row before reserving its exact contribution.
        meter.charge(
            "evidence_bytes",
            len(identity.canonical_bytes(ledger_row))
            + len(canonical_json(edge, meter))
            + 2 * bool(ledger),
        )
        ledger[pair] = ledger_row
        edges[pair] = edge
        meter.completed_pairs += 1
    dispositions = {}
    for row in manifest["selections"]:
        obs_id = row["observation_id"]
        count = eligible[obs_id]
        if obs_id in excluded:
            state, reasons = "NOT_EVALUATED", [excluded[obs_id]]
        elif unresolved[obs_id]:
            state, reasons = "AMBIGUOUS", ["INDETERMINATE_PAIR_PRESENT"]
            if count:
                reasons.append("ELIGIBLE_EDGE_PRESENT")
            if count > 1:
                reasons.append("MULTIPLE_ELIGIBLE_EDGES")
        elif count > 1:
            state, reasons = "AMBIGUOUS", ["MULTIPLE_ELIGIBLE_EDGES"]
        elif count:
            state, reasons = "HAS_ELIGIBLE_EDGE", ["ELIGIBLE_EDGE_PRESENT"]
        else:
            state, reasons = "UNMATCHED", ["NO_ELIGIBLE_EDGE_IN_SEARCH_SCOPE"]
        disposition = {
            "run_id": run_id,
            "observation_id": obs_id,
            "state": state,
            "reason_codes": reasons,
            "disposition_id": identity.disposition_id(run_id, obs_id),
        }
        meter.charge(
            "evidence_bytes", len(identity.canonical_bytes(disposition)) + bool(dispositions)
        )
        dispositions[obs_id] = disposition
    meter.work(
        (meter.usage["evidence_bytes"] + len(prepared.manifest) + len(prepared.supports) + 63) // 64
    )
    return ledger, edges, dispositions


def _execution_meter(prepared: PreparedFootprint, phase: str) -> Meter:
    return Meter(
        prepared.budget,
        phase,
        input_units=prepared.input_units,
        work_units=prepared.preparation_work,
        arithmetic_bits=prepared.preparation_arithmetic_bits,
    )


def evaluate_footprint(prepared: PreparedFootprint, *, finished_at: str) -> FootprintCandidate:
    """Build a candidate from the complete cross-sensor universe without publishing it."""
    meter = _execution_meter(prepared, "evaluation")
    ledger, edges, dispositions = _exhaustive(prepared, meter)
    run = thaw(prepared.run_template)
    run["finished_at"] = finished_at
    ledger_bytes = identity.canonical_bytes(list(ledger.values()))
    result_bytes = canonical_json(
        {
            "edges": list(edges.values()),
            "dispositions": list(dispositions.values()),
        },
        meter,
    )
    ledger_ref = f"{run['run_id']}:alg02-pair-ledger"
    results_ref = f"{run['run_id']}:alg02-results"
    run["outputs"] = [_entry(ledger_ref, ledger_bytes), _entry(results_ref, result_bytes)]
    artifacts = {
        run["manifest"]["ref"]: prepared.manifest,
        run["inputs"][0]["ref"]: prepared.supports,
        ledger_ref: ledger_bytes,
        results_ref: result_bytes,
    }
    return FootprintCandidate(freeze(run), freeze(artifacts))


def _validate_accounting(rows: Any, expected: dict, fields: tuple[str, ...], kind: str) -> None:
    require(isinstance(rows, list), "ALG02_OUTPUT_SHAPE", "Expected a canonical result array.")
    seen = set()
    for row in rows:
        require(
            isinstance(row, dict) and all(field in row for field in fields),
            "ALG02_OUTPUT_SHAPE",
            "An output identity is missing.",
        )
        key = row[fields[0]] if len(fields) == 1 else tuple(row[field] for field in fields)
        if fields == ("endpoints",):
            require(
                isinstance(key, list) and len(key) == 2,
                "ALG02_OUTPUT_SHAPE",
                "Expected ordered pair endpoints.",
            )
            key = tuple(key)
        parts = key if isinstance(key, tuple) else (key,)
        require(
            all(isinstance(part, str) for part in parts),
            "ALG02_OUTPUT_SHAPE",
            "Expected identifier strings.",
        )
        require(key not in seen, f"ALG02_DUPLICATE_{kind}", "Duplicate scientific output identity.")
        require(
            key in expected,
            f"ALG02_UNEXPECTED_{kind}",
            "Output identity is outside the admitted universe.",
        )
        seen.add(key)
    require(
        seen == expected.keys(),
        f"ALG02_MISSING_{kind}",
        "Submitted outputs omit admitted identities.",
    )


def verify_publication(
    prepared: PreparedFootprint, candidate: FootprintCandidate
) -> FootprintPublication:
    """Recompute admission, pair eligibility and dispositions from trusted pre-search inputs.

    Keep the prepared authority outside the evaluation/output transport. Only
    pass an authority returned by prepare_footprint for the intended attempt.
    """
    meter = _execution_meter(prepared, "publication")
    envelope = Meter(prepared.budget, "publication")
    envelope.scan_input(candidate.run)
    try:
        run = thaw(candidate.run)
    except RecursionError as error:
        raise ScientificError(
            Diagnostic(
                "input",
                "ALG02_OUTPUT_SHAPE",
                "Expected bounded run record nesting.",
            )
        ) from error
    artifacts = candidate.artifacts
    template = thaw(prepared.run_template)
    ledger_ref = f"{template['run_id']}:alg02-pair-ledger"
    results_ref = f"{template['run_id']}:alg02-results"
    input_ref, support_ref = template["manifest"]["ref"], template["inputs"][0]["ref"]
    require(
        artifacts.get(support_ref) == prepared.supports,
        "ALG02_SUPPORT_ARTIFACT",
        "Support differs from preparation.",
    )
    require(
        artifacts.get(input_ref) == prepared.manifest,
        "ALG02_ADMISSION_ARTIFACT",
        "Admission differs from preparation.",
    )
    require(
        len(artifacts) == 4
        and set(artifacts) == {input_ref, support_ref, ledger_ref, results_ref}
        and all(type(value) is bytes for value in artifacts.values()),
        "ALG02_OUTPUT_CHECKSUM",
        "Expected the four admitted artifact references and bytes.",
    )
    meter.check("evidence_bytes", len(artifacts[ledger_ref]) + len(artifacts[results_ref]))
    require(
        canonical_json(
            {k: v for k, v in run.items() if k not in {"finished_at", "outputs"}},
            meter,
        )
        == canonical_json(template, meter),
        "ALG02_RUN_RECIPE",
        "Run recipe or attempt differs from preparation.",
    )
    require(
        parse_utc(run.get("finished_at")) >= parse_utc(template["started_at"]),
        "ALG02_RUN_TIME",
        "Finish time precedes the prepared start time.",
    )
    require(
        run.get("outputs") == [_entry(ref, artifacts[ref]) for ref in (ledger_ref, results_ref)],
        "ALG02_OUTPUT_CHECKSUM",
        "Publication artifacts do not match declared output checksums.",
    )

    # Independence from candidate outputs: enumerate the trusted cross product
    # and certify its full scientific content before inspecting its submission.
    expected_ledger, expected_edges, expected_states = _exhaustive(prepared, meter)
    try:
        ledger, result = (
            load_budgeted_json(artifacts[ref], meter) for ref in (ledger_ref, results_ref)
        )
    except IncompleteFootprint:
        raise
    except (ValueError, RecursionError) as error:
        raise ScientificError(
            Diagnostic(
                "input",
                "ALG02_OUTPUT_SHAPE",
                "Expected bounded JSON evidence.",
            )
        ) from error
    require(
        isinstance(result, dict) and set(result) == {"edges", "dispositions"},
        "ALG02_OUTPUT_SHAPE",
        "Expected exactly the accepted result groups.",
    )
    _validate_accounting(ledger, expected_ledger, ("endpoints",), "PAIR")
    _validate_accounting(
        result["edges"], expected_edges, ("modis_observation_id", "viirs_observation_id"), "EDGE"
    )
    _validate_accounting(
        result["dispositions"], expected_states, ("observation_id",), "DISPOSITION"
    )
    for row in result["dispositions"]:
        require(
            row.get("state") != "UNMATCHED"
            or expected_states[row["observation_id"]]["state"] == "UNMATCHED",
            "ALG02_UNSUPPORTED_UNMATCHED",
            "UNMATCHED requires complete coverage and a certified zero-edge search.",
        )
    for edge in result["edges"]:
        pair = (edge["modis_observation_id"], edge["viirs_observation_id"])
        for obs_id, field in zip(pair, ("modis_geometry_id", "viirs_geometry_id"), strict=True):
            geometry_id = edge.get(field)
            geometry = (
                prepared.bundle.records.get(geometry_id) if isinstance(geometry_id, str) else None
            )
            require(
                geometry is not None
                and geometry.record_type == "GeometryRecord"
                and geometry.data["observation_id"] == obs_id,
                "ALG02_GEOMETRY_OWNER",
                "Output geometry belongs to a different observation.",
            )
            require(
                geometry_id == expected_edges[pair][field],
                "ALG02_UNSELECTED_GEOMETRY",
                "Output geometry differs from the prepared selection.",
            )
    require(
        artifacts[ledger_ref] == identity.canonical_bytes(list(expected_ledger.values()))
        and artifacts[results_ref]
        == canonical_json(
            {
                "edges": list(expected_edges.values()),
                "dispositions": list(expected_states.values()),
            },
            meter,
        ),
        "ALG02_EVIDENCE_MISMATCH",
        "Recomputed scientific evidence differs from submitted outputs.",
    )

    source = prepared.bundle.to_dict()
    if prepared.config.identifier not in prepared.bundle.records:
        source["configs"].append(prepared.config.to_dict())
    source["runs"].append(run)
    source["candidate_associations"].extend(result["edges"])
    source["dispositions"].extend(result["dispositions"])
    for ref in artifacts.keys() & prepared.bundle.artifacts.keys():
        require(
            artifacts[ref] == prepared.bundle.artifacts[ref],
            "ALG02_ARTIFACT_COLLISION",
            "An existing immutable artifact has different bytes.",
        )
    # Bundle admission rechecks identities for these numeric-capable records.
    # Other record identities use only string components. The admitted source
    # bundle already guarantees unique observations.
    for group in ("products", "source_records", "geometries", "runs", "configs"):
        reserve_canonical_numbers(source[group], meter)
    for config in source["configs"]:
        reserve_canonical_numbers(config.get("native_confidence_filters", ()), meter)
    published = ScientificBundle(source, {**prepared.bundle.artifacts, **artifacts})
    return FootprintPublication(
        published,
        AssociationResult(
            freeze(
                {
                    "run": run,
                    "coverage": {"evaluated_pairs": len(expected_ledger)},
                    "execution": {
                        "policy": "alg02-offline-budget-v4",
                        "budget": asdict(prepared.budget),
                        "usage": meter.usage,
                    },
                }
            ),
            freeze(result["edges"]),
            freeze(result["dispositions"]),
        ),
    )


def run_footprint(
    bundle: ScientificBundle,
    config: Record,
    *,
    run_id: str,
    geometry_ids_by_observation: Mapping[str, str | None],
    planar_supports: Mapping[str, Any],
    started_at: str,
    finished_at: str,
    metric_policy: FootprintMetricPolicy = FootprintMetricPolicy(),
    qc_exclusion_ids: Iterable[str] = (),
    source_commit: str | None = None,
    budget: ExecutionBudget = DEFAULT_BUDGET,
) -> FootprintPublication:
    """Run the offline method and return only after guarded scientific readback."""
    prepared = prepare_footprint(
        bundle,
        config,
        run_id=run_id,
        geometry_ids_by_observation=geometry_ids_by_observation,
        planar_supports=planar_supports,
        started_at=started_at,
        metric_policy=metric_policy,
        qc_exclusion_ids=qc_exclusion_ids,
        source_commit=source_commit,
        budget=budget,
    )
    return verify_publication(prepared, evaluate_footprint(prepared, finished_at=finished_at))
