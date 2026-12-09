"""Cross-record admission for a self-contained scientific observation bundle."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from . import identity
from .errors import Diagnostic, ScientificError, require
from .models import Record, RecordType, freeze, reconcile_observation, thaw
from .parsing import snapshot_json
from .provenance import artifact_bytes, verify_bytes
from .schema import validate_structure
from .timestamps import has_reported_time, parse_utc

_GROUPS: dict[str, RecordType] = {
    "raw_assets": "RawAsset",
    "products": "ProductDescriptor",
    "source_records": "SourceRecordReference",
    "observations": "Observation",
    "geometries": "GeometryRecord",
    "qc_results": "QCResult",
    "configs": "AssociationConfig",
    "runs": "ProcessingRun",
    "candidate_associations": "CandidateAssociation",
    "dispositions": "AssociationDisposition",
    "identity_assessments": "IdentityAssessment",
}


def _index(data: dict[str, Any]) -> dict[str, Record]:
    index: dict[str, Record] = {}
    pairs = set()
    for group, kind in _GROUPS.items():
        for pos, payload in enumerate(data[group]):
            try:
                record = Record(kind, payload)
                identifier = record.identifier
                if identifier is None:
                    pair = (payload["first_observation_id"], payload["second_observation_id"])
                    require(
                        pair not in pairs,
                        "DUPLICATE_IDENTITY_ASSESSMENT",
                        "The bundle has multiple assessments for the same pair.",
                    )
                    pairs.add(pair)
                    continue
                if kind == "Observation" and identifier in index:
                    reconcile_observation(index[identifier], record)
                require(
                    identifier not in index,
                    "DUPLICATE_ID",
                    "A bundle can list each identified record only once.",
                )
                index[identifier] = record
            except ScientificError as error:
                detail = error.diagnostic
                raise ScientificError(
                    Diagnostic(
                        detail.category, detail.code, detail.message, (group, pos, *detail.path)
                    )
                ) from None
    return index


@dataclass(frozen=True, slots=True)
class _Links:
    records: Mapping[str, Record]
    artifacts: Mapping[str, bytes]

    def get(self, identifier: str, kind: RecordType) -> Mapping[str, Any]:
        record = self.records.get(identifier)
        require(
            record is not None and record.record_type == kind,
            "MISSING_REFERENCE",
            f"Expected a resolvable {kind} reference.",
        )
        return record.data

    def check_evidence(self, refs: set[str], measurements: set[str]) -> None:
        require(
            refs <= (self.records.keys() | self.artifacts.keys() | measurements),
            "MISSING_EVIDENCE",
            "A scientific evidence or lineage reference does not resolve.",
        )


def _check_observation(row: Mapping[str, Any], links: _Links) -> None:
    source = links.get(row["source_record_id"], "SourceRecordReference")
    product = links.get(row["descriptor_id"], "ProductDescriptor")
    asset = links.get(source["asset_id"], "RawAsset")
    expected = identity.observation_id(product["product_version_id"], source["record_id"])
    require(
        row["observation_id"] == expected,
        "IDENTITY_MISMATCH",
        "Observation identity disagrees with its product version and source record.",
        "observation_id",
    )
    require(
        asset["source_namespace"] == product["source_namespace"],
        "SOURCE_NAMESPACE_MISMATCH",
        "Asset and product descriptor namespaces disagree.",
    )
    run = links.get(row["ingestion_run_id"], "ProcessingRun")
    require(
        run["purpose"] in {"INGESTION", "SYNTHETIC_FIXTURE"} and run["status"] == "COMPLETED",
        "INGESTION_RUN_MISMATCH",
        "An observation requires a completed ingestion attempt.",
    )
    confidence = row["native_confidence"]
    encoding = product.get("confidence_encoding")
    if confidence is not None and encoding is not None:
        require(
            confidence["encoding"] == encoding,
            "CONFIDENCE_ENCODING_MISMATCH",
            "Native confidence disagrees with the linked descriptor's encoding.",
            "native_confidence",
        )
    if "native_geometry_id" in row:
        geometry = links.get(row["native_geometry_id"], "GeometryRecord")
        require(
            geometry["quality"] == "NATIVE_CORNERS"
            and geometry["observation_id"] == row["observation_id"],
            "NATIVE_GEOMETRY_MISMATCH",
            "Native geometry must belong to the linked observation.",
        )


def _check_config(config: Mapping[str, Any], links: _Links) -> None:
    products = [
        links.get(ref, "ProductDescriptor") for ref in config.get("product_descriptor_ids", ())
    ]
    if products:
        require(
            {row["instrument"] for row in products} == {"MODIS", "VIIRS"},
            "INCOMPATIBLE_PRODUCT_PAIRING",
            "An explicit product scope must permit both instruments.",
        )
    for rule in config.get("native_confidence_filters", ()):
        product = links.get(rule["descriptor_id"], "ProductDescriptor")
        expected = {"AT_LEAST": "NUMERIC", "IN_SET": "CATEGORICAL"}[rule["operator"]]
        require(
            product.get("confidence_encoding") == expected,
            "INCOMPATIBLE_CONFIDENCE_FILTER",
            "Confidence filter operator disagrees with the descriptor's encoding.",
        )


def _check_run(run: Mapping[str, Any], links: _Links) -> None:
    if run["config_id"] is not None:
        config = links.get(run["config_id"], "AssociationConfig")
        if run["purpose"] == "ASSOCIATION":
            require(
                run["algorithm_versions"].get(config["algorithm"]) == config["algorithm_version"],
                "RUN_ALGORITHM_MISMATCH",
                "Run and configuration declare different method versions.",
            )
    for entry in (run["manifest"], *run["inputs"], *run["outputs"]):
        verify_bytes(artifact_bytes(links.artifacts, entry["ref"]), entry["sha256"])


def _association_config(run_id: str, links: _Links) -> Mapping[str, Any]:
    run = links.get(run_id, "ProcessingRun")
    require(
        run["purpose"] == "ASSOCIATION" and run["status"] == "COMPLETED",
        "ASSOCIATION_RUN_MISMATCH",
        "Published assessments require a completed association attempt.",
    )
    return links.get(run["config_id"], "AssociationConfig")


def _in_scope(observation: Mapping[str, Any], config: Mapping[str, Any]) -> bool:
    scope = config.get("product_descriptor_ids")
    return scope is None or observation["descriptor_id"] in scope


def _passes_confidence(observation: Mapping[str, Any], config: Mapping[str, Any]) -> bool:
    confidence = observation["native_confidence"]
    for rule in config.get("native_confidence_filters", ()):
        if rule["descriptor_id"] != observation["descriptor_id"]:
            continue
        if confidence is None or confidence["scheme"] != rule["scheme"]:
            return False
        if rule["operator"] == "IN_SET":
            if confidence["raw_value"] not in rule["value"]:
                return False
        else:
            value = confidence.get("numeric_value")
            if value is None or value < rule["value"]:
                return False
    return True


def _geometry_eligible(geometry: Mapping[str, Any], config: Mapping[str, Any]) -> bool:
    return geometry["quality"] in config["parameters"]["allowed_geometry_qualities"] and (
        config.get("uncertainty_policy") != "REQUIRE_GEOMETRY_UNCERTAINTY"
        or geometry.get("position_uncertainty_m") is not None
    )


def _check_footprint_metrics(edge: Mapping[str, Any], config: Mapping[str, Any]) -> None:
    parameters = config["parameters"]
    if parameters["spatial_relation"] == "POSITIVE_AREA_INTERSECTION":
        area = edge.get("intersection_area_m2")
        require(
            area is not None and area > 0,
            "FOOTPRINT_GATE",
            "Positive area evidence is required by the configured spatial relation.",
        )
    else:
        separation = edge.get("polygon_separation_m")
        area = edge.get("intersection_area_m2")
        require(
            (area is not None and area > 0)
            or (separation is not None and separation <= parameters["max_polygon_separation_m"]),
            "FOOTPRINT_GATE",
            "Expected intersection evidence or separation within the configured bound.",
        )
    for metric in ("iou", "smaller_overlap", "modis_overlap", "viirs_overlap"):
        minimum = parameters.get("min_" + metric)
        value = edge.get("smaller_footprint_overlap" if metric == "smaller_overlap" else metric)
        require(
            minimum is None or (value is not None and value >= minimum),
            "FOOTPRINT_GATE",
            "Overlap evidence does not meet a configured threshold.",
        )


def _check_edge(edge: Mapping[str, Any], links: _Links) -> tuple[str, str]:
    config = _association_config(edge["run_id"], links)
    require(
        all(edge[k] == config[k] for k in ("config_id", "algorithm", "algorithm_version")),
        "EDGE_CONFIG_MISMATCH",
        "Association method and configuration must match its attempt.",
    )
    endpoints = (edge["modis_observation_id"], edge["viirs_observation_id"])
    observations = tuple(links.get(ref, "Observation") for ref in endpoints)
    geometries = []
    for sensor, observation in zip(("modis", "viirs"), observations, strict=True):
        product = links.get(observation["descriptor_id"], "ProductDescriptor")
        require(
            product["instrument"] == sensor.upper(),
            "ENDPOINT_POLARITY",
            "Association endpoints must identify observations from the stated instruments.",
        )
        require(
            _in_scope(observation, config),
            "OBSERVATION_OUT_OF_SCOPE",
            "Association endpoint falls outside the configured descriptor scope.",
        )
        geometry_ref = edge.get(sensor + "_geometry_id")
        if geometry_ref is not None:
            geometry = links.get(geometry_ref, "GeometryRecord")
            require(
                geometry["observation_id"] == observation["observation_id"],
                "GEOMETRY_ENDPOINT_MISMATCH",
                "Edge geometry belongs to a different observation.",
            )
            geometries.append(geometry)
    left, right = (item["acquisition"] for item in observations)
    delta = edge["acquisition_delta_s"]
    if delta is not None:
        require(
            left["utc"] is not None and right["utc"] is not None,
            "MISSING_TIME_EVIDENCE",
            "A reported time difference requires two acquisition representatives.",
        )
        expected = abs((parse_utc(left["utc"]) - parse_utc(right["utc"])).total_seconds())
        require(
            delta == expected,
            "TIME_DELTA_MISMATCH",
            "Recorded difference disagrees with the UTC acquisition representatives.",
        )
    if edge["outcome"] == "ELIGIBLE":
        require(
            has_reported_time(left)
            and has_reported_time(right)
            and delta <= config["max_acquisition_delta_s"],
            "ASSOCIATION_TIME_GATE",
            "Eligible association does not meet the reported time gate.",
        )
        require(
            all(_passes_confidence(item, config) for item in observations),
            "CONFIDENCE_GATE",
            "Eligible association lacks compatible native confidence evidence.",
        )
        if config["algorithm"] == "HAVERSINE_BASELINE":
            distance = edge["centroid_distance_m"]
            require(
                all(item["position"] is not None for item in observations)
                and distance is not None
                and distance <= config["parameters"]["max_centroid_distance_m"],
                "ASSOCIATION_DISTANCE_GATE",
                "Centroid evidence does not meet the configured gate.",
            )
        else:
            require(
                len(geometries) == 2
                and all(_geometry_eligible(item, config) for item in geometries),
                "FOOTPRINT_SUPPORT",
                "Eligible footprint edge lacks compatible geometry support.",
            )
            _check_footprint_metrics(edge, config)
    return endpoints


def _check_disposition(
    item: Mapping[str, Any],
    links: _Links,
    eligible: set[tuple[str, str]],
    footprint_support: Mapping[str, list[Mapping[str, Any]]],
) -> None:
    run_id, observation_id = item["run_id"], item["observation_id"]
    config = _association_config(run_id, links)
    observation = links.get(observation_id, "Observation")
    state = item["state"]
    has_eligible = (run_id, observation_id) in eligible
    require(
        state == "AMBIGUOUS" or (state == "HAS_ELIGIBLE_EDGE") == has_eligible,
        "DISPOSITION_EDGE_MISMATCH",
        "Disposition contradicts the run's eligible edges.",
    )
    if state == "UNMATCHED":
        require(
            _in_scope(observation, config)
            and has_reported_time(observation["acquisition"])
            and _passes_confidence(observation, config),
            "UNEVALUABLE_UNMATCHED",
            "Unmatched requires eligible inputs and a completed search.",
        )
        supported = (
            observation["position"] is not None
            if config["algorithm"] == "HAVERSINE_BASELINE"
            else any(
                _geometry_eligible(g, config) for g in footprint_support.get(observation_id, ())
            )
        )
        require(
            supported, "UNEVALUABLE_UNMATCHED", "Unmatched observation lacks required geometry."
        )


def _validate_links(data: dict[str, Any], links: _Links) -> None:
    evidence: set[str] = set()
    measurements: set[str] = set()
    eligible: set[tuple[str, str]] = set()
    geometries: dict[str, list[Mapping[str, Any]]] = {}
    for asset in data["raw_assets"]:
        verify_bytes(
            artifact_bytes(links.artifacts, asset["locator"]),
            asset["sha256"],
            size_bytes=asset["size_bytes"],
        )
    for record in data["source_records"]:
        links.get(record["asset_id"], "RawAsset")
    for config in data["configs"]:
        _check_config(config, links)
    for run in data["runs"]:
        _check_run(run, links)
    for observation in data["observations"]:
        _check_observation(observation, links)
        for measurement in observation["native_measurements"]:
            measurements.add(measurement["measurement_id"])
            evidence.update(measurement.get("retrieval_lineage", ()))
    for geometry in data["geometries"]:
        links.get(geometry["observation_id"], "Observation")
        geometries.setdefault(geometry["observation_id"], []).append(geometry)
        if "derivation_run_id" in geometry:
            run = links.get(geometry["derivation_run_id"], "ProcessingRun")
            require(
                run["purpose"] in {"GEOMETRY", "SYNTHETIC_FIXTURE"}
                and run["status"] == "COMPLETED",
                "GEOMETRY_RUN_MISMATCH",
                "Derived geometry requires a completed geometry attempt.",
            )
        evidence.update(geometry["source_refs"])
    for result in data["qc_results"]:
        links.get(result["observation_id"], "Observation")
        run = links.get(result["run_id"], "ProcessingRun")
        require(
            run["purpose"] in {"QC", "SYNTHETIC_FIXTURE"} and run["status"] == "COMPLETED",
            "QC_RUN_MISMATCH",
            "Published QC results require a completed QC attempt.",
        )
        evidence.update(result["evidence_refs"])
    for edge in data["candidate_associations"]:
        endpoints = _check_edge(edge, links)
        if edge["outcome"] == "ELIGIBLE":
            eligible.update((edge["run_id"], endpoint) for endpoint in endpoints)
        evidence.update(edge["evidence_refs"])
    for disposition in data["dispositions"]:
        _check_disposition(disposition, links, eligible, geometries)
    for assessment in data["identity_assessments"]:
        links.get(assessment["first_observation_id"], "Observation")
        links.get(assessment["second_observation_id"], "Observation")
        evidence.update(assessment["evidence_refs"])
    links.check_evidence(evidence, measurements)


@dataclass(frozen=True, slots=True, init=False)
class ScientificBundle:
    """Structurally and semantically admitted records with immutable projections."""

    data: Mapping[str, Any]
    records: Mapping[str, Record]
    artifacts: Mapping[str, bytes]

    def __init__(self, data: dict[str, Any], artifacts: Mapping[str, bytes]) -> None:
        require(not hasattr(self, "data"), "ALREADY_PUBLISHED", "A published bundle is immutable.")
        snapshot = snapshot_json(data)
        validate_structure("ObservationBundle", snapshot)
        require(
            isinstance(artifacts, Mapping),
            "INVALID_ARTIFACT_MAPPING",
            "Expected a mapping of artifact locators to bytes.",
        )
        supplied = dict(artifacts)
        require(
            all(type(k) is str and type(v) is bytes for k, v in supplied.items()),
            "INVALID_ARTIFACT_MAPPING",
            "Artifact locators must be strings and payloads must be bytes.",
        )
        records = _index(snapshot)
        for record in records.values():
            if "data_origin" in record.data:
                require(
                    record.data["data_origin"] == snapshot["data_origin"],
                    "ORIGIN_MISMATCH",
                    "A record origin disagrees with its bundle.",
                )
        _validate_links(snapshot, _Links(records, supplied))
        published = freeze(snapshot)
        record_index = freeze(records)
        artifact_index = freeze(supplied)
        object.__setattr__(self, "records", record_index)
        object.__setattr__(self, "artifacts", artifact_index)
        object.__setattr__(self, "data", published)

    def to_dict(self) -> dict[str, Any]:
        return thaw(self.data)
