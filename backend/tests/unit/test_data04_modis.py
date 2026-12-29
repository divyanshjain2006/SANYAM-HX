"""Synthetic DATA-04 acceptance regressions. No native libraries or files."""

import hashlib
import json
from array import array
from contextlib import contextmanager
from dataclasses import replace
from math import inf, isnan, nan, nextafter
from pathlib import Path

import pytest

from scientific_core.errors import ScientificError
from scientific_core.ingestion import modis
from scientific_core.ingestion.modis import (
    _PROFILE,
    Asset,
    ModisSwath,
    VerifiedModisPair,
    _resolve_assets,
    _validate_sds,
    _verified_file,
    open_c61_pair,
)
from scientific_core.ingestion.modis.hdf4 import TYPE_CODES, SDS
from scientific_core.ingestion.modis.semantics import decode_clock, decode_packed, decode_qa


class SyntheticSource:
    """Small, deterministic outputs behind the native SD access protocol."""

    def __init__(self, role: str, metadata: dict, *, missing_fire=False, wrong_geo=False):
        self.rules = _PROFILE[role]
        self.metadata = metadata
        self.earth_frames = {17: 0, 18: 1340}
        self.points = [] if missing_fire else [(12, 30)]
        self.wrong_geo = wrong_geo

    def globals(self):
        return self.metadata

    def describe(self, name):
        spec = self.rules[name]
        dims = tuple(len(self.points) if n == "fire_count" else n for n in spec["shape"])
        return SDS(
            spec["type_code"],
            dims,
            tuple(spec["axes"]),
            {key: tuple(value) for key, value in spec["encoding"].items()},
            1,
        )

    def read(self, name, sds, start, shape):
        values = array(TYPE_CODES[sds.type_code], [0])
        if name == "fire mask":
            values *= shape[0] * shape[1]
            for line, sample in self.points:
                if start[0] <= line < start[0] + shape[0]:
                    values[(line - start[0]) * shape[1] + sample] = 8
            if start[0] == 10 and not self.points:
                # Intentional orphan used by the inherited missing-sparse test.
                values[2 * 1354 + 30] = 8
            elif start[0] == 170:
                values[0] = 0
                values[1:] = array("B", [4]) * (len(values) - 1)
            return values
        if name.startswith("FP_"):
            values *= shape[0]
            for ordinal, (line, sample) in enumerate(self.points[start[0] : start[0] + shape[0]]):
                values[ordinal] = {
                    "FP_line": line,
                    "FP_sample": sample,
                    "FP_latitude": 28,
                    "FP_longitude": 75,
                    "FP_confidence": 40,
                    "FP_power": 12,
                }.get(name, 0)
            return values
        if name == "Latitude":
            return array("f", [27 if self.wrong_geo else 28]) * (shape[0] * shape[1])
        if name == "Longitude":
            return array("f", [75]) * (shape[0] * shape[1])
        if name == "Scan number":
            return array("h", range(start[0] + 1, start[0] + shape[0] + 1))
        if name == "EV frames":
            return array(
                "H",
                (
                    self.earth_frames.get(scan, 1354)
                    for scan in range(start[0], start[0] + shape[0])
                ),
            )
        if name == "L1 scan quality":
            return array(
                "i",
                (
                    value
                    for scan in range(start[0], start[0] + shape[0])
                    for value in (int(self.earth_frames.get(scan, 1354) > 0), 0, 0, 0)
                ),
            )
        if name in {"EV start time", "EV center time"}:
            # Raw TAI93 values for a January 2024 five-minute synthetic swath.
            return array(
                "d",
                [
                    -2e9 if i == 17 else 978279610 + i + (98.206467 if i == 202 else 0)
                    for i in range(start[0], start[0] + shape[0])
                ],
            )
        return values * (shape[0] * (shape[1] if len(shape) == 2 else 1))


def _asset(short, *, geolocation=None):
    name = f"{short}.A2024001.1620.061.2024002000000.hdf"
    native = {
        "native_granule_id": name,
        "short_name": short,
        "collection": "61",
        "platform": "Terra",
        "instrument": "MODIS",
        "orbit": "1",
        "day_night": "Night",
        "pge_version": "6.1.9",
        "native_production_datetime": "2024-01-02T00:00:00Z",
        "start_utc": "2024-01-01T16:20:00.000000Z",
        "end_utc": "2024-01-01T16:25:00.000000Z",
        "process_version": "6.0.4",
    }
    fields = {
        "LOCALGRANULEID": name,
        "SHORTNAME": short,
        "VERSIONID": "61",
        "ASSOCIATEDPLATFORMSHORTNAME": "Terra",
        "ASSOCIATEDINSTRUMENTSHORTNAME": "MODIS",
        "ORBITNUMBER": "1",
        "DAYNIGHTFLAG": "Night",
        "PGEVERSION": "6.1.9",
        "PRODUCTIONDATETIME": native["native_production_datetime"],
        "RANGEBEGINNINGDATE": "2024-01-01",
        "RANGEENDINGDATE": "2024-01-01",
        "RANGEBEGINNINGTIME": "16:20:00.000000",
        "RANGEENDINGTIME": "16:25:00.000000",
        "INPUTPOINTER": f'("{geolocation or "synthetic-producer-input"}")',
    }
    if short.endswith("03"):
        fields["LOCALVERSIONID"] = '"6.0.4"'
    core = "\n".join(
        f"OBJECT = {key}\n VALUE = {value}\nEND_OBJECT = {key}" for key, value in fields.items()
    )
    core += "\nEND"
    f = hashlib.sha256(name.encode()).hexdigest()
    return Asset(Path(name), name, f, 4, {"native_header": native, "provider_lineage": {}}), core


def _pair(*, wrong_geo=False, missing_fire=False):
    g, geo = _asset("MOD03")
    f, fire = _asset("MOD14", geolocation=g.name)
    # Every scan other than the isolated fire and cloud pixels uses class 0.
    missing = 2030 * 1354 - 1 - (10 * 1354 - 1)
    fs = SyntheticSource(
        "fire",
        {
            "CoreMetadata.0": (4, fire),
            "FirePix": (24, [int(not missing_fire)]),
            "MissingPix": (24, [missing]),
            "ProcessVersionNumber": (4, "6.0.4"),
            "MOD03 input file": (4, f"/producer/{g.name}"),
        },
        missing_fire=missing_fire,
    )
    gs = SyntheticSource("geolocation", {"CoreMetadata.0": (4, geo)}, wrong_geo=wrong_geo)
    return fs, gs, f, g


@pytest.fixture(scope="module")
def swath():
    return ModisSwath(*_pair(), "a" * 64)


def test_zero_word_is_present_and_class_zero_is_unprocessed():
    qa = decode_qa(0, 0)
    assert qa["qa_word_present"] and qa["qa_raw_uint32"] == 0
    assert qa["qa_raw_hex"] == "0x00000000"
    assert qa["qa_reserved_bits_set"] == []
    assert qa["mask_state"] == "UNPROCESSED_MISSING_INPUT"
    assert qa["adjacency"] == "NOT_APPLICABLE_ON_NON_FIRE"
    assert qa["valid_non_detection"] is False
    assert qa["observation_opportunity"] is None


def test_class_two_legend_is_preserved_and_the_class_stays_unprocessed():
    synthetic, _, _, _ = _pair()
    sds = synthetic.describe("fire mask")
    sds.attributes["legend"] = (4, "2 not processed (obsolete)")
    _validate_sds("fire mask", sds, _PROFILE["fire"]["fire mask"], 1)
    assert sds.attributes["legend"][1] == "2 not processed (obsolete)"
    assert decode_qa(2, 0)["mask_state"] == "UNPROCESSED_OTHER_REASON"
    assert decode_qa(2, 0)["valid_non_detection"] is False


def test_missing_and_partial_scan_preserve_support_and_indices(swath):
    missing, partial = swath.read_scan(17), swath.read_scan(18)
    assert (missing.native_scan_number, missing.line_start) == (18, 170)
    assert (missing.status, missing.sample_support) == ("MISSING_SCAN", "UNAVAILABLE")
    assert missing.start_clock.utc is None
    assert missing.centre(0, 0)["lon_lat"] is None
    assert (partial.native_scan_number, partial.line_start) == (19, 180)
    assert (partial.status, partial.sample_support) == ("PARTIAL_SCAN", "UNRESOLVED")
    assert partial.missing_frame_count == 14
    assert partial.start_clock.raw_tai93 == 978279628


def test_leap_transition_keeps_civil_second_and_null_common_time():
    clocks = [decode_clock(s) for s in (757382408, 757382409, 757382410)]
    assert [c.civil_utc for c in clocks] == [
        "2016-12-31T23:59:59Z",
        "2016-12-31T23:59:60Z",
        "2017-01-01T00:00:00Z",
    ]
    assert clocks[1].status == "UTC_LEAP_SECOND_UNREPRESENTABLE"
    assert clocks[1].utc is None
    assert [c.raw_tai93 for c in clocks] == [757382408, 757382409, 757382410]


def test_packed_fill_and_wrong_scale():
    _, geo, _, _ = _pair()
    sds = geo.describe("SensorZenith")
    assert decode_packed(5445, sds.attributes) == (54.45, "AVAILABLE")
    assert decode_packed(-32767, sds.attributes) == (None, "UNAVAILABLE")
    assert decode_packed(0, sds.attributes) == (0.0, "AVAILABLE")
    wrong = replace(sds, attributes={**sds.attributes, "scale_factor": (6, [0.1])})
    with pytest.raises(ScientificError) as caught:
        _validate_sds("SensorZenith", wrong, _PROFILE["geolocation"]["SensorZenith"], 1)
    assert caught.value.diagnostic.code == "SDS_SCALE_MISMATCH"


def test_night_scan_start_after_nominal_end_is_preserved(swath):
    last = swath.read_scan(202)
    assert last.start_relative_to_granule == "AT_OR_AFTER_NOMINAL_END"
    assert last.start_clock.utc == "2024-01-01T16:25:00.206467Z"
    assert swath.metadata["fire"]["producer"]["end_utc"] == "2024-01-01T16:25:00.000000Z"


def test_sparse_fire_join_measurement_and_provenance(swath):
    (observation,) = swath.iter_fire_pixels()
    assert observation["provenance"]["line"] == 12
    assert observation["provenance"]["sample"] == 30
    assert observation["provenance"]["sparse_ordinal"] == 0
    assert observation["provenance"]["recipe_sha256"] == swath.metadata["recipe_sha256"]
    assert observation["centre"]["lon_lat"] == (75.0, 28.0)
    assert observation["centre"]["footprint"] is observation["pixel_time"] is None
    assert observation["native_fields"]["FP_power"]["value"] == 12
    assert observation["native_fields"]["FP_power"]["units"] == "MW"
    assert observation["qualified_frp"] is None
    assert swath.payload_sha256("fire", "FP_line") == hashlib.sha256(b"\0\x0c").hexdigest()


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"wrong_geo": True}, "SPARSE_GEOLOCATION_MISMATCH"),
        ({"missing_fire": True}, "SPARSE_MASK_SET_MISMATCH"),
    ],
)
def test_source_reconciliation_rejects_inconsistent_arrays(options, code):
    with pytest.raises(ScientificError) as caught:
        ModisSwath(*_pair(**options), "a" * 64)
    assert caught.value.diagnostic.code == code


def test_exact_producer_companion_is_required():
    fire, geo, f, g = _pair()
    fire.metadata["MOD03 input file"] = (4, "/producer/MOD03.A2024001.1620.061.2024002000001.hdf")
    with pytest.raises(ScientificError) as caught:
        ModisSwath(fire, geo, f, g, "a" * 64)
    assert caught.value.diagnostic.code == "PAIR_PRODUCER_IDENTITY_MISMATCH"


def test_verified_open_rejects_changed_input_bytes(tmp_path):
    data = b"\x0e\x03\x13\x01native"
    path = tmp_path / "MOD14.A2024001.1620.061.2024002000000.hdf"
    asset = Asset(path, path.name, hashlib.sha256(data).hexdigest(), len(data), {})
    path.write_bytes(data)
    with _verified_file(asset):
        pass
    path.write_bytes(data[:-1] + b"!")
    with pytest.raises(ScientificError) as caught, _verified_file(asset):
        raise AssertionError("Modified file should never reach the reader")
    assert caught.value.diagnostic.code == "CHECKSUM_MISMATCH"


def test_manifest_digest_verified_before_hdf4_load(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_bytes(b"{}")
    spec = VerifiedModisPair(path, "a" * 64, "any", tmp_path)
    with pytest.raises(ScientificError) as caught, open_c61_pair(spec):
        raise AssertionError("Mismatching manifest should never reach the reader")
    assert caught.value.diagnostic.code == "CHECKSUM_MISMATCH"


def test_verified_intake_can_carry_nanosecond_stat_attestation(tmp_path):
    _, _, fire, geo = _pair()
    content = {
        "processing_mode": "STANDARD",
        "files": [
            {
                "frozen_inventory_row": {"file_name": asset.name},
                "installed_path": str(asset.path),
                "actual_bytes": asset.size,
                "sha256": asset.sha256,
                "source_stat": {"mtime_ns": 1797874097931301882},
            }
            for asset in (fire, geo)
        ],
        "companion_pairs": [
            {
                "fire_filename": fire.name,
                "fire_sha256": fire.sha256,
                "geolocation_filename": geo.name,
                "geolocation_sha256": geo.sha256,
                "complete_pair": True,
            }
        ],
    }
    manifest = tmp_path / "intake.json"
    manifest.write_text(json.dumps(content))
    spec = VerifiedModisPair(
        manifest,
        hashlib.sha256(manifest.read_bytes()).hexdigest(),
        fire.name,
        tmp_path,
    )
    actual, companion = _resolve_assets(spec)
    assert actual.manifest_row["source_stat"]["mtime_ns"] == 1797874097931301882
    assert (actual.name, companion.name) == (fire.name, geo.name)


@pytest.mark.parametrize(
    ("raw", "civil", "status"),
    [
        (nextafter(757382409.0, -inf), "2016-12-31T23:59:59.999999Z", "AVAILABLE"),
        (757382409.0, "2016-12-31T23:59:60Z", "UTC_LEAP_SECOND_UNREPRESENTABLE"),
        (nextafter(757382409.0, inf), "2016-12-31T23:59:60Z", "UTC_LEAP_SECOND_UNREPRESENTABLE"),
        (757382409.5, "2016-12-31T23:59:60.500000Z", "UTC_LEAP_SECOND_UNREPRESENTABLE"),
        (
            nextafter(757382410.0, -inf),
            "2016-12-31T23:59:60.999999Z",
            "UTC_LEAP_SECOND_UNREPRESENTABLE",
        ),
        (757382410.0, "2017-01-01T00:00:00Z", "AVAILABLE"),
        (nextafter(757382410.0, inf), "2017-01-01T00:00:00Z", "AVAILABLE"),
    ],
)
def test_leap_serialization_preserves_raw_second_membership(raw, civil, status):
    clock = decode_clock(raw)
    assert (clock.raw_tai93, clock.civil_utc, clock.status) == (raw, civil, status)
    assert clock.utc == (civil if status == "AVAILABLE" else None)


@pytest.mark.parametrize(
    ("latitude", "longitude", "flags", "state"),
    [
        (-999, -999, 255, "INVALID"),
        (-999, -999, 0, "UNAVAILABLE"),
        (28, -999, 0, "UNAVAILABLE"),
        (nan, 75, 0, "INVALID"),
        (28, inf, 0, "INVALID"),
        (-inf, 75, 0, "INVALID"),
        (91, 75, 0, "INVALID"),
        (28, -181, 0, "INVALID"),
        (28, 75, 255, "INVALID"),
        (28, 75, 128, "INVALID"),
        (28, 75, 64, "INVALID"),
        (28, 75, 16, "AVAILABLE"),
        (0, 0, 0, "AVAILABLE"),
        (90, -180, 0, "AVAILABLE"),
    ],
)
def test_native_centre_distinguishes_invalid_and_missing(swath, latitude, longitude, flags, state):
    scan = swath.read_scan(0)
    scan.fire_raw["fire mask"][0] = 5
    scan.geolocation_raw["Latitude"][0] = latitude
    scan.geolocation_raw["Longitude"][0] = longitude
    scan.geolocation_raw["gflags"][0] = flags
    centre = scan.centre(0, 0)
    assert centre["status"] == state
    assert centre["gflags_raw"] == flags
    assert centre["footprint"] is None
    assert centre["lon_lat"] == ((longitude, latitude) if state == "AVAILABLE" else None)
    assert scan.fire_qa(0, 0)["mask_state"] == "NATIVE_NON_FIRE_LAND"
    assert scan.fire_qa(0, 0)["observation_opportunity"] is None
    assert centre["latitude"]["status"] in {"AVAILABLE", "UNAVAILABLE", "INVALID"}


@pytest.mark.parametrize(
    ("frames", "number", "presence", "expected_status", "availability"),
    [
        (1354, 0, 0, "INCONSISTENT_SCAN_METADATA", "INVALID"),
        (1354, 0, 1, "INCONSISTENT_SCAN_METADATA", "INVALID"),
        (1354, 2, 0, "INCONSISTENT_SCAN_METADATA", "INVALID"),
        (1354, 2, 2, "INCONSISTENT_SCAN_METADATA", "INVALID"),
        (0, 2, 1, "INCONSISTENT_SCAN_METADATA", "INVALID"),
        (1401, 2, 1, "INCONSISTENT_FRAME_COUNT", "INVALID"),
        (1354, 2, -1, "SCAN_SUPPORT_UNAVAILABLE", "UNAVAILABLE"),
        (0, 0, 0, "MISSING_SCAN", "UNAVAILABLE"),
        (1340, 2, 1, "PARTIAL_SCAN", "AVAILABLE"),
        (1354, 2, 1, "COMPLETE_FRAME_COUNT", "AVAILABLE"),
    ],
)
def test_scan_metadata_gates_both_clocks_and_sparse_centres(
    monkeypatch, frames, number, presence, expected_status, availability
):
    fire, geo, fire_asset, geo_asset = _pair()
    geo.earth_frames[1] = frames
    original_read = geo.read

    def read(name, sds, start, shape):
        values = original_read(name, sds, start, shape)
        if start[0] <= 1 < start[0] + shape[0]:
            position = 1 - start[0]
            if name == "Scan number":
                values[position] = number
            if name == "L1 scan quality":
                values[4 * position] = presence
            if name in {"EV start time", "EV center time"} and availability != "AVAILABLE":
                # A misleading raw clock must not suppress the independent following scan.
                values[position] = 978279999
        return values

    monkeypatch.setattr(geo, "read", read)
    swath = ModisSwath(fire, geo, fire_asset, geo_asset, "a" * 64)
    scan = swath.read_scan(1)
    assert (scan.status, scan.frames, scan.native_scan_number) == (expected_status, frames, number)
    assert scan.geolocation_raw["L1 scan quality"][0] == presence
    assert (
        scan.start_clock.raw_tai93
        == scan.centre_clock.raw_tai93
        == scan.geolocation_raw["EV start time"][0]
    )
    assert scan.start_clock.status == scan.centre_clock.status == availability
    assert (scan.centre(2, 30)["lon_lat"] is not None) == (availability == "AVAILABLE")
    (observation,) = swath.iter_fire_pixels()
    assert observation["centre"]["status"] == availability
    assert observation["scan_start"] == scan.start_clock
    assert observation["pixel_time"] is observation["observation_opportunity"] is None
    if availability != "AVAILABLE":
        assert scan.start_clock.utc is scan.centre_clock.utc is None
        assert scan.start_clock.civil_utc is scan.centre_clock.civil_utc is None
        assert scan.start_relative_to_granule == "UNAVAILABLE"
    assert swath.read_scan(2).centre(0, 0)["status"] == "AVAILABLE"
    assert swath.read_scan(2).start_clock.utc == "2024-01-01T16:20:02Z"


@pytest.mark.parametrize(
    ("name", "shape"), [("Latitude", (2029, 1354)), ("L1 scan quality", (203, 3))]
)
def test_scan_rejects_inconsistent_native_dimensions(monkeypatch, name, shape):
    fire, geo, fire_asset, geo_asset = _pair()
    original_describe = geo.describe

    def describe(field):
        sds = original_describe(field)
        return replace(sds, shape=shape) if field == name else sds

    monkeypatch.setattr(geo, "describe", describe)
    with pytest.raises(ScientificError) as caught:
        ModisSwath(fire, geo, fire_asset, geo_asset, "a" * 64)
    assert caught.value.diagnostic.code == "SDS_SHAPE_MISMATCH"


def test_scan_slot_and_detector_boundaries(swath):
    assert [
        (swath.read_scan(i).line_start, swath.read_scan(i).native_scan_number) for i in (0, 1, 202)
    ] == [(0, 1), (10, 2), (2020, 203)]
    for slot in (-1, 203):
        with pytest.raises(ScientificError) as caught:
            swath.read_scan(slot)
        assert caught.value.diagnostic.code == "SCAN_INDEX_OUT_OF_RANGE"
    scan = swath.read_scan(202)
    assert scan.centre(9, 1353)["status"] == "AVAILABLE"
    for detector, sample in ((-1, 0), (10, 0), (0, -1), (0, 1354)):
        with pytest.raises(ScientificError) as caught:
            scan.centre(detector, sample)
        assert caught.value.diagnostic.code == "SDS_SELECTION"


@pytest.mark.parametrize("version", [None, '"9.9.9"', '"6.0"', '"6.0.4', '("6.0.4")'])
def test_invalid_native_geolocation_process_version_is_rejected(version):
    fire, geo, fire_asset, geo_asset = _pair()
    kind, core = geo.metadata["CoreMetadata.0"]
    original = 'OBJECT = LOCALVERSIONID\n VALUE = "6.0.4"\nEND_OBJECT = LOCALVERSIONID'
    replacement = (
        f"OBJECT = LOCALVERSIONID\n VALUE = {version}\nEND_OBJECT = LOCALVERSIONID"
        if version is not None
        else ""
    )
    assert original in core
    geo.metadata["CoreMetadata.0"] = kind, core.replace(original, replacement)
    with pytest.raises(ScientificError) as caught:
        ModisSwath(fire, geo, fire_asset, geo_asset, "a" * 64)
    assert caught.value.diagnostic.code == "MODIS_PRODUCER_METADATA"


def test_native_processing_version_and_manifest_verification_are_distinct(swath):
    metadata = swath.metadata
    geo = metadata["geolocation"]
    assert geo["producer"]["process_version"] == geo["manifest_process_version"] == "6.0.4"
    assert geo["producer"]["process_version_source"] == "CoreMetadata.0:LOCALVERSIONID"
    assert geo["producer"]["pge_version"] == "6.1.9"
    assert geo["producer"]["archive_revision"] == "2024002000000"
    assert geo["process_version_verification"] == "VERIFIED_AGREEMENT"
    assert metadata["fire"]["producer"]["process_version_source"] == "ProcessVersionNumber"


def test_pair_context_closes_native_sources_and_suspended_iterators(monkeypatch):
    fire, geo, fire_asset, geo_asset = _pair()
    fire.points.append((12, 31))
    fire.metadata["FirePix"] = (24, [2])
    fire.metadata["MissingPix"][1][0] -= 1
    released = []

    @contextmanager
    def verified_file(asset):
        try:
            yield asset
        finally:
            released.append(("file", asset.name))

    class SyntheticBackend:
        def __init__(self, _library):
            pass

        @contextmanager
        def open_verified_fd(self, asset):
            try:
                yield fire if asset == fire_asset else geo
            finally:
                released.append(("sd", asset.name))

    monkeypatch.setattr(modis, "_resolve_assets", lambda _spec: (fire_asset, geo_asset))
    monkeypatch.setattr(modis, "_verified_file", verified_file)
    monkeypatch.setattr(modis, "Hdf4", SyntheticBackend)
    spec = VerifiedModisPair(Path("."), "a" * 64, fire_asset.name, Path("."))
    context = open_c61_pair(spec)
    with context as pair:
        assert [r["provenance"]["sample"] for r in pair.iter_fire_pixels()] == [30, 31]
        suspended = pair.iter_fire_pixels()
        assert next(suspended)["provenance"]["sample"] == 30
        unstarted = pair.iter_fire_pixels()
    for iterator in (suspended, unstarted, pair.iter_fire_pixels()):
        with pytest.raises(ScientificError) as caught:
            next(iterator)
        assert caught.value.diagnostic.code == "MODIS_HANDLE_CLOSED"
        with pytest.raises(StopIteration):
            next(iterator)
        iterator.close()
        iterator.close()
    context.__exit__(None, None, None)
    assert released == [
        ("sd", geo_asset.name),
        ("sd", fire_asset.name),
        ("file", geo_asset.name),
        ("file", fire_asset.name),
    ]
    for operation in (lambda: pair.read_scan(1), lambda: pair.payload_sha256("fire", "FP_line")):
        with pytest.raises(ScientificError) as caught:
            operation()
        assert caught.value.diagnostic.code == "MODIS_HANDLE_CLOSED"


def _scan_clock_fixture(monkeypatch, starts, centres, *, first_start=978279610.0):
    fire, geo, fire_asset, geo_asset = _pair()
    original_read = geo.read

    def read(name, sds, start, shape):
        if name not in ("EV start time", "EV center time"):
            return original_read(name, sds, start, shape)
        overrides = starts if name == "EV start time" else centres
        return array(
            "d",
            (
                overrides.get(index, -2e9 if index == 17 else first_start + index)
                for index in range(start[0], start[0] + shape[0])
            ),
        )

    monkeypatch.setattr(geo, "read", read)
    return ModisSwath(fire, geo, fire_asset, geo_asset, "a" * 64)


@pytest.mark.parametrize(
    ("start", "centre", "following", "start_status", "centre_status"),
    [
        (978279611, 978279611, 978279612, "AVAILABLE", "AVAILABLE"),
        (978279611, 978279611.5, 978279612, "AVAILABLE", "AVAILABLE"),
        (978279611, nextafter(978279612.25, -inf), 978279612.25, "AVAILABLE", "AVAILABLE"),
        (978279611, 978279599, 978279612, "AVAILABLE", "INVALID"),
        (978279611, nextafter(978279611.25, -inf), 978279612, "AVAILABLE", "AVAILABLE"),
        (978279611.25, nextafter(978279611.25, -inf), 978279612, "AVAILABLE", "INVALID"),
        (978279611, 978279612, 978279612, "AVAILABLE", "INVALID"),
        (978279611, 978279612.5, 978279612, "AVAILABLE", "INVALID"),
        (978279611, -2e9, 978279612, "AVAILABLE", "UNAVAILABLE"),
        (978279611, nan, 978279612, "AVAILABLE", "INVALID"),
        (978279611, inf, 978279612, "AVAILABLE", "INVALID"),
        (-2e9, 978279611.5, 978279612, "UNAVAILABLE", "AVAILABLE"),
        (nan, 978279611.5, 978279612, "INVALID", "AVAILABLE"),
        (978279611, 978279612, -2e9, "AVAILABLE", "AVAILABLE"),
    ],
)
def test_scan_centre_clock_uses_only_known_raw_bounds(
    monkeypatch, start, centre, following, start_status, centre_status
):
    swath = _scan_clock_fixture(monkeypatch, {1: start, 2: following}, {1: centre})
    scan = swath.read_scan(1)
    assert scan.start_clock.raw_tai93 == start or (
        isnan(scan.start_clock.raw_tai93) and isnan(start)
    )
    if not isnan(start):
        assert scan.start_clock == modis.decode_clock(start)
    assert scan.start_clock.status == start_status
    assert scan.centre_clock.status == centre_status
    assert scan.centre_clock.raw_tai93 == centre or (
        isnan(scan.centre_clock.raw_tai93) and isnan(centre)
    )
    if centre_status != "AVAILABLE":
        assert scan.centre_clock.utc is scan.centre_clock.civil_utc is None
    else:
        assert scan.centre_clock == modis.decode_clock(centre)
    assert scan.centre(2, 30)["status"] == "AVAILABLE"
    (fire,) = swath.iter_fire_pixels()
    assert fire["scan_start"] is not None
    assert fire["scan_start"].status == start_status
    assert fire["pixel_time"] is fire["observation_opportunity"] is None
    assert swath.read_scan(3).start_clock.utc == "2024-01-01T16:20:03Z"


@pytest.mark.parametrize(
    ("start", "centre", "following", "state", "civil"),
    [
        (757382409.0, nextafter(757382409.0, -inf), 757382410.0, "INVALID", None),
        (
            757382409.0,
            757382409.0,
            757382410.0,
            "UTC_LEAP_SECOND_UNREPRESENTABLE",
            "2016-12-31T23:59:60Z",
        ),
        (
            757382409.0,
            nextafter(757382410.0, -inf),
            757382410.0,
            "UTC_LEAP_SECOND_UNREPRESENTABLE",
            "2016-12-31T23:59:60.999999Z",
        ),
        (757382409.0, 757382410.0, 757382410.0, "INVALID", None),
        (757382410.0, 757382410.0, 757382411.0, "AVAILABLE", "2017-01-01T00:00:00Z"),
    ],
)
def test_scan_clock_order_is_checked_across_leap_boundaries(
    monkeypatch, start, centre, following, state, civil
):
    swath = _scan_clock_fixture(
        monkeypatch, {0: 757382407.0, 1: start, 2: following}, {1: centre}, first_start=757382410.0
    )
    scan = swath.read_scan(1)
    assert scan.start_clock == modis.decode_clock(start)
    assert scan.centre_clock.raw_tai93 == centre
    assert (scan.centre_clock.status, scan.centre_clock.civil_utc) == (state, civil)
    assert scan.centre_clock.utc == (civil if state == "AVAILABLE" else None)


def test_last_scan_centre_keeps_native_time_after_nominal_end(monkeypatch):
    swath = _scan_clock_fixture(monkeypatch, {202: 978279910.206467}, {202: 978279910.437})
    last = swath.read_scan(202)
    assert last.start_relative_to_granule == "AT_OR_AFTER_NOMINAL_END"
    assert last.start_clock.utc == "2024-01-01T16:25:00.206467Z"
    assert last.centre_clock.utc == "2024-01-01T16:25:00.437000Z"


@pytest.mark.parametrize(
    ("assignments", "valid"),
    [
        (' NUM_VAL = 1\n VALUE = "6.0.4"', True),
        (' VALUE = "6.0.4"\n VALUE = "9.9.9"', False),
        (' VALUE = "9.9.9"\n VALUE = "6.0.4"', False),
        (' VALUE = "6.0.4"\n VALUE = "6.0.4"', False),
        (' VALUE =\n VALUE = "6.0.4"', False),
        (' VALUE = "6.0.4"\n VALUE =', False),
        (' NUM_VAL = 2\n VALUE = "6.0.4"', False),
        (' NUM_VAL = 1\n NUM_VAL = 1\n VALUE = "6.0.4"', False),
        (" NUM_VAL = 1", False),
        (" VALUE = ", False),
        (' VALUE =\n NOTE = "6.0.4"', False),
        (" VALUE = 6.0.4", False),
        (' VALUE = "6.0.4" junk', False),
        (' OBJECT = INNER\n VALUE = "6.0.4"\n END_OBJECT = INNER', False),
    ],
)
def test_geolocation_version_requires_unambiguous_native_scalar(assignments, valid):
    fire, geo, fire_asset, geo_asset = _pair()
    kind, core = geo.metadata["CoreMetadata.0"]
    original = 'OBJECT = LOCALVERSIONID\n VALUE = "6.0.4"\nEND_OBJECT = LOCALVERSIONID'
    assert original in core
    geo.metadata["CoreMetadata.0"] = (
        kind,
        core.replace(
            original, f"OBJECT = LOCALVERSIONID\n{assignments}\nEND_OBJECT = LOCALVERSIONID"
        ),
    )
    if valid:
        _, actual = modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
        assert actual["process_version"] == "6.0.4"
        assert actual["process_version_source"] == "CoreMetadata.0:LOCALVERSIONID"
    else:
        with pytest.raises(ScientificError) as caught:
            modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
        assert caught.value.diagnostic.code == "MODIS_PRODUCER_METADATA"


@pytest.mark.parametrize("key", ["SHORTNAME", "ORBITNUMBER", "RANGEBEGINNINGTIME", "INPUTPOINTER"])
def test_duplicate_identity_value_is_rejected_by_shared_parser(key):
    fire, geo, fire_asset, geo_asset = _pair()
    kind, core = fire.metadata["CoreMetadata.0"]
    statement, rest = core.split(f"\nEND_OBJECT = {key}", 1)
    repeat = statement.splitlines()[-1]
    assert repeat.startswith(" VALUE = ")
    fire.metadata["CoreMetadata.0"] = kind, f"{statement}\n{repeat}\nEND_OBJECT = {key}{rest}"
    with pytest.raises(ScientificError) as caught:
        modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
    assert caught.value.diagnostic.code == "MODIS_PRODUCER_METADATA"
    assert caught.value.diagnostic.path == (key,)


def test_repeated_geolocation_version_object_is_rejected():
    fire, geo, fire_asset, geo_asset = _pair()
    kind, core = geo.metadata["CoreMetadata.0"]
    geo.metadata["CoreMetadata.0"] = (
        kind,
        f"{core}\n{core[core.index('OBJECT = LOCALVERSIONID') :]}",
    )
    with pytest.raises(ScientificError) as caught:
        modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
    assert caught.value.diagnostic.code == "MODIS_PRODUCER_METADATA"


def test_native_version_is_checked_against_the_manifest_after_parsing():
    fire, geo, fire_asset, geo_asset = _pair()
    expected = geo_asset.manifest_row["native_header"]
    expected["process_version"] = "9.9.9"
    with pytest.raises(ScientificError) as caught:
        modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
    assert caught.value.diagnostic.code == "MODIS_PRODUCER_METADATA"
    assert caught.value.diagnostic.path[-1] == "CoreMetadata.0:LOCALVERSIONID"


def _replace_native_object(source, name, replacement):
    kind, core = source.metadata["CoreMetadata.0"]
    start = core.index(f"OBJECT = {name}\n")
    end_marker = f"END_OBJECT = {name}"
    end = core.index(end_marker, start) + len(end_marker)
    source.metadata["CoreMetadata.0"] = kind, core[:start] + replacement + core[end:]


@pytest.mark.parametrize("whitespace", [" ", "\n", "\r\n", "\t", "\n\t"])
def test_odl_producer_and_companion_survive_token_whitespace(whitespace):
    fire, geo, fire_asset, geo_asset = _pair()
    expected = modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
    for source in (fire, geo):
        kind, core = source.metadata["CoreMetadata.0"]
        # Fixture metadata has no whitespace inside quoted values.
        source.metadata["CoreMetadata.0"] = kind, whitespace.join(core.split())
    assert modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals()) == expected


@pytest.mark.parametrize(
    ("body", "closing", "valid"),
    [
        ('VALUE = "6.0.4" NUM_VAL = 1', "END_OBJECT", True),
        ('VALUE\n=\n"6.0.4" NUM_VAL\t=\t1', "END_OBJECT", True),
        (
            'CLASS = "VALUE = 9.9.9, (END_OBJECT = LOCALVERSIONID)" VALUE = "6.0.4"',
            "END_OBJECT",
            True,
        ),
        ('VALUE = "6.0.4" VALUE\n= "9.9.9"', "END_OBJECT", False),
        ('VALUE = "6.0.4" CLASS = "label" VALUE = "9.9.9"', "END_OBJECT", False),
        ('VALUE = "9.9.9" VALUE = "6.0.4"', "END_OBJECT", False),
        ('VALUE = "6.0.4" VALUE = "6.0.4"', "END_OBJECT", False),
        ('VALUE = "6.0.4" value = "9.9.9"', "end_object", False),
        ('value = "6.0.4" num_val = 1', "end_object", True),
        ('VALUE = "6.0.4"', "END_GROUP", False),
        ('VALUE = "6.0.4"', "", False),
        ('VALUE = "6.0.4" OBJECT = INNER VALUE = "9.9.9" END_OBJECT = INNER', "END_OBJECT", False),
        ('VALUE = "6.0.4', "END_OBJECT", False),
    ],
)
def test_odl_localversion_requires_complete_unambiguous_object(body, closing, valid):
    fire, geo, fire_asset, geo_asset = _pair()
    end = f"{closing} = LOCALVERSIONID" if closing else ""
    _replace_native_object(geo, "LOCALVERSIONID", f"begin_object\n= localversionid {body} {end}")
    if valid:
        _, metadata = modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
        assert metadata["process_version"] == "6.0.4"
        assert metadata["process_version_source"] == "CoreMetadata.0:LOCALVERSIONID"
    else:
        with pytest.raises(ScientificError) as caught:
            modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
        assert caught.value.diagnostic.code == "MODIS_PRODUCER_METADATA"


@pytest.mark.parametrize(
    ("sequence", "pointers", "diagnostic"),
    [
        ('("{geo}")', ["{geo}"], None),
        (
            '("L1B.hdf",\n "{geo}",\n "table, with (delimiter) VALUE = text")',
            ["L1B.hdf", "{geo}", "table, with (delimiter) VALUE = text"],
            None,
        ),
        ('("{geo}",\n "L1B.hdf")', ["{geo}", "L1B.hdf"], None),
        ('("L1B.hdf", "{geo}",\n "{other}")', None, "PAIR_PRODUCER_IDENTITY_MISMATCH"),
        ('("{other}", "{geo}")', None, "PAIR_PRODUCER_IDENTITY_MISMATCH"),
        ('("{geo}", "{geo}")', None, "PAIR_PRODUCER_IDENTITY_MISMATCH"),
        ('("{geo}", "MYD03.unsupported.nc")', None, "PAIR_PRODUCER_IDENTITY_MISMATCH"),
        ('("L1B.hdf", "text ({geo})")', None, "PAIR_PRODUCER_IDENTITY_MISMATCH"),
        ('("{geo}",)', None, "MODIS_PRODUCER_METADATA"),
        ('("{geo}" "other")', None, "MODIS_PRODUCER_METADATA"),
        ('("{geo}", "other"', None, "MODIS_PRODUCER_METADATA"),
        ('("{geo}", "")', None, "MODIS_PRODUCER_METADATA"),
        ('("{geo}", other)', None, "MODIS_PRODUCER_METADATA"),
        ('"{geo}"', None, "MODIS_PRODUCER_METADATA"),
        (None, None, "MODIS_PRODUCER_METADATA"),
    ],
)
def test_odl_companion_sequence_is_complete(sequence, pointers, diagnostic):
    fire, geo, fire_asset, geo_asset = _pair()
    names = {
        "geo": geo_asset.name,
        "other": geo_asset.name.replace("2024002000000", "2024002000001"),
    }
    block = (
        ""
        if sequence is None
        else (
            f"OBJECT = INPUTPOINTER VALUE\n = {sequence.format(**names)} END_OBJECT = INPUTPOINTER"
        )
    )
    _replace_native_object(fire, "INPUTPOINTER", block)
    if diagnostic:
        with pytest.raises(ScientificError) as caught:
            modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
        assert caught.value.diagnostic.code == diagnostic
    else:
        producer, _ = modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
        assert producer["native_input_pointers"] == [item.format(**names) for item in pointers]


def test_fire_processing_version_sources_must_agree():
    fire, geo, fire_asset, geo_asset = _pair()
    kind, core = fire.metadata["CoreMetadata.0"]
    fire.metadata["CoreMetadata.0"] = (
        kind,
        core.removesuffix("\nEND")
        + '\nOBJECT = LOCALVERSIONID VALUE = "9.9.9" END_OBJECT = LOCALVERSIONID END',
    )
    with pytest.raises(ScientificError) as caught:
        modis._validate_pair(fire_asset, geo_asset, fire.globals(), geo.globals())
    assert caught.value.diagnostic.code == "MODIS_PRODUCER_METADATA"
