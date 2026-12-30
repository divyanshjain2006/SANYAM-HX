"""Offline reader for the two qualified Suomi NPP VNP14IMG/VNP03IMG C2 pairs."""

import hashlib
import math
import os
import re
import stat
import sys
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import IntEnum, IntFlag, StrEnum
from pathlib import Path, PurePosixPath
from types import MappingProxyType
from typing import Any

from ._viirs_c2_schema import (
    ANGLE_PAIRS,
    CLOCK_FIELDS,
    CLOCK_LABELS,
    DENSE_FIELDS,
    GEO_FIELDS,
    GUIDE_ZERO_FILL,
    INTAKE_SHA256,
    SCAN_FIELDS,
    SEALED_PAIRS,
    SPARSE_FIELDS,
    Field,
)

_LINES_PER_SCAN = 32
_SAMPLES = 6400
_EPOCH = datetime(1993, 1, 1, tzinfo=UTC)
_CLOCK_DATE = date(2024, 1, 1)
_CLOCK_LEAPS = 10
# One Earth-view interval for this profile, rounded up from the qualified
# maximum of 0.563808084 seconds. See the evidence in the reader README.
_MAX_GRANULE_SCAN_TAIL = timedelta(milliseconds=564)
_RESIDUAL_BIT = 1 << 22
_RESERVED_BITS = 0xFF800000
_FIRE_CLASSES = (7, 8, 9)
_NAME = re.compile(r"(VNP14IMG|VNP03IMG)[.](A\d{7}[.]\d{4})[.]002[.]\d{13}[.]nc")
_HEX = re.compile(r"[0-9a-f]{64}")
_AXES = ("number_of_lines", "number_of_pixels")
Scalar = int | float
Metadata = Mapping[str, Any]


class ViirsReaderError(ValueError):
    """A source failed admission. The code is stable within this reader profile."""

    def __init__(self, code: str, detail: str):
        self.code = code
        super().__init__(f"{code}: {detail}")


class ViirsReaderProfile(StrEnum):
    STANDARD = "snpp-vnp14img-vnp03img-c2-v1"
    SYNTHETIC = "snpp-vnp14img-vnp03img-c2-v1-synthetic"


class FireMask(IntEnum):
    UNPROCESSED = 0
    BOW_TIE_DELETION = 1
    SUN_GLINT = 2
    WATER = 3
    CLOUD = 4
    LAND = 5
    UNCLASSIFIED = 6
    LOW = 7
    NOMINAL = 8
    HIGH = 9


class AlgorithmQA(IntFlag):
    """Documented VNP14IMG bit meanings. The source word remains available separately."""

    I1_NON_NOMINAL = 1 << 0
    I2_NON_NOMINAL = 1 << 1
    I3_NON_NOMINAL = 1 << 2
    I4_NON_NOMINAL = 1 << 3
    I5_NON_NOMINAL = 1 << 4
    GEO_NON_NOMINAL = 1 << 5
    M13_NON_NOMINAL = 1 << 6
    UNAMBIGUOUS_NIGHT_FIRE = 1 << 7
    BACKGROUND = 1 << 8
    BRIGHT_PIXEL_REJECTED = 1 << 9
    CANDIDATE = 1 << 10
    SCENE_BACKGROUND = 1 << 11
    FIRE_TEST_1 = 1 << 12
    FIRE_TEST_2 = 1 << 13
    FIRE_TEST_3 = 1 << 14
    FIRE_TEST_4 = 1 << 15
    SATURATION_CONDITION = 1 << 16
    GLINT_CONDITION = 1 << 17
    POTENTIAL_SAA = 1 << 18
    FIRE_OVER_WATER = 1 << 19
    PERSISTENCE_TEMPERATURE_TEST = 1 << 20
    PERSISTENCE_COUNT_TEST = 1 << 21
    RESIDUAL_BOW_TIE = _RESIDUAL_BIT


class BowTie(StrEnum):
    ORDINARY = "ORDINARY"
    DOWNLINK_DELETED = "DOWNLINK_DELETED"
    RESIDUAL = "RESIDUAL"


@dataclass(frozen=True, slots=True)
class NativeAssetPin:
    path: Path
    byte_size: int
    sha256: str
    product: str
    processing_mode: str
    intake_manifest_sha256: str | None = None

    @property
    def asset_id(self) -> str:
        """Use the core's content digest representation without loading all bytes."""
        return f"asset:{self.sha256}"


@dataclass(frozen=True, slots=True)
class RawValue:
    raw: Scalar
    value: Scalar | None
    missing_reason: str | None
    units: str | None


@dataclass(frozen=True, slots=True)
class ScanEvidence:
    index: int
    raw: Mapping[str, Scalar]
    utc_start_mid_end: tuple[datetime, datetime, datetime]
    source_time_scale: str = "TAI93"
    support: str = "CANDIDATE_SCAN"

    @property
    def time_quality(self) -> str:
        return "NOMINAL_FLAG" if self.raw["scan_quality"] == 0 else "NON_NOMINAL_UNINTERPRETED"


@dataclass(frozen=True, slots=True)
class ViirsNativeCell:
    row: int
    sample: int
    mask: FireMask
    raw_algorithm_qa: int
    bow_tie: BowTie
    geolocation: Mapping[str, RawValue]
    scan: ScanEvidence
    observation_opportunity: str = "UNKNOWN"
    pixel_utc: None = None
    footprint: None = None
    location_uncertainty: None = None

    @property
    def algorithm_qa(self) -> AlgorithmQA:
        return AlgorithmQA(self.raw_algorithm_qa & ~_RESERVED_BITS)

    @property
    def unknown_algorithm_bits(self) -> int:
        return self.raw_algorithm_qa & _RESERVED_BITS

    @property
    def unknown_geolocation_bits(self) -> int:
        return int(self.geolocation["quality_flag"].raw) & 0xF0

    @property
    def geometry_support(self) -> str:
        return "I_BAND_CENTER_ONLY" if self.imagery_center is not None else "UNAVAILABLE"

    @property
    def imagery_center(self) -> tuple[float, float] | None:
        lat = self.geolocation["latitude"].value
        lon = self.geolocation["longitude"].value
        # Preserve the reported coordinates even if their imagery support is unusable.
        if (
            lat is None
            or lon is None
            or self.bow_tie is BowTie.DOWNLINK_DELETED
            or self.geolocation["quality_flag"].raw != 0
            or self.algorithm_qa & AlgorithmQA.GEO_NON_NOMINAL
        ):
            return None
        return float(lat), float(lon)


@dataclass(frozen=True, slots=True)
class ViirsNativeDetection:
    fire_asset_id: str
    geolocation_asset_id: str
    sparse_ordinal: int
    cell: ViirsNativeCell
    sparse: Mapping[str, RawValue]
    sparse_locator_path: str = "/FP_line"
    brightness_temperature_bands: tuple[str, str] = ("I04", "I05")
    reported_radiance_band: str = "M13"
    m13_retrieval_owner: None = None
    m13_measurement_support: None = None
    frp_allocation: None = None


@dataclass(frozen=True, slots=True)
class ViirsPairEvidence:
    profile: ViirsReaderProfile
    fire_asset: NativeAssetPin
    geolocation_asset: NativeAssetPin
    acquisition_token: str
    day_night: str
    coverage: tuple[datetime, datetime]
    shape: tuple[int, int]
    fire_metadata: Metadata
    geolocation_metadata: Metadata
    scans: tuple[ScanEvidence, ...]
    mask_counts: tuple[int, ...]
    residual_count: int
    fire_hdf5_creation_fill: int | None
    _detections: tuple[ViirsNativeDetection, ...]


def _require(ok: bool, code: str, detail: str) -> None:
    if not ok:
        raise ViirsReaderError(code, detail)


def _pair_token(fire: NativeAssetPin, geo: NativeAssetPin, profile: ViirsReaderProfile) -> str:
    _require(isinstance(profile, ViirsReaderProfile), "PROFILE", "explicit profile required")
    tokens = []
    for pin, product in ((fire, "VNP14IMG"), (geo, "VNP03IMG")):
        match = _NAME.fullmatch(pin.path.name)
        _require(
            pin.product == product
            and match is not None
            and match[1] == product
            and _HEX.fullmatch(pin.sha256) is not None
            and type(pin.byte_size) is int
            and pin.byte_size > 0,
            "ASSET_PIN",
            product,
        )
        tokens.append(match[2])
    _require(tokens[0] == tokens[1], "PAIR_IDENTITY", "granule tokens differ")
    if profile is ViirsReaderProfile.STANDARD:
        actual = tuple((pin.path.name, pin.byte_size, pin.sha256) for pin in (fire, geo))
        _require(actual == SEALED_PAIRS.get(tokens[0]), "ASSET_PIN", "outside sealed pair scope")
        _require(
            all(
                p.processing_mode == "STANDARD" and p.intake_manifest_sha256 == INTAKE_SHA256
                for p in (fire, geo)
            ),
            "ASSET_PIN",
            "sealed Standard Processing provenance required",
        )
    else:
        _require(
            all(
                p.processing_mode == "SYNTHETIC" and p.intake_manifest_sha256 is None
                for p in (fire, geo)
            )
            and tokens[0] not in SEALED_PAIRS,
            "ASSET_PIN",
            "artificial pair required",
        )
    return tokens[0]


def _file_identity(status: Any) -> tuple[int, ...]:
    return status.st_dev, status.st_ino, status.st_size, status.st_mtime_ns, status.st_ctime_ns


@contextmanager
def _open(pin: NativeAssetPin) -> Iterator[Any]:
    # Delay loading the optional native library until a caller invokes the reader.
    try:
        from netCDF4 import Dataset
    except ImportError as exc:
        raise ViirsReaderError("DEPENDENCY", "install the optional native reader lock") from exc
    try:
        before = pin.path.lstat()
        _require(stat.S_ISREG(before.st_mode), "ASSET_BYTES", str(pin.path))
        with pin.path.open("rb") as source:
            identity = _file_identity(os.fstat(source.fileno()))
            _require(identity == _file_identity(before), "ASSET_BYTES", str(pin.path))
            _require(before.st_size == pin.byte_size, "ASSET_BYTES", str(pin.path))
            digest = hashlib.file_digest(source, "sha256").hexdigest()
            _require(digest == pin.sha256, "ASSET_BYTES", str(pin.path))
            _require(identity == _file_identity(pin.path.lstat()), "ASSET_BYTES", str(pin.path))
            fd_root = "/proc/self/fd" if sys.platform.startswith("linux") else "/dev/fd"
            with Dataset(f"{fd_root}/{source.fileno()}", mode="r") as dataset:
                _require(dataset.data_model == "NETCDF4", "SCHEMA", "NetCDF4 required")
                dataset.set_auto_maskandscale(False)
                dataset.set_auto_chartostring(False)
                yield dataset
            _require(
                identity
                == _file_identity(os.fstat(source.fileno()))
                == _file_identity(pin.path.lstat()),
                "ASSET_BYTES",
                str(pin.path),
            )
    except (OSError, RuntimeError) as exc:
        raise ViirsReaderError("FILE_READ", str(pin.path)) from exc


def _freeze(value: Any) -> Any:
    if hasattr(value, "tolist"):
        return _freeze(value.tolist())
    if isinstance(value, list | tuple):
        return tuple(map(_freeze, value))
    return value


def _attrs(node: Any) -> dict[str, Any]:
    return {name: _freeze(node.getncattr(name)) for name in node.ncattrs()}


def _metadata(group: Any) -> Metadata:
    variables = {
        name: MappingProxyType(
            {
                "dimensions": tuple(v.dimensions),
                "shape": tuple(v.shape),
                "dtype": v.dtype.name,
                "attributes": MappingProxyType(_attrs(v)),
            }
        )
        for name, v in group.variables.items()
    }
    return MappingProxyType(
        {
            "attributes": MappingProxyType(_attrs(group)),
            "dimensions": MappingProxyType(
                {name: (len(dim), dim.isunlimited()) for name, dim in group.dimensions.items()}
            ),
            "variables": MappingProxyType(variables),
            "groups": MappingProxyType({name: _metadata(g) for name, g in group.groups.items()}),
        }
    )


def _fields(
    group: Any, schema: Mapping[str, Field], axes: tuple[str, ...], shape: tuple[int, ...]
) -> dict[str, Any]:
    fields = {}
    for name, spec in schema.items():
        variable = group.variables.get(name)
        label = group.path.rstrip("/") + "/" + name
        _require(
            variable is not None
            and variable.dtype.name == spec.dtype
            and variable.dimensions == axes
            and variable.shape == shape,
            "SCHEMA",
            label,
        )
        attrs = _attrs(variable)
        lower, upper = spec.limits or (None, None)
        scale, offset = spec.packing or (None, None)
        expected = {
            "units": spec.units,
            "_FillValue": spec.fill,
            "valid_min": lower,
            "valid_max": upper,
            "scale_factor": scale,
            "add_offset": offset,
            "_Unsigned": None,
            "missing_value": None,
            "valid_range": None,
        }
        _require(all(attrs.get(key) == val for key, val in expected.items()), "ENCODING", label)
        fields[name] = variable
    return fields


def _utc_label(label: datetime) -> datetime:
    # The qualified native labels without an offset denote UTC.
    if label.tzinfo is None:
        return label.replace(tzinfo=UTC)
    return label.astimezone(UTC)


def _source_labels(
    fire: Any,
    geo: Any,
    fire_pin: NativeAssetPin,
    geo_pin: NativeAssetPin,
    token: str,
    profile: ViirsReaderProfile,
) -> tuple[str, datetime, datetime]:
    f, g = _attrs(fire), _attrs(geo)
    fire_build = {
        "ShortName": "VNP14IMG",
        "PlatformShortName": "SUOMI-NPP",
        "SensorShortname": "VIIRS",
        "VersionID": "002",
        "PGEVersion": "2.0.13",
        "ProcessVersionNumber": "3.1.9",
        "AlgorithmVersion": "NPP_PR14IMG 3.1.6",
        "SatelliteInstrument": "NPP_OPS",
        "LocalGranuleID": fire_pin.path.name,
        "VNP03IMG": geo_pin.path.name,
    }
    geo_build = {
        "ShortName": "VNP03IMG",
        "platform": "Suomi-NPP",
        "instrument": "VIIRS",
        "VersionId": "002",
        "PGEVersion": "3.0.34",
        "processing_version": "v3.0.0",
        "AlgorithmVersion": "NPP_PR03_VCST v3.0.0",
        "LocalGranuleID": geo_pin.path.name,
    }
    for attrs, expected in ((f, fire_build), (g, geo_build)):
        _require(
            all(attrs.get(k) == v for k, v in expected.items()),
            "PAIR_IDENTITY",
            f"unexpected product, build or basename in {expected['ShortName']}",
        )
    pointer = f.get("InputPointer")
    _require(isinstance(pointer, str), "PAIR_IDENTITY", "missing fire InputPointer")
    companions = [
        PurePosixPath(part.strip()).name
        for part in pointer.split(",")
        if PurePosixPath(part.strip()).name.startswith("VNP03IMG.")
    ]
    _require(
        companions == [geo_pin.path.name],
        "PAIR_IDENTITY",
        "ambiguous geolocation pointer",
    )
    day = f.get("DayNightFlag")
    _require(
        day in ("Day", "Night") and day == g.get("DayNightFlag"),
        "PAIR_IDENTITY",
        "day/night mismatch",
    )
    if profile is ViirsReaderProfile.STANDARD:
        _require(day == f.get("Day/Night/Both"), "PAIR_IDENTITY", "fire day/night label")
    try:
        start, end = (
            _utc_label(datetime.fromisoformat(f[key])) for key in ("StartTime", "EndTime")
        )
        geo_labels = tuple(
            datetime.fromisoformat(g[key]) for key in ("time_coverage_start", "time_coverage_end")
        )
        geo_times = tuple(_utc_label(label) for label in geo_labels)
        token_start = datetime.strptime(token, "A%Y%j.%H%M").replace(tzinfo=UTC)
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise ViirsReaderError("PAIR_IDENTITY", "invalid coverage labels") from exc
    _require(
        all(label.tzinfo is not None for label in geo_labels)
        and (start, end) == geo_times
        and start == token_start
        and start.date() == _CLOCK_DATE
        and end - start == timedelta(minutes=6),
        "PAIR_IDENTITY",
        "unsupported date or granule coverage mismatch",
    )
    for attrs in (f, g):
        for edge, bound in (("Beginning", start), ("Ending", end)):
            try:
                local_date = date.fromisoformat(attrs[f"Range{edge}Date"])
                local_time = time.fromisoformat(attrs[f"Range{edge}Time"])
                instant = _utc_label(datetime.combine(local_date, local_time))
            except (ValueError, TypeError, KeyError, OverflowError) as exc:
                raise ViirsReaderError("PAIR_IDENTITY", f"invalid Range{edge} label") from exc
            _require(instant == bound, "PAIR_IDENTITY", f"inconsistent Range{edge} label")
    orbit = g.get("OrbitNumber")
    _require(
        type(orbit) is int and orbit > 0 and f.get("OrbitNumber") is None,
        "PAIR_IDENTITY",
        "unexpected orbit provenance",
    )
    return day, start, end


def _value(raw: Scalar, spec: Field, guide_zero: bool = False) -> RawValue:
    reason, value = None, raw
    if spec.fill is not None and raw == spec.fill:
        reason = "NETCDF_FILL"
    elif not math.isfinite(raw):
        reason = "NONFINITE"
    elif spec.limits is not None and not spec.limits[0] <= raw <= spec.limits[1]:
        reason = "OUTSIDE_NATIVE_RANGE"
    elif spec.categories is not None and raw not in spec.categories:
        reason = "UNKNOWN_CATEGORY"
    elif guide_zero and raw == 0:
        reason = "PRODUCT_GUIDE_FILL"
    elif spec.packing is not None:
        scale, offset = spec.packing
        value = raw * scale + offset
    return RawValue(raw, value if reason is None else None, reason, spec.units)


def _scans(
    geo: Any, count: int, day: str, coverage: tuple[datetime, datetime]
) -> tuple[ScanEvidence, ...]:
    fields = _fields(geo, SCAN_FIELDS, ("number_of_scans",), (count,))
    for name, label in CLOCK_LABELS.items():
        _require(_attrs(fields[name]).get("long_name") == label, "CLOCK", name)
    arrays = {name: variable[:] for name, variable in fields.items()}
    scans = []
    previous_end = -1.0
    for index in range(count):
        raw = {name: array[index].item() for name, array in arrays.items()}
        times = tuple(raw[name] for name in CLOCK_FIELDS)
        _require(
            all(_value(t, SCAN_FIELDS["scan_start_time"]).value is not None for t in times)
            and previous_end < times[0] < times[1] < times[2],
            "CLOCK",
            str(index),
        )
        utc = tuple(_EPOCH + timedelta(seconds=t - _CLOCK_LEAPS) for t in times)
        _require(all(t.date() == _CLOCK_DATE for t in utc), "CLOCK", "outside qualified UTC date")
        _require(
            raw["sensor_mode"] == (4 if day == "Day" else 5)
            and raw["HAM_side"] in (0, 1)
            and raw["scan_quality"] != SCAN_FIELDS["scan_quality"].fill,
            "CLOCK",
            f"invalid scan mode, mirror or quality at {index}",
        )
        scans.append(ScanEvidence(index, MappingProxyType(raw), utc))
        previous_end = times[2]
    _require(
        all(coverage[0] <= scan.utc_start_mid_end[0] < coverage[1] for scan in scans),
        "CLOCK",
        "scan start outside source coverage",
    )
    _require(
        scans[-1].utc_start_mid_end[-1] <= coverage[1] + _MAX_GRANULE_SCAN_TAIL,
        "CLOCK",
        "final scan end outside qualified granule boundary",
    )
    return tuple(scans)


def _cell(
    mask: int, qa: int, geo: Mapping[str, Any], scan: ScanEvidence, row: int, sample: int
) -> ViirsNativeCell:
    bow_tie = BowTie.ORDINARY
    if mask == FireMask.BOW_TIE_DELETION:
        bow_tie = BowTie.DOWNLINK_DELETED
    elif qa & _RESIDUAL_BIT:
        bow_tie = BowTie.RESIDUAL
    values = {name: _value(var[row, sample].item(), GEO_FIELDS[name]) for name, var in geo.items()}
    return ViirsNativeCell(row, sample, FireMask(mask), qa, bow_tie, MappingProxyType(values), scan)


def _reconcile_dense(
    mask: Any, qa: Any, rows: int, locations: set[tuple[int, int]]
) -> tuple[tuple[int, ...], int]:
    import numpy as np

    counts = np.zeros(10, dtype=np.int64)
    residual_count = 0
    unmatched = set(locations)
    for start in range(0, rows, _LINES_PER_SCAN):
        chunk = mask[start : start + _LINES_PER_SCAN]
        chunk_qa = qa[start : start + _LINES_PER_SCAN]
        _require(not (chunk > 9).any(), "DENSE_MASK", "out-of-range mask class")
        counts += np.bincount(chunk.ravel(), minlength=10)
        fire_pixels = chunk >= _FIRE_CLASSES[0]
        residual = (chunk_qa & _RESIDUAL_BIT) != 0
        _require(not (residual & ~fire_pixels).any(), "QA", "residual on non-fire slot")
        residual_count += int(np.count_nonzero(residual))
        for row, col in np.argwhere(fire_pixels):
            location = (start + int(row), int(col))
            _require(location in unmatched, "SPARSE_JOIN", "dense detection without sparse record")
            unmatched.remove(location)
    _require(not unmatched, "SPARSE_JOIN", "sparse record without dense detection")
    return tuple(map(int, counts)), residual_count


def _detections(
    sparse: Mapping[str, Any],
    dense: Mapping[str, Any],
    geo: Mapping[str, Any],
    scans: tuple[ScanEvidence, ...],
    shape: tuple[int, int],
    day: str,
    fire_id: str,
    geo_id: str,
) -> tuple[tuple[ViirsNativeDetection, ...], tuple[int, ...], int]:
    arrays = {name: var[:] for name, var in sparse.items()}
    locations = list(zip(map(int, arrays["FP_line"]), map(int, arrays["FP_sample"]), strict=True))
    unique = set(locations)
    _require(len(unique) == len(locations), "SPARSE_JOIN", "repeated row/sample")
    _require(
        all(0 <= r < shape[0] and 0 <= c < shape[1] for r, c in unique),
        "SPARSE_JOIN",
        "row/sample outside native axes",
    )
    counts, residual = _reconcile_dense(dense["fire mask"], dense["algorithm QA"], shape[0], unique)
    detections = []
    for ordinal, (row, col) in enumerate(locations):
        cell = _cell(
            int(dense["fire mask"][row, col]),
            int(dense["algorithm QA"][row, col]),
            geo,
            scans[row // _LINES_PER_SCAN],
            row,
            col,
        )
        values = {
            name: _value(array[ordinal].item(), SPARSE_FIELDS[name], name in GUIDE_ZERO_FILL)
            for name, array in arrays.items()
        }
        _require(
            values["FP_confidence"].raw == cell.mask and values["FP_day"].raw == (day == "Day"),
            "SPARSE_JOIN",
            f"confidence or day flag conflict at ordinal {ordinal}",
        )
        for axis in ("latitude", "longitude"):
            _require(
                values[f"FP_{axis}"].value is not None
                and values[f"FP_{axis}"].value == cell.geolocation[axis].value,
                "SPARSE_JOIN",
                f"{axis} mismatch at ordinal {ordinal}",
            )
        for name, sparse_name in ANGLE_PAIRS.items():
            matched, reported = cell.geolocation[name].value, values[sparse_name].value
            _require(
                matched is not None and reported is not None,
                "SPARSE_JOIN",
                f"missing {name} at ordinal {ordinal}",
            )
            difference = reported - matched
            if name.endswith("azimuth"):
                difference = (difference + 180.0) % 360.0 - 180.0
            _require(
                abs(difference) <= 0.0051, "SPARSE_JOIN", f"{name} mismatch at ordinal {ordinal}"
            )
        detections.append(
            ViirsNativeDetection(fire_id, geo_id, ordinal, cell, MappingProxyType(values))
        )
    return tuple(detections), counts, residual


def inspect_viirs_pair(
    fire_asset: NativeAssetPin, geolocation_asset: NativeAssetPin, *, profile: ViirsReaderProfile
) -> ViirsPairEvidence:
    """Verify the pinned files and complete admission before returning any detection."""
    token = _pair_token(fire_asset, geolocation_asset, profile)
    with _open(fire_asset) as fire, _open(geolocation_asset) as geo:
        day, start, end = _source_labels(fire, geo, fire_asset, geolocation_asset, token, profile)
        geo_group = geo.groups.get("geolocation_data")
        scan_group = geo.groups.get("scan_line_attributes")
        _require(
            not fire.groups and geo_group is not None and scan_group is not None,
            "SCHEMA",
            "incorrect required groups",
        )
        _require(
            set(fire.variables) == DENSE_FIELDS.keys() | SPARSE_FIELDS.keys(),
            "SCHEMA",
            "unexpected fire variable inventory",
        )
        dims = geo.dimensions
        _require(
            all(
                name in dims and not dims[name].isunlimited()
                for name in (*_AXES, "number_of_scans")
            ),
            "SCHEMA",
            "geolocation axes",
        )
        shape = tuple(len(dims[name]) for name in _AXES)
        count = len(dims["number_of_scans"])
        allowed_scans = (202, 203) if profile is ViirsReaderProfile.STANDARD else (1, 2)
        _require(
            count in allowed_scans and shape == (count * _LINES_PER_SCAN, _SAMPLES),
            "SCHEMA",
            "line/sample/scan cardinality",
        )
        geo_fields = _fields(geo_group, GEO_FIELDS, _AXES, shape)
        scans = _scans(scan_group, count, day, (start, end))
        mask = fire.variables.get("fire mask")
        line = fire.variables.get("FP_line")
        sparse_count = _attrs(fire).get("FirePix")
        _require(
            type(sparse_count) is int and 0 < sparse_count <= shape[0] * shape[1],
            "SCHEMA",
            "unqualified FirePix representation",
        )
        _require(
            mask is not None
            and line is not None
            and len(set(mask.dimensions)) == 2
            and len(line.dimensions) == 1
            and line.dimensions[0] not in mask.dimensions,
            "SCHEMA",
            "missing or incompatible fire axes",
        )
        dense = _fields(fire, DENSE_FIELDS, mask.dimensions, shape)
        sparse = _fields(fire, SPARSE_FIELDS, line.dimensions, (sparse_count,))
        rows, counts, residual = _detections(
            sparse,
            dense,
            geo_fields,
            scans,
            shape,
            day,
            fire_asset.asset_id,
            geolocation_asset.asset_id,
        )
        fire_metadata, geo_metadata = _metadata(fire), _metadata(geo)
    return ViirsPairEvidence(
        profile,
        fire_asset,
        geolocation_asset,
        token,
        day,
        (start, end),
        shape,
        fire_metadata,
        geo_metadata,
        scans,
        counts,
        residual,
        0 if profile is ViirsReaderProfile.STANDARD else None,
        rows,
    )


def iter_viirs_detections(pair: ViirsPairEvidence) -> Iterator[ViirsNativeDetection]:
    """Iterate the immutable sparse snapshot in the native zero-based ordinal order."""
    return iter(pair._detections)


def read_viirs_native_cell(pair: ViirsPairEvidence, *, row: int, sample: int) -> ViirsNativeCell:
    """Read one native lattice slot with matching scan evidence and rechecked byte pins."""
    _require(
        type(row) is int
        and type(sample) is int
        and 0 <= row < pair.shape[0]
        and 0 <= sample < pair.shape[1],
        "CELL_INDEX",
        "expected zero-based native row/sample",
    )
    _pair_token(pair.fire_asset, pair.geolocation_asset, pair.profile)
    with _open(pair.fire_asset) as fire, _open(pair.geolocation_asset) as geo:
        fields = geo.groups["geolocation_data"].variables
        cell = _cell(
            int(fire.variables["fire mask"][row, sample]),
            int(fire.variables["algorithm QA"][row, sample]),
            {name: fields[name] for name in GEO_FIELDS},
            pair.scans[row // _LINES_PER_SCAN],
            row,
            sample,
        )
    return cell
