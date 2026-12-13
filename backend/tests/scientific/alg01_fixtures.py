"""Deterministic, explicitly synthetic input bytes for ALG-01 verification."""

from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from math import degrees
from random import Random
from typing import Any

from scientific_core import ScientificBundle, identity, load_synthetic_bundle

RADIUS_M = 6_371_000
START = datetime(2000, 1, 1, tzinfo=UTC)
SYNTHETIC_SEED = 2841


@dataclass(frozen=True)
class SyntheticPoint:
    sensor: str
    position: tuple[float, float] | None
    seconds: float | None
    precision: str = "MICROSECOND"
    detection: bool = True


def run_id(number: int) -> str:
    return f"run:00000000-0000-4000-8000-{number:012x}"


def utc_label(instant: datetime) -> str:
    return instant.isoformat().replace("+00:00", "Z")


def artifact(artifacts: dict[str, bytes], ref: str, value: Any) -> dict[str, str]:
    content = identity.canonical_bytes(value)
    artifacts[ref] = content
    return {"ref": ref, "sha256": sha256(content).hexdigest()}


def synthetic_payload(
    points: list[SyntheticPoint],
) -> tuple[dict[str, Any], dict[str, bytes]]:
    approved = load_synthetic_bundle().to_dict()
    payload = {
        "schema_version": "0.1.0",
        "data_origin": "SYNTHETIC",
        "fixture_note": "SYNTHETIC ALG-01 verification inputs. No satellite observations.",
        "products": approved["products"],
    }
    for group in (
        "raw_assets",
        "source_records",
        "observations",
        "geometries",
        "qc_results",
        "configs",
        "runs",
        "candidate_associations",
        "dispositions",
        "identity_assessments",
    ):
        payload[group] = []
    artifacts = {}
    ingest = approved["runs"][0]
    ingest["algorithm_versions"] = {"alg01_synthetic_fixture": "1"}
    ingest["limitations"] = ["Generated verification records. All values are synthetic."]
    ingest["inputs"] = []
    for sensor in ("MODIS", "VIIRS"):
        product = next(row for row in payload["products"] if row["instrument"] == sensor)
        template = next(
            row
            for row in approved["observations"]
            if row["descriptor_id"] == product["descriptor_id"]
        )
        native_rows = []
        positions = []
        for point in points:
            if point.sensor != sensor:
                continue
            instant = None if point.seconds is None else START + timedelta(seconds=point.seconds)
            longitude, latitude = point.position or (None, None)
            native = {
                "sensor": sensor,
                "longitude": "" if longitude is None else str(longitude),
                "latitude": "" if latitude is None else str(latitude),
                "time": "" if instant is None else utc_label(instant),
                "precision": point.precision,
                "detection": str(point.detection),
            }
            native_rows.append(native)
            positions.append(point)
        if not native_rows:
            continue
        # CSV fields here are generated scalars without embedded delimiters.
        csv_bytes = (
            "sensor,longitude,latitude,time,precision,detection\n"
            + "".join(",".join(row.values()) + "\n" for row in native_rows)
        ).encode()
        ref = f"alg01-synthetic:{sensor}.csv"
        asset = {
            "asset_id": identity.asset_id(csv_bytes),
            "data_origin": "SYNTHETIC",
            "sha256": sha256(csv_bytes).hexdigest(),
            "size_bytes": len(csv_bytes),
            "media_type": "text/csv",
            "source_namespace": product["source_namespace"],
            "locator": ref,
            "missing_reasons": {},
        }
        artifacts[ref] = csv_bytes
        payload["raw_assets"].append(asset)
        ingest["inputs"].append({"ref": ref, "sha256": asset["sha256"]})
        for ordinal, (point, native) in enumerate(zip(positions, native_rows, strict=True), 1):
            locator = {"kind": "CSV", "ordinal": ordinal, "dialect_id": "alg01-synthetic-csv-v1"}
            source_id = identity.record_id(asset["asset_id"], locator, "record")
            payload["source_records"].append(
                {
                    "record_id": source_id,
                    "asset_id": asset["asset_id"],
                    "locator": locator,
                    "member_key": "record",
                    "native_fields": native,
                }
            )
            row = deepcopy(template)
            row["source_record_id"] = source_id
            row["observation_id"] = identity.observation_id(
                product["product_version_id"], source_id
            )
            row["position"] = list(point.position) if point.position is not None else None
            row["native_position"] = None
            row["native_measurements"] = []
            row["native_confidence"] = None
            row["native_qa"] = None
            row["source_detection"] = point.detection
            row.pop("native_geometry_id", None)
            row["standard_position_provenance"] = "Synthetic CRS84 test coordinates"
            row["acquisition"] = {
                "utc": native["time"] or None,
                "precision": point.precision,
                "provenance": "Synthetic UTC representative",
            }
            row["missing_reasons"] = {
                field: "NOT_PROVIDED"
                for field in ("/native_position", "/native_confidence", "/native_qa")
            }
            if point.position is None:
                row["missing_reasons"]["/position"] = "NOT_PROVIDED"
                row.pop("standard_position_provenance")
            if point.seconds is None:
                row["missing_reasons"]["/acquisition/utc"] = "NOT_PROVIDED"
            payload["observations"].append(row)
    ingest["manifest"] = artifact(artifacts, "alg01-synthetic:manifest", ingest["inputs"])
    ingest["outputs"] = [
        artifact(artifacts, "alg01-synthetic:observations", payload["observations"])
    ]
    ingest["recipe_id"] = identity.recipe_id(ingest)
    payload["runs"].append(ingest)
    return payload, artifacts


def synthetic_bundle(points: list[SyntheticPoint]) -> ScientificBundle:
    return ScientificBundle(*synthetic_payload(points))


def sensitivity_points() -> list[SyntheticPoint]:
    points = []
    # Every pair is isolated from other groups by a 2-degree longitude gap.
    serial = 0
    for metres in (250, 750, 1500, 3500):
        for seconds in (150, 600, 1350, 2700):
            longitude_gap = degrees(metres / RADIUS_M)
            longitude = 2 * serial
            points.extend(
                (
                    SyntheticPoint("MODIS", (longitude, 0), 0),
                    SyntheticPoint("VIIRS", (longitude + longitude_gap, 0), seconds),
                )
            )
            serial += 1
    points.extend(
        (
            SyntheticPoint("VIIRS", (-120, -15), 0),
            SyntheticPoint("MODIS", None, 0),
            SyntheticPoint("VIIRS", (142, -46), None, "UNKNOWN"),
        )
    )
    return points


def benchmark_points(groups: int, per_sensor: int, *, dense_time: bool) -> list[SyntheticPoint]:
    rng = Random(SYNTHETIC_SEED)
    return [
        SyntheticPoint(
            sensor,
            # Allow multiple neighbours inside a cluster while keeping clusters disjoint.
            (-160 + index % 80 * 4 + rng.uniform(-0.03, 0.03), -50 + index // 80 * 2),
            (0 if dense_time else index * 7200) + rng.randrange(3601),
        )
        for index in range(groups)
        for sensor in ("MODIS", "VIIRS")
        for _ in range(per_sensor)
    ]
