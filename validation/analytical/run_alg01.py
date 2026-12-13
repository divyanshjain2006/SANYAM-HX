"""Run local ALG-01 sensitivity evidence, interoperable exports and benchmarks.

Use from the repository root with the registered scientific-core interpreter.
All generated inputs are synthetic and require no network access.
"""

import argparse
import csv
import json
import platform
import subprocess
import sys
import tracemalloc
from collections import Counter
from datetime import datetime
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from statistics import median
from time import perf_counter

from scientific_core import ScientificBundle, haversine_configuration, identity
from scientific_core.matching.baseline import (
    ALGORITHM_VERSION,
    REFERENCE_RADIUS_M,
    run_baseline,
    sensitivity_grid,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "backend/tests/scientific"
sys.path.insert(0, str(FIXTURES))
from alg01_fixtures import (  # noqa: E402
    SYNTHETIC_SEED,
    benchmark_points,
    run_id,
    sensitivity_points,
    synthetic_payload,
)
from alg01_reference import exhaustive  # noqa: E402

EXPERIMENT_ID = "alg01-synthetic-grid-and-runtime-v1"
DEPENDENCIES = (
    "jsonschema",
    "referencing",
    "rfc8785",
    "jsonschema-specifications",
    "attrs",
    "rpds-py",
)
FILES = (
    "backend/scientific_core/configuration.py",
    "backend/scientific_core/identity.py",
    "backend/scientific_core/matching/baseline/__init__.py",
    "backend/scientific_core/matching/baseline/distance.py",
    "backend/tests/scientific/alg01_fixtures.py",
    "backend/tests/scientific/alg01_reference.py",
    "backend/tests/scientific/test_alg01.py",
    "validation/analytical/run_alg01.py",
)
ABS_TOLERANCE_M = 2e-8
BENCHMARK_REPEATS = 3
REFERENCE_DISTANCE_M, REFERENCE_TIME_S = 2000, 1800


def digest_bytes(content: bytes) -> str:
    return sha256(content).hexdigest()


def write_json(path: Path, payload: object) -> str:
    content = (json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    path.write_bytes(content)
    return digest_bytes(content)


def write_csv(path: Path, fields: tuple[str, ...], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def hashes(path: Path) -> dict[str, str]:
    return {p.name: digest_bytes(p.read_bytes()) for p in sorted(path.iterdir()) if p.is_file()}


def reference_config():
    return haversine_configuration(
        earth_radius_m=REFERENCE_RADIUS_M,
        algorithm_version=ALGORITHM_VERSION,
        max_centroid_distance_m=REFERENCE_DISTANCE_M,
        max_acquisition_delta_s=REFERENCE_TIME_S,
    )


def verify_matches(result, expected: dict) -> float:
    active = {
        (row["modis_observation_id"], row["viirs_observation_id"]): (
            row["centroid_distance_m"],
            row["acquisition_delta_s"],
        )
        for row in result.candidate_associations
    }
    if active.keys() != expected.keys():
        raise RuntimeError("Endpoint pairs disagree with the independent exhaustive reference.")
    error_m = max((abs(active[key][0] - expected[key][0]) for key in active), default=0.0)
    if error_m > ABS_TOLERANCE_M or any(active[key][1] != expected[key][1] for key in active):
        raise RuntimeError("Candidate metrics disagree with the independent exhaustive reference.")
    return error_m


def export_checks(output: Path, bundle: ScientificBundle, reference_result: dict) -> None:
    properties = []
    features = []
    for row in sorted(bundle.data["observations"], key=lambda row: row["observation_id"]):
        stamp = row["acquisition"]
        product = bundle.records[row["descriptor_id"]].data
        position = row["position"]
        instant = stamp["utc"]
        fields = {
            "observation_id": row["observation_id"],
            "descriptor_id": row["descriptor_id"],
            "source_record_id": row["source_record_id"],
            "data_origin": bundle.data["data_origin"],
            "instrument": product["instrument"],
            "platform": product["platform"],
            "product_code": product["product_code"],
            "collection": product["collection"],
            "processing_mode": product["processing_mode"],
            "utc": instant,
            "precision": stamp["precision"],
            "interval_basis": stamp.get("interval", {}).get("basis"),
            "source_detection": row.get("source_detection"),
            "epoch_ms": int(datetime.fromisoformat(instant).timestamp() * 1000)
            if instant
            else None,
            "longitude": position[0] if position else None,
            "latitude": position[1] if position else None,
        }
        properties.append(fields)
        if position is not None:
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": list(position)},
                    "properties": fields,
                }
            )
    write_csv(output / "observations.csv", tuple(properties[0]), properties)
    write_json(
        output / "positioned-observations.geojson",
        {"type": "FeatureCollection", "features": features},
    )
    edge_fields = (
        "modis_observation_id",
        "viirs_observation_id",
        "edge_id",
        "run_id",
        "config_id",
        "centroid_distance_m",
        "acquisition_delta_s",
    )
    write_csv(
        output / "reference-candidates.csv",
        edge_fields,
        [
            {field: edge[field] for field in edge_fields}
            for edge in reference_result["candidate_associations"]
        ],
    )
    write_json(output / "reference-dispositions.json", reference_result["dispositions"])


def run_grid(output: Path) -> dict:
    payload, artifacts = synthetic_payload(sensitivity_points())
    bundle = ScientificBundle(payload, artifacts)
    for item in payload["raw_assets"]:
        basename = item["locator"].split(":")[-1]
        (output / basename).write_bytes(artifacts[item["locator"]])
    write_json(output / "admitted-synthetic-bundle.json", payload)
    write_json(
        output / "synthetic-artifacts.json",
        {key: value.decode() for key, value in artifacts.items()},
    )

    envelope = output / "candidate-inventory.json"
    inventory = []
    summaries = []
    edges_by_gate = {}
    reference_result = None
    for result in sensitivity_grid(
        bundle, reference_config(), run_ids=[run_id(100 + index) for index in range(16)]
    ):
        item = result.to_dict()
        config = item["provenance"]["configuration"]
        distance = config["parameters"]["max_centroid_distance_m"]
        seconds = config["max_acquisition_delta_s"]
        expected = exhaustive(bundle.data, REFERENCE_RADIUS_M, distance, seconds)
        max_error = verify_matches(result, expected)
        edges_by_gate[distance, seconds] = expected.keys()
        if (distance, seconds) == (REFERENCE_DISTANCE_M, REFERENCE_TIME_S):
            reference_result = item
        summaries.append(
            {
                "run_id": item["provenance"]["run_id"],
                "config_id": config["config_id"],
                "spatial_threshold_m": distance,
                "temporal_threshold_s": seconds,
                "eligible_edges": len(expected),
                "disposition_counts": dict(
                    sorted(Counter(row["state"] for row in item["dispositions"]).items())
                ),
                "exclusion_reason_counts": dict(
                    sorted(
                        Counter(
                            reason
                            for row in item["dispositions"]
                            if row["state"] == "NOT_EVALUATED"
                            for reason in row["reason_codes"]
                        ).items()
                    )
                ),
                "edges_sha256_rfc8785": digest_bytes(
                    identity.canonical_bytes(item["candidate_associations"])
                ),
                "dispositions_sha256_rfc8785": digest_bytes(
                    identity.canonical_bytes(item["dispositions"])
                ),
                "max_exhaustive_distance_delta_m": max_error,
            }
        )
        inventory.append(item)
    for (distance, seconds), pairs in edges_by_gate.items():
        for (larger_distance, larger_seconds), larger in edges_by_gate.items():
            if distance <= larger_distance and seconds <= larger_seconds and not pairs <= larger:
                raise RuntimeError("Candidate endpoints violate sensitivity grid monotonicity.")
    if reference_result is None:
        raise RuntimeError("The sensitivity grid omitted the reference preset.")
    export_checks(output, bundle, reference_result)
    return {
        "observations": len(payload["observations"]),
        "source_assets": reference_result["provenance"]["source_assets"],
        "input_records_sha256": reference_result["provenance"]["input_records_sha256"],
        "inventory_sha256_file_bytes": write_json(envelope, inventory),
        "monotonicity_check": "PASS",
        "exhaustive_equivalence": "PASS",
        "absolute_oracle_tolerance_m": ABS_TOLERANCE_M,
        "configurations": summaries,
    }


def measure(call):
    times = []
    for _ in range(BENCHMARK_REPEATS):
        begin = perf_counter()
        result = call()
        times.append(perf_counter() - begin)
        del result
    tracemalloc.start()
    try:
        outcome = call()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return outcome, {"wall_s": times, "median_s": median(times), "peak_traced_python_bytes": peak}


def run_benchmark(*, dense_time: bool, serial: int) -> dict:
    groups, per_sensor = 60, 10
    begin = perf_counter()
    payload, artifacts = synthetic_payload(
        benchmark_points(groups, per_sensor, dense_time=dense_time)
    )
    bundle = ScientificBundle(payload, artifacts)
    ready = perf_counter() - begin

    configuration = reference_config()
    attempt = run_id(serial)
    gate_args = (REFERENCE_RADIUS_M, REFERENCE_DISTANCE_M, REFERENCE_TIME_S)
    optimized, engine_stats = measure(lambda: run_baseline(bundle, configuration, run_id=attempt))
    expected, exhaustive_stats = measure(lambda: exhaustive(bundle.data, *gate_args))
    error_m = verify_matches(optimized, expected)
    exported = optimized.to_dict()
    products = {row["descriptor_id"]: row["instrument"] for row in bundle.data["products"]}
    by_sensor = {
        sensor: [
            datetime.fromisoformat(item["acquisition"]["utc"])
            for item in bundle.data["observations"]
            if products[item["descriptor_id"]] == sensor
        ]
        for sensor in ("MODIS", "VIIRS")
    }
    time_survivors = sum(
        abs((m - v).total_seconds()) <= REFERENCE_TIME_S
        for m in by_sensor["MODIS"]
        for v in by_sensor["VIIRS"]
    )
    return {
        "workload": "coincident time windows" if dense_time else "separated time windows",
        "seed": SYNTHETIC_SEED,
        "clusters": groups,
        "observations_per_sensor_per_cluster": per_sensor,
        "observations": len(payload["observations"]),
        "cartesian_pairs": (groups * per_sensor) ** 2,
        "pairs_inside_time_gate": time_survivors,
        "eligible_edges": len(expected),
        "max_exhaustive_distance_delta_m": error_m,
        "attempt": attempt,
        "configuration": exported["provenance"]["configuration"],
        "input_records_sha256": exported["provenance"]["input_records_sha256"],
        "source_assets": exported["provenance"]["source_assets"],
        "edges_sha256_rfc8785": digest_bytes(
            identity.canonical_bytes(exported["candidate_associations"])
        ),
        "dispositions_sha256_rfc8785": digest_bytes(
            identity.canonical_bytes(exported["dispositions"])
        ),
        "dataset_generation_and_admission_s": ready,
        "indexed_full_execution": engine_stats,
        "exhaustive_reference_metrics_and_pairs": exhaustive_stats,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="A new local directory for generated results.")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source_revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    grid = run_grid(args.output)
    benchmarks = [
        run_benchmark(dense_time=dense, serial=201 + index)
        for index, dense in enumerate((False, True))
    ]
    report = {
        "experiment_id": EXPERIMENT_ID,
        "data_origin": "SYNTHETIC",
        "git_head": source_revision,
        "execution_source_sha256": {
            path: digest_bytes((ROOT / path).read_bytes()) for path in FILES
        },
        "runtime": {
            "python": platform.python_version(),
            "os": platform.platform(),
            "machine": platform.machine(),
            "dependencies": {library: version(library) for library in DEPENDENCIES},
        },
        "benchmarks": benchmarks,
        "sensitivity": grid,
        "artifact_sha256": hashes(args.output),
        "limitations": [
            "Synthetic observation geometry and acquisition schedules. No physical reference labels.",
            "Timings begin after fixture generation and admission; indexed execution includes input fingerprints and contract IDs.",
            "Exhaustive reference emits pairs and metrics only. Timings do not isolate pure search speed.",
            "Memory uses tracemalloc during a separate repetition. It excludes pre-existing inputs and does not measure process RSS.",
        ],
    }
    write_json(args.output / "experiment-report.json", report)


if __name__ == "__main__":
    main()
