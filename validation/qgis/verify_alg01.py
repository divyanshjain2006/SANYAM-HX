"""Compare exported ALG-01 synthetic candidates with offline QGIS measurements."""

import argparse
import csv
import json
import os
from hashlib import sha256
from math import pi
from pathlib import Path

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsCoordinateTransformContext,
    QgsDistanceArea,
    QgsPointXY,
)

RADIUS_M = 6_371_000
TOLERANCE_M = 2e-8


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def eligible_points(path: Path) -> dict[str, list[tuple[str, int, QgsPointXY]]]:
    """Read the supplied synthetic observation export for its unrestricted scope."""
    by_instrument: dict[str, list[tuple[str, int, QgsPointXY]]] = {"MODIS": [], "VIIRS": []}
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["data_origin"] != "SYNTHETIC":
                raise ValueError("This reproduction script expects the synthetic fixture export.")
            if (
                not row["longitude"]
                or not row["latitude"]
                or not row["epoch_ms"]
                or row["precision"] in {"DAY", "UNKNOWN"}
                or row["interval_basis"] == "GRANULE_SUPPORT"
                or row["source_detection"] == "False"
            ):
                continue
            by_instrument[row["instrument"]].append(
                (
                    row["observation_id"],
                    int(row["epoch_ms"]),
                    QgsPointXY(float(row["longitude"]), float(row["latitude"])),
                )
            )
    return by_instrument


def compare(export: Path, output: Path) -> dict:
    observations = export / "observations.csv"
    inventory = export / "candidate-inventory.json"
    points = eligible_points(observations)
    # CRS84 export is longitude, latitude. QGIS QgsPointXY uses x, y in EPSG:4326 here.
    geographic = QgsCoordinateReferenceSystem("EPSG:4326")
    equal_area = QgsCoordinateReferenceSystem("EPSG:6933")
    if not geographic.isValid() or not equal_area.isValid():
        raise RuntimeError("QGIS could not resolve the geographic or equal-area CRS.")
    context = QgsCoordinateTransformContext()
    reproject = QgsCoordinateTransform(geographic, equal_area, context)
    sphere = QgsDistanceArea()
    sphere.setSourceCrs(geographic, context)
    if not sphere.setEllipsoid(RADIUS_M, RADIUS_M) or not sphere.willUseEllipsoid():
        raise RuntimeError("QGIS could not configure a sphere with the comparison radius.")
    ellipsoid = QgsDistanceArea()
    ellipsoid.setSourceCrs(geographic, context)
    if not ellipsoid.setEllipsoid("WGS84") or not ellipsoid.willUseEllipsoid():
        raise RuntimeError("QGIS could not configure the WGS 84 ellipsoid.")
    quarter = sphere.measureLine(QgsPointXY(0, 0), QgsPointXY(90, 0))
    if abs(quarter - pi * RADIUS_M / 2) > TOLERANCE_M:
        raise RuntimeError("QGIS spherical quarter-circle check failed.")

    pairs = {}
    for mid, mt, mp in points["MODIS"]:
        for vid, vt, vp in points["VIIRS"]:
            delta_s = abs(mt - vt) / 1000
            if delta_s <= 3600:
                pairs[mid, vid] = (
                    delta_s,
                    sphere.measureLine(mp, vp),
                    ellipsoid.measureLine(mp, vp),
                    reproject.transform(mp).distance(reproject.transform(vp)),
                )

    configurations = []
    diff_rows = []
    for run in json.loads(inventory.read_text(encoding="utf-8")):
        config = run["provenance"]["configuration"]
        distance = config["parameters"]["max_centroid_distance_m"]
        time = config["max_acquisition_delta_s"]
        expected = {
            (row["modis_observation_id"], row["viirs_observation_id"]): row
            for row in run["candidate_associations"]
        }
        actual = {
            pair
            for pair, (delta, spherical, _, _) in pairs.items()
            if delta <= time and spherical <= distance
        }
        shared = expected.keys() & actual
        max_error = max(
            (abs(expected[pair]["centroid_distance_m"] - pairs[pair][1]) for pair in shared),
            default=0.0,
        )
        max_time_error = max(
            (abs(expected[pair]["acquisition_delta_s"] - pairs[pair][0]) for pair in shared),
            default=0.0,
        )
        configurations.append(
            {
                "run_id": run["provenance"]["run_id"],
                "config_id": config["config_id"],
                "distance_limit_m": distance,
                "time_limit_s": time,
                "engine_edges": len(expected),
                "qgis_spherical_edges": len(actual),
                "engine_only": len(expected.keys() - actual),
                "qgis_only": len(actual - expected.keys()),
                "max_abs_sphere_difference_m": max_error,
                "max_abs_time_difference_s": max_time_error,
            }
        )
        if (distance, time) == (2000, 1800):
            for mid, vid in sorted(expected.keys() | actual):
                delta, spherical, wgs84, planar = pairs[mid, vid]
                diff_rows.append(
                    {
                        "modis_observation_id": mid,
                        "viirs_observation_id": vid,
                        "engine_included": (mid, vid) in expected,
                        "qgis_sphere_included": (mid, vid) in actual,
                        "acquisition_delta_s": delta,
                        "qgis_sphere_m": spherical,
                        "qgis_wgs84_ellipsoid_m": wgs84,
                        "qgis_epsg6933_planar_m": planar,
                    }
                )

    pair_csv = output / "qgis-reference-comparison.csv"
    with pair_csv.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(diff_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(diff_rows)
    return {
        "data_origin": "SYNTHETIC",
        "qgis_version": Qgis.QGIS_VERSION,
        "input_coordinate_order": "CRS84 longitude latitude; QgsPointXY x y",
        "comparison_radius_m": RADIUS_M,
        "absolute_tolerance_m": TOLERANCE_M,
        "source_sha256": {path.name: digest(path) for path in (observations, inventory)},
        "script_sha256": digest(Path(__file__)),
        "configurations": configurations,
        "reference_comparison_csv_sha256": digest(pair_csv),
        "pass": all(
            row["engine_only"] == row["qgis_only"] == 0
            and row["max_abs_time_difference_s"] == 0
            and row["max_abs_sphere_difference_m"] <= TOLERANCE_M
            for row in configurations
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--qgis-prefix", type=Path)
    args = parser.parse_args()
    os.environ["PROJ_NETWORK"] = "OFF"
    if args.qgis_prefix is not None:
        QgsApplication.setPrefixPath(str(args.qgis_prefix), True)
    application = QgsApplication([], False)
    application.initQgis()
    args.output.mkdir(parents=True, exist_ok=False)
    report = compare(args.export, args.output)
    (args.output / "qgis-report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"QGIS {Qgis.QGIS_VERSION} spherical grid equivalence: {report['pass']}")
    if not report["pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
