"""Opt-in Terra/Aqua Standard Processing MODIS Collection 6.1 native reader."""

import hashlib
import json
import os
import re
import stat
import struct
import sys
from array import array
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from pathlib import Path, PurePosixPath

from ...errors import require
from ...identity import canonical_bytes, record_id
from ...parsing import parse_json
from ...provenance import verify_bytes
from ...timestamps import parse_utc
from .hdf4 import HDF4_ARCHIVE_SHA256, HDF4_VERSION, SDS, Hdf4, SDFile
from .semantics import ScanClock, decode_clock, decode_packed, decode_qa, scan_support

_SHAPE = (2030, 1354)
_LINES = 10
_SCANS = _SHAPE[0] // _LINES
_NAME = re.compile(r"((?:MOD|MYD)(?:14|03))\.(A[0-9]{7}\.[0-9]{4})\.061\.([0-9]{13})\.hdf")
_SHA = re.compile(r"[0-9a-f]{64}")
_PROCESS_VERSION = re.compile(r"[0-9]+[.][0-9]+[.][0-9]+")
_PROFILE_BYTES = Path(__file__).with_name("c61_sds.json").read_bytes()
_PROFILE = parse_json(_PROFILE_BYTES)
_PROFILE_SHA256 = hashlib.sha256(_PROFILE_BYTES).hexdigest()
PROFILE_ID = "modis-c61-standard-native-v1"
_EXCLUSIONS = (
    "REPRESENTATIVE_PIXEL_TIME_UNAVAILABLE",
    "FOOTPRINT_UNAVAILABLE",
    "OBSERVATION_OPPORTUNITY_UNQUALIFIED",
    "PHYSICAL_FRP_AND_TEMPERATURE_UNQUALIFIED",
)


@dataclass(frozen=True, slots=True)
class VerifiedModisPair:
    """Select a pair by original fire name and require the exact manifest digest.

    Explicit path overrides allow the same manifest to be used on a qualified Linux host.
    """

    manifest: Path
    manifest_sha256: str
    fire_name: str
    hdf4_lib_dir: Path
    fire_path: Path | None = None
    geolocation_path: Path | None = None


@dataclass(frozen=True, slots=True)
class Asset:
    path: Path
    name: str
    sha256: str
    size: int
    manifest_row: dict

    @property
    def asset_id(self) -> str:
        return f"asset:{self.sha256}"


@dataclass(frozen=True, slots=True)
class ModisScan:
    scan_index: int
    line_start: int
    native_scan_number: int
    frames: int
    status: str
    sample_support: str
    missing_frame_count: int | None
    start_clock: ScanClock
    centre_clock: ScanClock
    start_relative_to_granule: str
    fire_raw: dict[str, array]
    geolocation_raw: dict[str, array]
    geolocation_header: dict[str, SDS]
    provenance: dict

    def geolocation_value(self, name: str, detector_row: int, sample: int) -> dict:
        """Decode a native packed field. Use centre() for joint geolocation validity."""
        sds = self.geolocation_header[name]
        require(
            len(sds.shape) == 2 and sds.shape == _SHAPE,
            "SDS_SELECTION",
            "Requested SDS does not have a pixel axis.",
            name,
        )
        raw = self.geolocation_raw[name][_pixel_offset(detector_row, sample)]
        value, status = decode_packed(raw, sds.attributes)
        return {"raw": raw, "value": value, "status": status, "units": _units(sds)}

    def centre(self, detector_row: int, sample: int) -> dict:
        latitude = self.geolocation_value("Latitude", detector_row, sample)
        longitude = self.geolocation_value("Longitude", detector_row, sample)
        flags = self.geolocation_raw["gflags"][_pixel_offset(detector_row, sample)]
        coordinate_states = {latitude["status"], longitude["status"]}
        if self.sample_support == "INVALID":
            status = "INVALID"
        elif self.sample_support == "UNAVAILABLE":
            status = "UNAVAILABLE"
        elif flags & 0xC0 or "INVALID" in coordinate_states:
            status = "INVALID"
        elif "UNAVAILABLE" in coordinate_states:
            status = "UNAVAILABLE"
        else:
            status = "AVAILABLE"
        return {
            "crs": "OGC:CRS84",
            "lon_lat": (longitude["value"], latitude["value"]) if status == "AVAILABLE" else None,
            "latitude": latitude,
            "longitude": longitude,
            "gflags_raw": flags,
            "status": status,
            "footprint": None,
        }

    def fire_qa(self, detector_row: int, sample: int) -> dict:
        offset = _pixel_offset(detector_row, sample)
        return decode_qa(self.fire_raw["fire mask"][offset], self.fire_raw["algorithm QA"][offset])


def _pixel_offset(detector_row: int, sample: int) -> int:
    require(
        type(detector_row) is int
        and type(sample) is int
        and 0 <= detector_row < _LINES
        and 0 <= sample < _SHAPE[1],
        "SDS_SELECTION",
        "Selection is outside the scan's zero-based line or sample bounds.",
    )
    return detector_row * _SHAPE[1] + sample


def _units(sds: SDS):
    return sds.attributes.get("units", (None, None))[1]


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    require(len(result) == len(pairs), "MODIS_PAIR_MANIFEST", "Duplicate manifest key.")
    return result


def _invalid_constant(value: str):
    require(False, "MODIS_PAIR_MANIFEST", "Non-finite JSON constants are invalid in the manifest.")


def _resolve_assets(spec: VerifiedModisPair) -> tuple[Asset, Asset]:
    require(
        _SHA.fullmatch(spec.manifest_sha256) is not None,
        "INVALID_DIGEST",
        "Invalid manifest SHA-256.",
    )
    data = spec.manifest.read_bytes()
    verify_bytes(data, spec.manifest_sha256)
    # Intake stat attestations contain exact nanosecond integers, outside the
    # common-observation JSON subset. Preserve them while reading the manifest.
    manifest = json.loads(data, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
    require(
        isinstance(manifest, dict) and manifest.get("processing_mode") == "STANDARD",
        "MODIS_PROCESSING_MODE",
        "The trusted manifest must identify Standard Processing.",
    )
    files, pairs = manifest.get("files"), manifest.get("companion_pairs")
    require(
        isinstance(files, list) and isinstance(pairs, list),
        "MODIS_PAIR_MANIFEST",
        "The trusted manifest lacks a file or companion table.",
    )
    links = [row for row in pairs if row.get("fire_filename") == spec.fire_name]
    require(
        len(links) == 1 and links[0].get("complete_pair") is True,
        "MODIS_PAIR_MANIFEST",
        "Expected one complete manifest pair for the requested fire granule.",
    )
    link = links[0]
    assets = []
    for role, override in (("fire", spec.fire_path), ("geolocation", spec.geolocation_path)):
        name = link.get(f"{role}_filename")
        require(
            isinstance(name, str) and _NAME.fullmatch(name) is not None,
            "MODIS_PRODUCT_SCOPE",
            "Expected an exact MODIS C6.1 filename.",
            role,
        )
        rows = [
            row for row in files if row.get("frozen_inventory_row", {}).get("file_name") == name
        ]
        require(len(rows) == 1, "MODIS_PAIR_MANIFEST", "Missing or ambiguous asset record.", role)
        row = rows[0]
        sha, size = row.get("sha256"), row.get("actual_bytes")
        require(
            isinstance(sha, str)
            and _SHA.fullmatch(sha) is not None
            and sha == link.get(f"{role}_sha256")
            and type(size) is int
            and size > 0,
            "MODIS_PAIR_MANIFEST",
            "Invalid or mismatching manifest asset digest or size.",
            role,
        )
        path = override if override is not None else Path(row["installed_path"])
        require(
            path.name == name,
            "MODIS_ASSET_NAME",
            "Path must preserve the exact native filename.",
            role,
        )
        assets.append(Asset(path, name, sha, size, row))
    return assets[0], assets[1]


@contextmanager
def _verified_file(asset: Asset) -> Iterator[int]:
    fd = os.open(asset.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        initial = os.fstat(fd)
        require(
            stat.S_ISREG(initial.st_mode) and initial.st_size == asset.size,
            "SIZE_MISMATCH",
            "Native file type or size does not match the manifest.",
            asset.name,
        )
        with os.fdopen(os.dup(fd), "rb") as stream:
            require(
                stream.read(4) == b"\x0e\x03\x13\x01",
                "HDF4_FORMAT",
                "Native input must have the HDF4 signature.",
                asset.name,
            )
            stream.seek(0)
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        require(
            digest == asset.sha256,
            "CHECKSUM_MISMATCH",
            "Native file digest does not match the manifest.",
            asset.name,
        )
        try:
            yield fd
        finally:
            after = os.fstat(fd)
            require(
                (initial.st_size, initial.st_mtime_ns, initial.st_ctime_ns)
                == (after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                "MODIS_ASSET_CHANGED",
                "Verified native file changed while the handle was open.",
                asset.name,
            )
    finally:
        os.close(fd)


# The sealed MODIS CoreMetadata.0 uses groups, objects, scalars and flat sequences.
# Match complete statements from left to right so whitespace is never a delimiter
# inside quoted strings, and physical lines do not determine assignment boundaries.
_ODL_STRING = r'"[^"\x00]*"'
_ODL_SCALAR = rf"(?:{_ODL_STRING}|[A-Za-z0-9_.:+-]+)"
_ODL_SEQUENCE = rf"\(\s*{_ODL_SCALAR}(?:\s*,\s*{_ODL_SCALAR})*\s*\)"
_ODL_ASSIGNMENT = re.compile(
    rf"\s*([A-Za-z][A-Za-z0-9_]*)\s*=\s*({_ODL_SEQUENCE}|{_ODL_SCALAR})", re.ASCII
)
_ODL_END = re.compile(r"\s*END\s*", re.ASCII | re.IGNORECASE)
_ODL_SYMBOL = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_ODL_POINTERS = re.compile(rf"\(\s*{_ODL_STRING}(?:\s*,\s*{_ODL_STRING})*\s*\)", re.ASCII)


def _odl_objects(text: str, names: set[str]) -> dict[str, dict[str, str]]:
    """Validate the bounded native grammar and collect the requested leaf objects."""
    code = "MODIS_PRODUCER_METADATA"
    # Use the SD attribute reader's existing eight-MiB limit.
    require(
        isinstance(text, str) and len(text) <= 8 * 1024 * 1024,
        code,
        "Invalid native ODL text or size.",
    )
    stack: list[tuple[str, str, dict[str, str] | None]] = []
    objects: dict[str, dict[str, str]] = {}
    offset = 0
    while not _ODL_END.fullmatch(text, offset):
        statement = _ODL_ASSIGNMENT.match(text, offset)
        require(
            statement is not None, code, "Malformed or unsupported native ODL statement.", offset
        )
        key, value = statement.groups()
        key = key.upper()
        if key in ("BEGIN_OBJECT", "BEGIN_GROUP"):
            key = key.removeprefix("BEGIN_")
        offset = statement.end()
        if key in ("OBJECT", "GROUP"):
            require(
                _ODL_SYMBOL.fullmatch(value) is not None, code, "Invalid native ODL block name."
            )
            require(
                not stack or stack[-1][2] is None,
                code,
                "A producer value object cannot contain another object or group.",
            )
            value = value.upper()
            fields = None
            if key == "OBJECT" and value in names:
                require(value not in objects, code, "Ambiguous native ODL object.", value)
                fields = {}
                objects[value] = fields
            stack.append((key, value, fields))
        elif key in ("END_OBJECT", "END_GROUP"):
            require(
                bool(stack) and (key[4:], value.upper()) == stack[-1][:2],
                code,
                "Mismatched native ODL block boundary.",
                value,
            )
            stack.pop()
        elif stack and stack[-1][2] is not None:
            fields = stack[-1][2]
            require(key not in fields, code, "Repeated native ODL assignment.", stack[-1][1])
            fields[key] = value
    require(not stack, code, "Unclosed native ODL block.")
    return objects


def _odl(objects: dict[str, dict[str, str]], key: str, *, quoted_scalar: bool = False) -> str:
    fields = objects.get(key, {})
    raw = fields.get("VALUE", "")
    require(
        bool(raw) and not raw.startswith("("),
        "MODIS_PRODUCER_METADATA",
        "Expected one native ODL scalar.",
        key,
    )
    quoted = raw.startswith('"')
    require(
        (not quoted_scalar or quoted) and fields.get("NUM_VAL", "1") == "1",
        "MODIS_PRODUCER_METADATA",
        "Invalid native ODL scalar cardinality or type.",
        key,
    )
    return raw[1:-1] if quoted else raw


def _odl_input_pointers(objects: dict[str, dict[str, str]]) -> list[str]:
    value = objects.get("INPUTPOINTER", {}).get("VALUE", "")
    require(
        _ODL_POINTERS.fullmatch(value) is not None,
        "MODIS_PRODUCER_METADATA",
        "Expected a complete native input pointer sequence.",
        "INPUTPOINTER",
    )
    pointers = [item[1:-1] for item in re.findall(_ODL_STRING, value)]
    require(all(pointers), "MODIS_PRODUCER_METADATA", "Empty native input pointer.", "INPUTPOINTER")
    return pointers


def _global_value(attrs: dict, name: str, code: int):
    item = attrs.get(name)
    require(
        item is not None and item[0] == code,
        "MODIS_PRODUCER_METADATA",
        "The native global attribute is missing or has a different type.",
        name,
    )
    return item[1]


def _producer(asset: Asset, attrs: dict) -> dict:
    text = _global_value(attrs, "CoreMetadata.0", 4)
    scalar_keys = {
        "native_granule_id": "LOCALGRANULEID",
        "short_name": "SHORTNAME",
        "collection": "VERSIONID",
        "platform": "ASSOCIATEDPLATFORMSHORTNAME",
        "instrument": "ASSOCIATEDINSTRUMENTSHORTNAME",
        "orbit": "ORBITNUMBER",
        "day_night": "DAYNIGHTFLAG",
        "pge_version": "PGEVERSION",
        "native_production_datetime": "PRODUCTIONDATETIME",
    }
    objects = _odl_objects(
        text,
        set(scalar_keys.values())
        | {
            "RANGEBEGINNINGDATE",
            "RANGEBEGINNINGTIME",
            "RANGEENDINGDATE",
            "RANGEENDINGTIME",
            "LOCALVERSIONID",
            "INPUTPOINTER",
        },
    )
    fields = {name: _odl(objects, key) for name, key in scalar_keys.items()}
    for bound, label in (("start_utc", "BEGINNING"), ("end_utc", "ENDING")):
        fields[bound] = (
            _odl(objects, f"RANGE{label}DATE") + "T" + _odl(objects, f"RANGE{label}TIME") + "Z"
        )
    expected = asset.manifest_row["native_header"]

    require(
        all(expected[key] == value for key, value in fields.items())
        and fields["native_granule_id"] == asset.name,
        "MODIS_PRODUCER_METADATA",
        "Native producer metadata does not match the verified manifest.",
        asset.name,
    )
    match = _NAME.fullmatch(asset.name)
    require(
        match is not None
        and fields["short_name"] == match[1]
        and fields["collection"] == "61"
        and fields["instrument"] == "MODIS",
        "MODIS_PRODUCT_SCOPE",
        "The native file is outside the reviewed MODIS C6.1 product scope.",
        asset.name,
    )
    fields["archive_revision"] = match[3]
    fields["archive_collection"] = "061"
    version_source = (
        "CoreMetadata.0:LOCALVERSIONID" if match[1].endswith("03") else "ProcessVersionNumber"
    )
    native_version = (
        _odl(objects, "LOCALVERSIONID", quoted_scalar=True)
        if match[1].endswith("03")
        else _global_value(attrs, "ProcessVersionNumber", 4)
    )
    require(
        isinstance(native_version, str) and _PROCESS_VERSION.fullmatch(native_version) is not None,
        "MODIS_PRODUCER_METADATA",
        "Malformed native processing version.",
        asset.name,
        version_source,
    )
    require(
        native_version == expected.get("process_version"),
        "MODIS_PRODUCER_METADATA",
        "Native processing version differs from the verified manifest.",
        asset.name,
        version_source,
    )
    if version_source == "ProcessVersionNumber" and "LOCALVERSIONID" in objects:
        require(
            _odl(objects, "LOCALVERSIONID", quoted_scalar=True) == native_version,
            "MODIS_PRODUCER_METADATA",
            "Native fire processing version sources disagree.",
            asset.name,
        )
    fields["process_version"] = native_version
    fields["process_version_source"] = version_source
    fields["native_input_pointers"] = _odl_input_pointers(objects)
    return fields


def _validate_pair(fire: Asset, geo: Asset, fg: dict, gg: dict) -> tuple[dict, dict]:
    f, g = _producer(fire, fg), _producer(geo, gg)
    require(
        (f["platform"], f["short_name"], g["short_name"])
        in {("Terra", "MOD14", "MOD03"), ("Aqua", "MYD14", "MYD03")}
        and all(f[k] == g[k] for k in ("platform", "orbit", "start_utc", "end_utc", "day_night")),
        "MODIS_PAIR_IDENTITY",
        "Granules differ in platform, orbit, day/night, interval or product pairing.",
    )
    named = [
        name
        for name in f["native_input_pointers"]
        if re.match(r"(?:MOD|MYD)03(?:[._]|$)", PurePosixPath(name).name, re.IGNORECASE)
    ]
    require(
        named == [geo.name]
        and PurePosixPath(_global_value(fg, "MOD03 input file", 4)).name == geo.name,
        "PAIR_PRODUCER_IDENTITY_MISMATCH",
        "The geolocation filename differs from the exact producer input.",
    )
    require(
        parse_utc(f["start_utc"]) < parse_utc(f["end_utc"]),
        "MODIS_PAIR_IDENTITY",
        "The native granule bounds are not ordered.",
    )
    return f, g


def _validate_sds(name: str, sds: SDS, rule: dict, fire_count: int) -> None:
    require(sds.type_code == rule["type_code"], "SDS_TYPE_MISMATCH", "Wrong SDS type.", name)
    require(sds.axes == tuple(rule["axes"]), "SDS_AXIS_MISMATCH", "Wrong SDS axes.", name)
    shape = tuple(fire_count if n == "fire_count" else n for n in rule["shape"])
    require(sds.shape == shape, "SDS_SHAPE_MISMATCH", "Wrong SDS dimensions.", name)
    for key in ("units", "scale_factor", "add_offset", "_FillValue", "valid_range"):
        actual = list(sds.attributes[key]) if key in sds.attributes else None
        require(
            actual == rule["encoding"].get(key),
            "SDS_SCALE_MISMATCH"
            if key in {"scale_factor", "add_offset"}
            else "SDS_ENCODING_MISMATCH",
            "SDS encoding attribute differs from the reviewed profile.",
            name,
            key,
        )


def _header(file: SDFile, role: str, count: int) -> dict[str, SDS]:
    result = {}
    for name, rule in _PROFILE[role].items():
        sds = file.describe(name)
        _validate_sds(name, sds, rule, count)
        result[name] = sds
    return result


def _all(file: SDFile, header: dict[str, SDS], name: str) -> array:
    sds = header[name]
    return file.read(name, sds, (0,) * len(sds.shape), sds.shape)


def _slice(file: SDFile, name: str, sds: SDS, scan: int, *, pixel_grid: bool) -> array:
    count = _LINES if pixel_grid else 1
    return file.read(
        name,
        sds,
        (scan * count,) + (0,) * (len(sds.shape) - 1),
        (count,) + sds.shape[1:],
    )


class ModisSwath:
    """Read a verified pair within the lifetime of its read-only context."""

    def __init__(
        self, fire: SDFile, geo: SDFile, fire_asset: Asset, geo_asset: Asset, manifest_sha: str
    ):
        self._files = {"fire": fire, "geolocation": geo}
        fg, gg = fire.globals(), geo.globals()
        f, g = _validate_pair(fire_asset, geo_asset, fg, gg)
        counts = _global_value(fg, "FirePix", 24)
        require(
            len(counts) == 1 and 0 <= counts[0] <= _SHAPE[0] * _SHAPE[1],
            "INVALID_FIREPIX",
            "FirePix must be an in-range scalar count.",
        )
        self._header = {role: _header(file, role, counts[0]) for role, file in self._files.items()}
        self._sparse = {
            name: _all(fire, self._header["fire"], name)
            for name in self._header["fire"]
            if name.startswith("FP_")
        }
        self._closed = False
        self._granule_start = parse_utc(f["start_utc"])
        self._granule_end = parse_utc(f["end_utc"])
        legend = self._header["fire"]["fire mask"].attributes
        self._metadata = {
            "profile_id": PROFILE_ID,
            "profile_sha256": _PROFILE_SHA256,
            "manifest_sha256": manifest_sha,
            "hdf4_version": HDF4_VERSION,
            "hdf4_archive_sha256": HDF4_ARCHIVE_SHA256,
            "qa_scheme": "modis-c61-algorithm-qa",
            "processing_mode": "STANDARD",
            "shape": _SHAPE,
            "scan_count": _SCANS,
            "fire_count": counts[0],
            "mask_legend": legend.get("legend", (None, None))[1],
            "class_2_interpretation": "UNPROCESSED_OTHER_REASON",
            "class_2_legend_discrepancy": "2 not processed (obsolete)"
            in (legend.get("legend", (None, ""))[1]),
            "exclusions": _EXCLUSIONS,
            "fire": self._asset_info(fire_asset, f),
            "geolocation": self._asset_info(geo_asset, g),
        }
        identity = {
            k: self._metadata[k]
            for k in ("profile_id", "profile_sha256", "manifest_sha256", "hdf4_archive_sha256")
        }
        identity.update(fire=fire_asset.asset_id, geolocation=geo_asset.asset_id)
        self._recipe_sha = hashlib.sha256(canonical_bytes(identity)).hexdigest()
        self._metadata["recipe_sha256"] = self._recipe_sha
        self._check_scans()
        self._reconcile()
        missing = _global_value(fg, "MissingPix", 24)
        require(
            missing == [self._metadata["class_0_count"]],
            "MISSINGPIX_MASK_MISMATCH",
            "MissingPix differs from the count of class-0 cells.",
        )

    @property
    def metadata(self) -> dict:
        """Return a detached snapshot of the reviewed profile and pair provenance."""
        return deepcopy(self._metadata)

    @property
    def field_descriptors(self) -> dict[str, dict[str, SDS]]:
        return deepcopy(self._header)

    @staticmethod
    def _asset_info(asset: Asset, producer: dict) -> dict:
        return {
            "asset_id": asset.asset_id,
            "filename": asset.name,
            "sha256": asset.sha256,
            "bytes": asset.size,
            "producer": producer,
            "manifest_process_version": asset.manifest_row["native_header"]["process_version"],
            "process_version_verification": "VERIFIED_AGREEMENT",
            "provider_lineage": asset.manifest_row["provider_lineage"],
        }

    def _check_scans(self) -> None:
        geo = self._files["geolocation"]
        header = self._header["geolocation"]
        numbers = _all(geo, header, "Scan number")
        starts = _all(geo, header, "EV start time")
        require(
            all(num in (0, index + 1) for index, num in enumerate(numbers)),
            "SCAN_NUMBER_MISMATCH",
            "Native scan numbers differ from the physical file scan slots.",
        )
        frames = _all(geo, header, "EV frames")
        l1_quality = _all(geo, header, "L1 scan quality")
        supported_starts = []
        for index, (number, start, count) in enumerate(zip(numbers, starts, frames, strict=True)):
            _, support, _ = scan_support(count, _SHAPE[1], number, l1_quality[4 * index])
            supported_starts.append(
                start
                if support == "UNRESOLVED" and decode_clock(start).civil_utc is not None
                else None
            )
        times = [start for start in supported_starts if start is not None]
        require(
            all(a < b for a, b in zip(times, times[1:], strict=False)),
            "SCAN_CLOCK_ORDER",
            "Available native scan starts must increase in file order.",
        )
        self._supported_starts = tuple(supported_starts)

    def _reconcile(self) -> None:
        locators = {}
        for ordinal, (line, sample) in enumerate(
            zip(self._sparse["FP_line"], self._sparse["FP_sample"], strict=True)
        ):
            require(
                0 <= line < _SHAPE[0] and 0 <= sample < _SHAPE[1],
                "INVALID_SPARSE_LOCATOR",
                "A sparse native locator is out of the zero-based swath bounds.",
                ordinal,
            )
            require(
                (line, sample) not in locators,
                "DUPLICATE_SPARSE_LOCATOR",
                "The same native locator occurs more than once.",
                ordinal,
            )
            locators[line, sample] = ordinal

        fire, geo = self._files["fire"], self._files["geolocation"]
        mask_header = self._header["fire"]["fire mask"]
        missing = detections = 0
        for scan in range(_SCANS):
            start = scan * _LINES
            mask = _slice(fire, "fire mask", mask_header, scan, pixel_grid=True)
            require(max(mask) <= 9, "INVALID_MASK_CODE", "Unexpected native mask class.", scan)
            missing += mask.count(0)
            coordinates = None
            for index, value in enumerate(mask):
                if value < 7:
                    continue
                row, sample = divmod(index, _SHAPE[1])
                ordinal = locators.get((start + row, sample))
                require(
                    ordinal is not None,
                    "SPARSE_MASK_SET_MISMATCH",
                    "A dense fire location lacks a matching sparse record.",
                    scan,
                )
                if coordinates is None:
                    coordinates = {
                        axis: _slice(
                            geo, axis, self._header["geolocation"][axis], scan, pixel_grid=True
                        )
                        for axis in ("Latitude", "Longitude")
                    }
                for axis, group in coordinates.items():
                    require(
                        struct.pack(">f", group[index])
                        == struct.pack(">f", self._sparse[f"FP_{axis.lower()}"][ordinal]),
                        "SPARSE_GEOLOCATION_MISMATCH",
                        "Sparse and producer-matched geolocation centres disagree.",
                        ordinal,
                    )
                confidence = self._sparse["FP_confidence"][ordinal]
                expected = 7 + (confidence >= 30) + (confidence >= 80)
                require(
                    confidence <= 100 and value == expected,
                    "SPARSE_CONFIDENCE_MISMATCH",
                    "Sparse confidence disagrees with the fire mask.",
                    ordinal,
                )
                detections += 1
        require(
            detections == len(locators),
            "SPARSE_MASK_SET_MISMATCH",
            "A sparse native locator lacks a matching dense fire classification.",
        )
        self._metadata["class_0_count"] = missing

    def _provenance(self, scan: int, **locator: int) -> dict:
        return {
            "recipe_sha256": self._recipe_sha,
            "fire_asset_id": self._metadata["fire"]["asset_id"],
            "geolocation_asset_id": self._metadata["geolocation"]["asset_id"],
            "scan_index": scan,
            **locator,
        }

    def _source_record(self, role: str, field: str, line: int, sample: int) -> dict:
        asset = self._metadata[role]
        locator = {
            "kind": "PIXEL",
            "granule_id": asset["filename"],
            "dataset_path": field,
            "row": line,
            "column": sample,
        }
        return {
            "record_id": record_id(asset["asset_id"], locator, "record"),
            "asset_id": asset["asset_id"],
            "locator": locator,
            "member_key": "record",
        }

    def _require_open(self) -> None:
        require(not self._closed, "MODIS_HANDLE_CLOSED", "The MODIS read context is closed.")

    def read_scan(self, scan_index: int, /) -> ModisScan:
        self._require_open()
        require(
            type(scan_index) is int and 0 <= scan_index < _SCANS,
            "SCAN_INDEX_OUT_OF_RANGE",
            "Expected an in-range zero-based scan index.",
        )
        fire = {
            name: _slice(
                self._files["fire"], name, self._header["fire"][name], scan_index, pixel_grid=True
            )
            for name in ("fire mask", "algorithm QA")
        }
        geo_header = self._header["geolocation"]
        geo = {
            name: _slice(
                self._files["geolocation"], name, sds, scan_index, pixel_grid=sds.shape == _SHAPE
            )
            for name, sds in geo_header.items()
        }
        frames = geo["EV frames"][0]
        status, support, deficit = scan_support(
            frames, _SHAPE[1], geo["Scan number"][0], geo["L1 scan quality"][0]
        )
        start_raw, centre_raw = geo["EV start time"][0], geo["EV center time"][0]
        if support in {"INVALID", "UNAVAILABLE"}:
            start = ScanClock(start_raw, None, None, support)
            centre = ScanClock(centre_raw, None, None, support)
        else:
            start = decode_clock(start_raw)
            centre = decode_clock(centre_raw)
            next_start = self._supported_starts[scan_index + 1] if scan_index + 1 < _SCANS else None
            # Compare raw TAI93, including UTC leap seconds, before using either label.
            # A centre is in the same scan and precedes a known start of the next scan.
            if centre.civil_utc is not None and (
                (start.civil_utc is not None and centre_raw < start_raw)
                or (next_start is not None and centre_raw >= next_start)
            ):
                centre = ScanClock(centre_raw, None, None, "INVALID")
        relative = "UNAVAILABLE"
        if start.utc is not None:
            stamp = datetime.fromisoformat(start.utc)
            relative = (
                "BEFORE_NOMINAL_START"
                if stamp < self._granule_start
                else "AT_OR_AFTER_NOMINAL_END"
                if stamp >= self._granule_end
                else "WITHIN_GRANULE"
            )
        return ModisScan(
            scan_index,
            scan_index * _LINES,
            geo["Scan number"][0],
            frames,
            status,
            support,
            deficit,
            start,
            centre,
            relative,
            fire,
            geo,
            deepcopy(geo_header),
            self._provenance(scan_index),
        )

    def iter_fire_pixels(self) -> Iterator[dict]:
        """Yield original sparse order with source locators, raw evidence and native values."""
        self._require_open()
        scan = None
        for ordinal, (line, sample) in enumerate(
            zip(self._sparse["FP_line"], self._sparse["FP_sample"], strict=True)
        ):
            self._require_open()
            scan_index, detector_row = divmod(line, _LINES)
            if scan is None or scan.scan_index != scan_index:
                scan = self.read_scan(scan_index)
            fields = {}
            for name, array_values in self._sparse.items():
                raw = array_values[ordinal]
                sds = self._header["fire"][name]
                value, status = decode_packed(raw, sds.attributes)
                if isfinite(raw) and (
                    (name in {"FP_R2", "FP_MeanR2", "FP_MAD_R2"} and raw < 0)
                    or (name == "FP_power" and raw <= 0)
                ):
                    value, status = None, "UNQUALIFIED"
                fields[name] = {"raw": raw, "value": value, "units": _units(sds), "status": status}
            yield {
                "provenance": self._provenance(
                    scan_index, sparse_ordinal=ordinal, line=line, sample=sample
                ),
                "mask": scan.fire_raw["fire mask"][_pixel_offset(detector_row, sample)],
                "qa": scan.fire_qa(detector_row, sample),
                "source_records": {
                    "fire": self._source_record("fire", "fire mask", line, sample),
                    "latitude": self._source_record("geolocation", "Latitude", line, sample),
                    "longitude": self._source_record("geolocation", "Longitude", line, sample),
                },
                "centre": scan.centre(detector_row, sample),
                "scan_start": scan.start_clock,
                "scan_support": scan.sample_support,
                "pixel_time": None,
                "qualified_frp": None,
                "observation_opportunity": None,
                "native_fields": fields,
            }

    def payload_sha256(self, role: str, name: str) -> str:
        """Hash the full typed native SDS in big-endian order for opt-in audit replay."""
        self._require_open()
        require(
            role in self._header and name in self._header[role],
            "SDS_MISSING",
            "Unqualified SDS.",
            name,
        )
        sds = self._header[role][name]
        file = self._files[role]
        digest = hashlib.sha256()
        if sds.shape == _SHAPE:
            blocks = (_slice(file, name, sds, scan, pixel_grid=True) for scan in range(_SCANS))
        else:
            blocks = (_all(file, self._header[role], name),)
        for block in blocks:
            if sys.byteorder == "little" and block.itemsize > 1:
                block.byteswap()
            digest.update(block.tobytes())
        return digest.hexdigest()


@contextmanager
def open_c61_pair(spec: VerifiedModisPair, /) -> Iterator[ModisSwath]:
    """Open explicitly supplied local C6.1 assets using the pinned Linux HDF4 build."""
    fire, geo = _resolve_assets(spec)
    with ExitStack() as stack:
        fire_fd = stack.enter_context(_verified_file(fire))
        geo_fd = stack.enter_context(_verified_file(geo))
        backend = Hdf4(spec.hdf4_lib_dir)
        fire_source = stack.enter_context(backend.open_verified_fd(fire_fd))
        geo_source = stack.enter_context(backend.open_verified_fd(geo_fd))
        swath = ModisSwath(fire_source, geo_source, fire, geo, spec.manifest_sha256)
        try:
            yield swath
        finally:
            swath._closed = True
