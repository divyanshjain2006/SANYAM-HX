"""Offline SCI-INT-01 source audit for four exact DATA-04 and DATA-05 assets."""

import argparse
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import stat
import struct
import sys
from tempfile import NamedTemporaryFile
from threading import Event

from ..errors import ScientificError, require
from ..timestamps import has_reported_time, parse_utc

METHOD = "SCI-INT-01-NATIVE-AUDIT-v1"
BASE = "682d24de6d8f89840ce37c6ddf5bd84186247f4e"
MANIFEST_SHA256 = "2dfc0262717eec94e0e1d94bb983279cf5b8384bcf3dd476bd51789549274010"
MANIFEST_BYTES = 80_164
BLOCK_BYTES = 1_048_576
REPORT_BYTES = 8 * BLOCK_BYTES
TIME_GATE_SECONDS = 1_800


@dataclass(frozen=True, slots=True)
class Pin:
    sensor: str
    role: str
    product: str
    name: str
    size: int
    sha256: str

    @property
    def asset_id(self) -> str:
        return "asset:" + self.sha256


PINS = (
    Pin(
        "MODIS",
        "fire",
        "MYD14",
        "MYD14.A2024001.2025.061.2024002111921.hdf",
        304_726,
        "8e0220e16b24fdde3d3011b89b996c76b9b3116729be40139fae1c624237a170",
    ),
    Pin(
        "MODIS",
        "geolocation",
        "MYD03",
        "MYD03.A2024001.2025.061.2024002151609.hdf",
        38_693_046,
        "75ec8bd2afbc0bd97e93308efce5096becb1f5ec41c7ea4b8f6a31f2df65d04b",
    ),
    Pin(
        "VIIRS",
        "fire",
        "VNP14IMG",
        "VNP14IMG.A2024001.1930.002.2024006110010.nc",
        839_937,
        "1557182f6c54bdc32acdb293fd72b42f8286714506c5a6cc1ae1db051d7e574c",
    ),
    Pin(
        "VIIRS",
        "geolocation",
        "VNP03IMG",
        "VNP03IMG.A2024001.1930.002.2024006075000.nc",
        173_683_238,
        "374f4a31a63c035aef4b4236744416392e6f0e65b22bdb848cc1ba77cd4a2081",
    ),
)
SELECTED_WINDOWS = {
    "MODIS": ("2024-01-01T20:25:00Z", "2024-01-01T20:30:00Z"),
    "VIIRS": ("2024-01-01T19:30:00Z", "2024-01-01T19:36:00Z"),
}
EXPECTED_COUNTS = {"MODIS": 11, "VIIRS": 418}


def _active(cancel: Event | None) -> None:
    require(cancel is None or not cancel.is_set(), "NATIVE_AUDIT_INTERRUPTED", "Audit interrupted.")


def _file_state(info: os.stat_result) -> tuple[int, ...]:
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _verify_file(path: Path, size: int, expected: str, cancel: Event | None) -> None:
    _active(cancel)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        initial = os.fstat(stream.fileno())
        require(
            stat.S_ISREG(initial.st_mode) and initial.st_size == size,
            "NATIVE_AUDIT_EXTENT",
            "Expected a regular original file of the pinned size.",
        )
        digest = sha256()
        remaining = size
        while remaining:
            _active(cancel)
            piece = stream.read(min(remaining, BLOCK_BYTES))
            require(piece, "NATIVE_AUDIT_EXTENT", "Original file ended before its pinned extent.")
            digest.update(piece)
            remaining -= len(piece)
        require(
            not stream.read(1), "NATIVE_AUDIT_EXTENT", "Original file exceeded its pinned extent."
        )
        require(
            digest.hexdigest() == expected, "NATIVE_AUDIT_DIGEST", "Original file digest differs."
        )
        require(
            _file_state(initial)
            == _file_state(os.fstat(stream.fileno()))
            == _file_state(path.lstat()),
            "NATIVE_AUDIT_INPUT_CHANGED",
            "Original file changed.",
        )


def _admit(manifest: Path, originals: tuple[Path, ...], cancel: Event | None) -> dict[str, Path]:
    _active(cancel)
    paths = {path.name: path for path in originals}
    require(
        len(originals) == len(PINS) and paths.keys() == {pin.name for pin in PINS},
        "NATIVE_AUDIT_INPUT_SET",
        "Supply exactly the four approved native basenames.",
    )
    _verify_file(manifest, MANIFEST_BYTES, MANIFEST_SHA256, cancel)
    for pin in PINS:
        _verify_file(paths[pin.name], pin.size, pin.sha256, cancel)
    return paths


def _utc(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _require_window(sensor: str, actual: tuple[datetime, datetime]) -> None:
    expected = tuple(parse_utc(value) for value in SELECTED_WINDOWS[sensor])
    require(
        actual == expected, "NATIVE_AUDIT_TIMING", "Reader granule window differs from its pin."
    )


def _plain(value):
    """Snapshot native metadata while preserving raw IEEE values and missingness."""
    if isinstance(value, Mapping):
        return {key: _plain(entry) for key, entry in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(entry) for entry in value]
    if isinstance(value, datetime):
        return _utc(value)
    if type(value) is float and not isfinite(value):
        return {"ieee754_binary64_be": struct.pack(">d", value).hex()}
    return value


def _canonical(value) -> bytes:
    return json.dumps(
        _plain(value), sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("ascii")


def _identity(domain: str, value) -> str:
    return f"{domain}:{sha256(_canonical([domain, 1, value])).hexdigest()}"


def _point(lon_lat, support: str) -> dict:
    return {
        "crs": "OGC:CRS84",
        "axis_order": ["longitude", "latitude"],
        "lon_lat": lon_lat,
        "support": support,
        "footprint": None,
        "position_uncertainty_m": None,
    }


def _row(
    fire: Pin,
    geo: Pin,
    acquisition: str,
    dataset_path: str,
    ordinal: int,
    line: int,
    sample: int,
    scan: int,
    point: dict,
    clock: dict,
    qa: dict,
    sparse: Mapping,
) -> dict:
    locator = {
        "asset_id": fire.asset_id,
        "dataset_path": dataset_path,
        "ordinal": ordinal,
        "row": line,
        "sample": sample,
        "scan": scan,
    }
    pixel = {"utc": None, "precision": "UNKNOWN", "provenance": "PIXEL_UTC_UNAVAILABLE_FROM_READER"}
    require(
        not has_reported_time(pixel), "NATIVE_AUDIT_TIMING", "Unavailable pixel time was admitted."
    )
    return {
        "source_id": _identity("native-source", locator),
        "native_locator": locator,
        "geolocation_asset_id": geo.asset_id,
        "acquisition_id": acquisition,
        "pixel_time": pixel,
        "scan_time": clock,
        "position": point,
        "qa": qa,
        "native_fields": sparse,
        "disposition": "UNUSABLE_ACQUISITION_TIME",
        "association": "ABSTAINED",
        "observation_opportunity": "UNKNOWN",
        "valid_non_detection": None,
        "retrieval_support": None,
        "qualified_frp": None,
        "retrieval_utc": None,
    }


def _modis(manifest, paths, fire, geo, hdf4_lib_dir, cancel):
    from .modis import VerifiedModisPair, open_c61_pair

    require(
        hdf4_lib_dir is not None,
        "NATIVE_AUDIT_RUNTIME",
        "Supply the qualified HDF4 library directory.",
    )
    spec = VerifiedModisPair(
        manifest, MANIFEST_SHA256, fire.name, hdf4_lib_dir, paths[fire.name], paths[geo.name]
    )
    with open_c61_pair(spec) as swath:
        metadata = swath.metadata
        actual = (metadata["fire"]["asset_id"], metadata["geolocation"]["asset_id"])
        require(
            actual == (fire.asset_id, geo.asset_id),
            "NATIVE_AUDIT_SOURCE_ID",
            "Reader identities differ.",
        )
        producer = metadata["fire"]["producer"]
        _require_window("MODIS", (parse_utc(producer["start_utc"]), parse_utc(producer["end_utc"])))
        acquisition = _identity(
            "native-acquisition",
            [
                fire.asset_id,
                geo.asset_id,
                producer["platform"],
                producer["orbit"],
                producer["start_utc"],
                producer["end_utc"],
            ],
        )
        output = []
        scan = None
        for native in swath.iter_fire_pixels():
            _active(cancel)
            require(
                len(output) < EXPECTED_COUNTS["MODIS"],
                "NATIVE_AUDIT_SPARSE_CENSUS",
                "Reader returned more than the approved sparse census.",
            )
            locator = native["provenance"]
            clock = native["scan_start"]
            if scan is None or scan.scan_index != locator["scan_index"]:
                scan = swath.read_scan(locator["scan_index"])
            centre_clock = scan.centre_clock
            lon_lat = native["centre"]["lon_lat"]
            require(native["pixel_time"] is None, "NATIVE_AUDIT_TIMING", "Unexpected pixel UTC.")
            require(
                locator["fire_asset_id"] == fire.asset_id
                and locator["geolocation_asset_id"] == geo.asset_id,
                "NATIVE_AUDIT_SOURCE_ID",
                "MODIS row identities differ.",
            )
            output.append(
                _row(
                    fire,
                    geo,
                    acquisition,
                    "FP_line",
                    locator["sparse_ordinal"],
                    locator["line"],
                    locator["sample"],
                    locator["scan_index"],
                    {
                        **_point(
                            lon_lat,
                            "MATCHED_MODIS_CENTRE" if lon_lat is not None else "UNAVAILABLE",
                        ),
                        "reader": native["centre"],
                    },
                    {
                        "kind": "SCAN_START",
                        "scale": "TAI93",
                        **asdict(clock),
                        "raw_tai93_hex": clock.raw_tai93.hex(),
                        "sample_support": native["scan_support"],
                        "centre_clock": asdict(centre_clock)
                        | {"raw_tai93_hex": centre_clock.raw_tai93.hex()},
                        "relative_to_granule": scan.start_relative_to_granule,
                        "native_scan_number": scan.native_scan_number,
                        "detector_row": locator["line"] - scan.line_start,
                        "scan_status": scan.status,
                        "frames": scan.frames,
                        "missing_frame_count": scan.missing_frame_count,
                    },
                    {"mask": native["mask"], **native["qa"]},
                    native["native_fields"],
                )
                | {"reader_source_records": native["source_records"], "reader_provenance": locator}
            )
        descriptors = swath.field_descriptors
    return (
        acquisition,
        metadata,
        {
            role: {name: asdict(field) for name, field in fields.items()}
            for role, fields in descriptors.items()
        },
        output,
    )


def _viirs(paths, fire, geo, cancel):
    from .viirs_c2 import (
        NativeAssetPin,
        ViirsReaderProfile,
        inspect_viirs_pair,
        iter_viirs_detections,
    )

    pins = [
        NativeAssetPin(paths[p.name], p.size, p.sha256, p.product, "STANDARD", MANIFEST_SHA256)
        for p in (fire, geo)
    ]
    pair = inspect_viirs_pair(*pins, profile=ViirsReaderProfile.STANDARD)
    require(
        (pair.fire_asset.asset_id, pair.geolocation_asset.asset_id)
        == (fire.asset_id, geo.asset_id),
        "NATIVE_AUDIT_SOURCE_ID",
        "Reader identities differ.",
    )
    _require_window("VIIRS", pair.coverage)
    acquisition = _identity(
        "native-acquisition",
        [
            fire.asset_id,
            geo.asset_id,
            "SUOMI-NPP",
            pair.acquisition_token,
            [_utc(t) for t in pair.coverage],
        ],
    )
    output = []
    for native in iter_viirs_detections(pair):
        _active(cancel)
        require(
            len(output) < EXPECTED_COUNTS["VIIRS"],
            "NATIVE_AUDIT_SPARSE_CENSUS",
            "Reader returned more than the approved sparse census.",
        )
        cell = native.cell
        clock = cell.scan
        require(cell.pixel_utc is None, "NATIVE_AUDIT_TIMING", "Unexpected pixel UTC.")
        require(
            (native.fire_asset_id, native.geolocation_asset_id) == (fire.asset_id, geo.asset_id),
            "NATIVE_AUDIT_SOURCE_ID",
            "VIIRS row identities differ.",
        )
        lon_lat = cell.imagery_center[::-1] if cell.imagery_center is not None else None
        output.append(
            _row(
                fire,
                geo,
                acquisition,
                native.sparse_locator_path,
                native.sparse_ordinal,
                cell.row,
                cell.sample,
                clock.index,
                _point(lon_lat, cell.geometry_support)
                | {
                    "reader": {field: asdict(value) for field, value in cell.geolocation.items()},
                },
                {
                    "kind": clock.support,
                    "detector_row": cell.row % 32,
                    "scale": clock.source_time_scale,
                    "raw": clock.raw,
                    "raw_tai93_hex": {
                        name: float(clock.raw[name]).hex()
                        for name in ("scan_start_time", "ev_mid_time", "scan_end_time")
                    },
                    "start_mid_end_utc": [_utc(t) for t in clock.utc_start_mid_end],
                    "quality": clock.time_quality,
                },
                {
                    "mask": int(cell.mask),
                    "algorithm_qa": cell.raw_algorithm_qa,
                    "unknown_algorithm_bits": cell.unknown_algorithm_bits,
                    "unknown_geolocation_bits": cell.unknown_geolocation_bits,
                    "bow_tie": cell.bow_tie.value,
                },
                {name: asdict(value) for name, value in native.sparse.items()},
            )
            | {
                "brightness_temperature_bands": native.brightness_temperature_bands,
                "reported_radiance_band": native.reported_radiance_band,
                "m13_retrieval_owner": native.m13_retrieval_owner,
            }
        )
    metadata = {
        "profile": pair.profile.value,
        "granule_token": pair.acquisition_token,
        "day_night": pair.day_night,
        "coverage": pair.coverage,
        "shape": pair.shape,
        "mask_counts": pair.mask_counts,
        "residual_count": pair.residual_count,
        "fire_creation_fill": pair.fire_hdf5_creation_fill,
    }
    return (
        acquisition,
        metadata,
        {"fire": pair.fire_metadata, "geolocation": pair.geolocation_metadata},
        output,
    )


def audit_pair(
    sensor: str,
    manifest: Path,
    originals: tuple[Path, ...],
    *,
    hdf4_lib_dir: Path | None = None,
    cancel: Event | None = None,
) -> bytes:
    """Return one canonical audit artifact from the selected qualified reader.

    Execute each sensor lane in its independently verified reader environment.
    The bytes describe reader output and eligibility, without running an association.
    """
    require(sensor in EXPECTED_COUNTS, "NATIVE_AUDIT_SENSOR", "Select MODIS or VIIRS.")
    paths = _admit(manifest, originals, cancel)
    fire, geo = (pin for pin in PINS if pin.sensor == sensor)
    _active(cancel)
    if sensor == "MODIS":
        acquisition, metadata, fields, rows = _modis(
            manifest, paths, fire, geo, hdf4_lib_dir, cancel
        )
    else:
        acquisition, metadata, fields, rows = _viirs(paths, fire, geo, cancel)
    _active(cancel)
    require(
        len(rows) == EXPECTED_COUNTS[sensor]
        and [row["native_locator"]["ordinal"] for row in rows] == list(range(len(rows)))
        and len({(row["native_locator"]["row"], row["native_locator"]["sample"]) for row in rows})
        == len(rows),
        "NATIVE_AUDIT_SPARSE_CENSUS",
        "Reader output differs from the approved sparse census.",
    )
    _admit(manifest, originals, cancel)
    dates = {
        sensor_name: [datetime.fromisoformat(value) for value in span]
        for sensor_name, span in SELECTED_WINDOWS.items()
    }
    gap = int((dates["MODIS"][0] - dates["VIIRS"][1]).total_seconds())
    recipe = {
        "method": METHOD,
        "accepted_reader_base": BASE,
        "sensor": sensor,
        "assets": [asdict(pin) for pin in PINS],
        "intake_manifest_sha256": MANIFEST_SHA256,
        "pair_acquisition_id": acquisition,
        "time_policy": "ALG01_REPORTED_UTC_MINUTE_OR_FINER",
    }
    result = (
        _canonical(
            {
                "recipe": recipe,
                "recipe_id": _identity("native-audit", recipe),
                "reader_metadata": metadata,
                "field_descriptors": fields,
                "nominal_windows_utc": SELECTED_WINDOWS,
                "nominal_window_gap_s": gap,
                "nominal_window_gate_pass": gap <= TIME_GATE_SECONDS,
                "inclusive_baseline_gate_s": TIME_GATE_SECONDS,
                "sparse_count": len(rows),
                "time_excluded_count": len(rows),
                "observations": rows,
                "association": "ABSTAINED",
                "valid_non_detection": None,
            }
        )
        + b"\n"
    )
    require(
        len(result) <= REPORT_BYTES, "NATIVE_AUDIT_REPORT_EXTENT", "Audit extent exceeds profile."
    )
    _active(cancel)
    return result


def _publish(target: Path, report: bytes, cancel: Event) -> None:
    """Publish a complete artifact with one link operation and no overwrite."""
    _active(cancel)
    temporary = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix=".native-audit-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(report)
            stream.flush()
            os.fsync(stream.fileno())
        _active(cancel)
        os.link(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink()


def main() -> int:
    """Audit one sensor lane to a new local file with the qualified runtime."""
    from .viirs_c2 import ViirsReaderError

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sensor", choices=EXPECTED_COUNTS)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--hdf4-lib-dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("originals", nargs=4, type=Path)
    args = parser.parse_args()
    cancel = Event()
    try:
        report = audit_pair(
            args.sensor,
            args.manifest,
            tuple(args.originals),
            hdf4_lib_dir=args.hdf4_lib_dir,
            cancel=cancel,
        )
        _publish(args.output, report, cancel)
    except KeyboardInterrupt:
        print("NATIVE_AUDIT_INTERRUPTED", file=sys.stderr)
        return 130
    except ScientificError as failure:
        print(failure.diagnostic.code, file=sys.stderr)
        return 1
    except ViirsReaderError as failure:
        print(failure.code, file=sys.stderr)
        return 1
    except OSError:
        print("NATIVE_AUDIT_IO", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
