"""Opt-in offline reader tests. All default cases build artificial NetCDF4 files."""

import hashlib
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from backend.scientific_core.ingestion.viirs_c2 import (
    AlgorithmQA,
    BowTie,
    FireMask,
    NativeAssetPin,
    ViirsReaderError,
    ViirsReaderProfile,
    inspect_viirs_pair,
    iter_viirs_detections,
    read_viirs_native_cell,
)

netcdf = pytest.importorskip("netCDF4")
np = pytest.importorskip("numpy")
pytestmark = pytest.mark.scientific

_FIRE = "VNP14IMG.A2024001.0600.002.2024006000000.nc"
_GEO = "VNP03IMG.A2024001.0600.002.2024006000000.nc"
_RAD = "W/(m^2*sr*μm)"
_COVERAGE = {
    "RangeBeginningDate": "2024-01-01",
    "RangeEndingDate": "2024-01-01",
    "RangeBeginningTime": "06:00:00.00000",
    "RangeEndingTime": "06:06:00.00000",
    "DayNightFlag": "Day",
}
_LOCATIONS = ((0, 0), (31, 6399), (32, 1), (63, 6399))
_CLOCK = 978242410.0


def _variable(group, name, dtype, axes, *, fill=None, attrs=None, values=None):
    var = group.createVariable(name, dtype, axes, fill_value=fill)
    var.set_auto_maskandscale(False)
    if attrs:
        var.setncatts(attrs)
    if values is not None:
        var[:] = values
    return var


def _build_fire(path, mutation):
    with netcdf.Dataset(path, "w") as file:
        file.setncatts(
            {
                **_COVERAGE,
                "ShortName": "VNP14IMG",
                "PlatformShortName": "SUOMI-NPP",
                "SensorShortname": "VIIRS",
                "VersionID": "002",
                "PGEVersion": "2.0.13",
                "ProcessVersionNumber": "3.1.9",
                "AlgorithmVersion": "NPP_PR14IMG 3.1.6",
                "SatelliteInstrument": "NPP_OPS",
                "LocalGranuleID": _FIRE,
                "VNP03IMG": _GEO,
                "InputPointer": f"/provider/geo/{_GEO}",
                "FirePix": 4,
                "StartTime": "2024-01-01 06:00:00.000",
                "EndTime": "2024-01-01 06:06:00.000",
            }
        )
        if mutation == "pointer":
            file.InputPointer += "," + _GEO
        if mutation == "day":
            file.DayNightFlag = "Night"
        if mutation == "build":
            file.ProcessVersionNumber = "3.1.10"
        if mutation == "empty":
            file.FirePix = 0
        if mutation == "platform":
            file.PlatformShortName = "NOAA-20"
        if mutation == "collection":
            file.VersionID = "001"
        file.createDimension("detector_lines", 64)
        file.createDimension("cross_track", 6399 if mutation == "width" else 6400)
        file.createDimension("sparse_records", 4)
        axes = ("detector_lines", "cross_track")
        classes = np.full((64, 6400), 5, dtype=np.uint8)
        flags = np.zeros_like(classes, dtype=np.uint32)
        classes[0, 1] = 1
        classes[1, 1] = 2
        classes[2, 1] = 6
        for idx, loc in enumerate(_LOCATIONS):
            classes[loc] = (7, 8, 9, 8)[idx]
        flags[31, 6399] = (1 << 31) | (1 << 22) | (1 << 6)
        flags[32, 1] = (1 << 16) | (1 << 5)
        if mutation == "contradiction":
            flags[0, 1] = 1 << 22
        if mutation == "mask_class":
            classes[1, 1] = 10
        if mutation == "missing_dense":
            classes[_LOCATIONS[-1]] = 5
        if mutation == "extra_dense":
            classes[4, 4] = 7
        if mutation == "reversed":
            axes, classes, flags = axes[::-1], classes.T, flags.T
        if mutation == "width":
            classes, flags = classes[:, :-1], flags[:, :-1]
        _variable(
            file, "fire_mask" if mutation == "alias" else "fire mask", "u1", axes, values=classes
        )
        _variable(
            file,
            "algorithm QA",
            "i4" if mutation == "qa_dtype" else "u4",
            axes,
            attrs={"units": "bit field"},
            values=flags,
        )
        rows = [0, 31, 32, 63]
        samples = [0, 6399, 1, 6399]
        confidence = [7, 8, 9, 8]
        if mutation == "duplicate":
            rows[3], samples[3] = rows[0], samples[0]
        if mutation == "one_based":
            rows = [r + 1 for r in rows]
        if mutation == "confidence":
            confidence[1] = 9
        fields = {
            "FP_line": ("u2", rows),
            "FP_sample": ("u2", samples),
            "FP_day": ("u1", [1] * 4),
            "FP_confidence": ("u1", confidence),
            "FP_AdjCloud": ("u2", [0] * 4),
            "FP_AdjWater": ("u2", [0] * 4),
            "FP_WinSize": ("u2", [0, 10, 10, 0]),
            "FP_latitude": ("f4", [12.5] * 4),
            "FP_longitude": ("f4", [103.5] * 4),
            "FP_power": ("f4", [0, 7.5, 7.5, 1]),
            "FP_T4": ("f4", [310, 367, 367, 300]),
            "FP_T5": ("f4", [280] * 4),
            "FP_Rad13": ("f4", [0, 1, 1, 2]),
            "FP_MeanRad13": ("f4", [0.25] * 4),
            "FP_SolAzAng": ("f4", [-179.99] * 4),
            "FP_ViewAzAng": ("f4", [-180] * 4),
            "FP_SolZenAng": ("f4", [30] * 4),
            "FP_ViewZenAng": ("f4", [60] * 4),
        }
        for name in ("MAD_DT", "MAD_T4", "MAD_T5", "MeanDT", "MeanT4", "MeanT5"):
            fields[f"FP_{name}"] = ("f4", [0] * 4)
        if mutation == "centre":
            fields["FP_latitude"] = ("f4", [12.5, 12.5, 12.75, 12.5])
        if mutation == "sparse_angle":
            fields["FP_ViewZenAng"] = ("f4", [61] * 4)
        for name, (dtype, values) in fields.items():
            units = None
            if any(key in name for key in ("MAD", "MeanDT", "T4", "T5")):
                units = "kelvins"
            if "Ang" in name:
                units = "degrees"
            if "Rad13" in name:
                units = _RAD
            if name == "FP_power":
                units = "W" if mutation == "units" else "MW"
            _variable(
                file,
                name,
                dtype,
                ("sparse_records",),
                attrs={"units": units} if units else None,
                values=values,
            )


def _build_geo(path, mutation):
    with netcdf.Dataset(path, "w") as file:
        file.setncatts(
            {
                **_COVERAGE,
                "ShortName": "VNP03IMG",
                "platform": "Suomi-NPP",
                "instrument": "VIIRS",
                "VersionId": "002",
                "PGEVersion": "3.0.34",
                "processing_version": "v3.0.0",
                "AlgorithmVersion": "NPP_PR03_VCST v3.0.0",
                "LocalGranuleID": _GEO,
                "OrbitNumber": 10,
                "time_coverage_start": "2024-01-01T06:00:00Z",
                "time_coverage_end": "2024-01-01T06:06:00Z",
            }
        )
        if mutation == "coverage":
            file.time_coverage_end = "2024-01-01T06:05:59Z"
        file.createDimension("number_of_lines", 64)
        file.createDimension("number_of_pixels", 6400)
        file.createDimension("number_of_scans", 3 if mutation == "scan_count" else 2)
        geo = file.createGroup("geolocation_data")
        scan = file.createGroup("scan_line_attributes")
        axes = ("number_of_lines", "number_of_pixels")
        for name, value, units, bound in (
            ("latitude", 12.5, "degrees_north", 90),
            ("longitude", 103.5, "degrees_east", 180),
        ):
            var = _variable(
                geo,
                name,
                "f4",
                axes,
                fill=np.float32(-999.9),
                attrs={"units": units, "valid_min": -bound, "valid_max": bound},
                values=np.full((64, 6400), value, dtype=np.float32),
            )
            if name == "latitude":
                var[0, 2], var[0, 3], var[0, 4] = np.nan, 91, np.float32(-999.9)
        for name, raw, limits, units, scale, offset in (
            ("height", 24, (-1000, 10000), "meters", 1, 0),
            ("range", 230, (0, 32767), "meters", 100, 800000),
            ("sensor_azimuth", 18000, (-18000, 18000), "degrees", 0.01, 0),
            ("sensor_zenith", 6000, (0, 18000), "degrees", 0.01, 0),
            ("solar_azimuth", -17999, (-18000, 18000), "degrees", 0.01, 0),
            ("solar_zenith", 3000, (0, 18000), "degrees", 0.01, 0),
        ):
            if name == "solar_zenith" and mutation == "scale":
                scale = 0.1
            var = _variable(
                geo,
                name,
                "i2",
                axes,
                fill=-32768,
                attrs={
                    "units": units,
                    "valid_min": limits[0],
                    "valid_max": limits[1],
                    "scale_factor": np.float32(scale),
                    "add_offset": np.float32(offset),
                },
                values=np.full((64, 6400), raw, dtype=np.int16),
            )
            if name == "sensor_zenith":
                var[0, 1] = -32768
        _variable(
            geo, "land_water_mask", "u1", axes, fill=255, values=np.ones((64, 6400), dtype=np.uint8)
        )
        quality = _variable(
            geo, "quality_flag", "u1", axes, values=np.zeros((64, 6400), dtype=np.uint8)
        )
        quality[32, 1] = 0x81
        scan_axes = ("number_of_scans",)
        start_values = [_CLOCK + 0.25, _CLOCK + 2.25]
        for name, delta, label in (
            ("scan_start_time", 0, "Scan start time (TAI93)"),
            ("ev_mid_time", 0.25, "Earth view mid time (TAI93)"),
            ("scan_end_time", 0.5, "Scan end time (TAI93)"),
        ):
            times = [time + delta for time in start_values]
            if mutation == "scan_count":
                times.append(times[-1] + 2)
            if name == "scan_end_time" and mutation == "clock_fill":
                times[1] = -999.9
            if name == "scan_end_time" and mutation == "clock_order":
                times[0] += 3
            if name == "ev_mid_time" and mutation == "clock_inverted":
                times[0] -= 0.5
            if mutation == "clock_unqualified_date":
                times = [time - 8 * 365 * 86400 for time in times]
            _variable(
                scan,
                name,
                "f8",
                scan_axes,
                fill=-999.9,
                attrs={
                    "units": "seconds",
                    "long_name": label,
                    "valid_min": 0.0,
                    "valid_max": 2e9,
                },
                values=times,
            )
        if mutation == "scan_count":
            return
        _variable(
            scan,
            "HAM_side",
            "u1",
            scan_axes,
            fill=255,
            attrs={"valid_min": 0, "valid_max": 1},
            values=[0, 1],
        )
        _variable(scan, "sensor_mode", "u1", scan_axes, fill=255, values=[4, 4])
        _variable(scan, "scan_quality", "i2", scan_axes, fill=-999, values=[0, 1])


def _pin(path, product):
    return NativeAssetPin(
        path,
        path.stat().st_size,
        hashlib.sha256(path.read_bytes()).hexdigest(),
        product,
        "SYNTHETIC",
    )


def _inputs(directory, mutation=None):
    fire, geo = directory / _FIRE, directory / _GEO
    _build_fire(fire, mutation)
    _build_geo(geo, mutation)
    return _pin(fire, "VNP14IMG"), _pin(geo, "VNP03IMG")


def _inspect(pins):
    return inspect_viirs_pair(*pins, profile=ViirsReaderProfile.SYNTHETIC)


def test_exact_sparse_admission_and_distinct_support(tmp_path):
    pair = _inspect(_inputs(tmp_path))
    rows = tuple(iter_viirs_detections(pair))
    assert pair.shape == (64, 6400)
    assert pair.residual_count == pair.mask_counts[FireMask.BOW_TIE_DELETION] == 1
    assert [r.sparse_ordinal for r in rows] == [0, 1, 2, 3]
    assert tuple((r.cell.row, r.cell.sample) for r in rows) == _LOCATIONS
    assert tuple(r.cell.scan.index for r in rows) == (0, 0, 1, 1)
    assert pair.scans[0].utc_start_mid_end == (
        datetime(2024, 1, 1, 6, 0, 0, 250000, tzinfo=UTC),
        datetime(2024, 1, 1, 6, 0, 0, 500000, tzinfo=UTC),
        datetime(2024, 1, 1, 6, 0, 0, 750000, tzinfo=UTC),
    )
    assert pair.scans[1].raw["scan_quality"] == 1
    assert pair.scans[1].time_quality == "NON_NOMINAL_UNINTERPRETED"
    assert pair.fire_hdf5_creation_fill is None
    assert rows[1].cell.bow_tie is BowTie.RESIDUAL
    assert rows[1].cell.raw_algorithm_qa == 0x80400040
    assert rows[1].cell.algorithm_qa == AlgorithmQA.RESIDUAL_BOW_TIE | AlgorithmQA.M13_NON_NOMINAL
    assert rows[1].cell.unknown_algorithm_bits == 1 << 31
    assert rows[1].cell.imagery_center == (12.5, 103.5)
    assert rows[2].cell.imagery_center is None
    assert rows[2].cell.unknown_geolocation_bits == 0x80
    assert rows[2].cell.geolocation["latitude"].value == 12.5
    assert rows[0].sparse["FP_power"].raw == 0
    assert rows[0].sparse["FP_power"].value is None
    assert rows[0].sparse["FP_power"].missing_reason == "PRODUCT_GUIDE_FILL"
    assert rows[0].sparse["FP_AdjCloud"].value == 0
    assert rows[1].sparse["FP_T4"].value == 367
    assert rows[1].sparse["FP_T4"].units == "kelvins"
    assert rows[1].sparse["FP_power"].value == rows[2].sparse["FP_power"].value == 7.5
    assert rows[1].sparse["FP_Rad13"].value == rows[2].sparse["FP_Rad13"].value == 1
    assert rows[1].fire_asset_id == pair.fire_asset.asset_id
    assert rows[1].geolocation_asset_id == pair.geolocation_asset.asset_id
    assert rows[1].sparse_locator_path == "/FP_line"
    for row in rows:
        assert row.cell.pixel_utc is row.cell.footprint is row.m13_retrieval_owner is None
        assert row.m13_measurement_support is row.frp_allocation is None
        assert row.cell.observation_opportunity == "UNKNOWN"


def test_cells_preserve_raw_values_and_missing_reasons(tmp_path):
    pair = _inspect(_inputs(tmp_path))
    deleted = read_viirs_native_cell(pair, row=0, sample=1)
    assert deleted.mask is FireMask.BOW_TIE_DELETION
    assert deleted.bow_tie is BowTie.DOWNLINK_DELETED
    assert deleted.imagery_center is None and deleted.geometry_support == "UNAVAILABLE"
    assert deleted.geolocation["latitude"].raw == 12.5
    assert deleted.geolocation["sensor_zenith"].raw == -32768
    assert deleted.geolocation["sensor_zenith"].missing_reason == "NETCDF_FILL"
    assert deleted.geolocation["sensor_zenith"].value is None
    assert deleted.geolocation["range"].value == 823000
    assert deleted.geolocation["solar_azimuth"].value == pytest.approx(-179.99, abs=1e-5)
    for sample, reason in [(2, "NONFINITE"), (3, "OUTSIDE_NATIVE_RANGE"), (4, "NETCDF_FILL")]:
        cell = read_viirs_native_cell(pair, row=0, sample=sample)
        assert cell.geolocation["latitude"].missing_reason == reason
        assert cell.imagery_center is None
    for row, expected in ((1, FireMask.SUN_GLINT), (2, FireMask.UNCLASSIFIED)):
        cell = read_viirs_native_cell(pair, row=row, sample=1)
        assert cell.mask is expected and cell.observation_opportunity == "UNKNOWN"
    with pytest.raises(ViirsReaderError, match="CELL_INDEX"):
        read_viirs_native_cell(pair, row=64, sample=0)


@pytest.mark.parametrize(
    ("mutation", "code"),
    [
        ("pointer", "PAIR_IDENTITY"),
        ("coverage", "PAIR_IDENTITY"),
        ("day", "PAIR_IDENTITY"),
        ("build", "PAIR_IDENTITY"),
        ("platform", "PAIR_IDENTITY"),
        ("collection", "PAIR_IDENTITY"),
        ("alias", "SCHEMA"),
        ("reversed", "SCHEMA"),
        ("width", "SCHEMA"),
        ("qa_dtype", "SCHEMA"),
        ("empty", "SCHEMA"),
        ("scan_count", "SCHEMA"),
        ("scale", "ENCODING"),
        ("units", "ENCODING"),
        ("duplicate", "SPARSE_JOIN"),
        ("one_based", "SPARSE_JOIN"),
        ("confidence", "SPARSE_JOIN"),
        ("centre", "SPARSE_JOIN"),
        ("sparse_angle", "SPARSE_JOIN"),
        ("missing_dense", "SPARSE_JOIN"),
        ("extra_dense", "SPARSE_JOIN"),
        ("contradiction", "QA"),
        ("mask_class", "DENSE_MASK"),
        ("clock_fill", "CLOCK"),
        ("clock_order", "CLOCK"),
        ("clock_inverted", "CLOCK"),
        ("clock_unqualified_date", "CLOCK"),
    ],
)
def test_mutated_pair_rejected_before_return(tmp_path, mutation, code):
    with pytest.raises(ViirsReaderError) as error:
        _inspect(_inputs(tmp_path, mutation))
    assert error.value.code == code


def test_pins_roles_mode_and_replacement(tmp_path):
    fire, geo = _inputs(tmp_path)
    with pytest.raises(ViirsReaderError, match="ASSET_PIN"):
        inspect_viirs_pair(fire, geo, profile=ViirsReaderProfile.STANDARD)
    with pytest.raises(ViirsReaderError, match="ASSET_PIN"):
        _inspect((geo, fire))
    with pytest.raises(ViirsReaderError, match="ASSET_PIN"):
        _inspect((replace(fire, processing_mode="STANDARD"), geo))
    wrong_granule = geo.path.with_name(_GEO.replace(".0600.", ".0606."))
    with pytest.raises(ViirsReaderError, match="PAIR_IDENTITY"):
        _inspect((fire, replace(geo, path=wrong_granule)))
    with pytest.raises(ViirsReaderError, match="ASSET_BYTES"):
        _inspect((replace(fire, sha256="0" * 64), geo))
    pair = _inspect((fire, geo))
    with fire.path.open("r+b") as stream:
        stream.write(b"BAD!")
    with pytest.raises(ViirsReaderError, match="ASSET_BYTES"):
        read_viirs_native_cell(pair, row=0, sample=0)
    assert len(tuple(iter_viirs_detections(pair))) == 4  # Already admitted immutable snapshot.


@pytest.mark.parametrize(
    (
        "fire_start",
        "fire_end",
        "range_date",
        "range_start",
        "range_end",
        "geo_start",
        "geo_end",
    ),
    [
        (
            "2024-01-01T11:30:00+05:30",
            "2024-01-01T11:36:00+05:30",
            "2024-01-01",
            "11:30:00+05:30",
            "11:36:00+05:30",
            "2024-01-01T06:00:00Z",
            "2024-01-01T06:06:00Z",
        ),
        (
            "2023-12-31T22:00:00-08:00",
            "2023-12-31T22:06:00-08:00",
            "2023-12-31",
            "22:00:00-08:00",
            "22:06:00-08:00",
            "2024-01-01T07:00:00+01:00",
            "2024-01-01T07:06:00+01:00",
        ),
    ],
)
def test_offsets_match_by_instant_and_preserve_source_labels(
    tmp_path,
    fire_start,
    fire_end,
    range_date,
    range_start,
    range_end,
    geo_start,
    geo_end,
):
    fire, geo = _inputs(tmp_path)
    with netcdf.Dataset(fire.path, "a") as file:
        file.setncatts(
            {
                "StartTime": fire_start,
                "EndTime": fire_end,
                "RangeBeginningDate": range_date,
                "RangeEndingDate": range_date,
                "RangeBeginningTime": range_start,
                "RangeEndingTime": range_end,
            }
        )
    with netcdf.Dataset(geo.path, "a") as file:
        file.setncatts({"time_coverage_start": geo_start, "time_coverage_end": geo_end})
    result = _inspect((_pin(fire.path, "VNP14IMG"), _pin(geo.path, "VNP03IMG")))
    assert result.coverage == (
        datetime(2024, 1, 1, 6, tzinfo=UTC),
        datetime(2024, 1, 1, 6, 6, tzinfo=UTC),
    )
    assert result.fire_metadata["attributes"]["StartTime"] == fire_start
    assert result.fire_metadata["attributes"]["RangeBeginningDate"] == range_date
    assert result.geolocation_metadata["attributes"]["time_coverage_start"] == geo_start


@pytest.mark.parametrize(
    ("field", "label"),
    [
        ("StartTime", "2024-01-01T06:00:00+01:00"),
        ("EndTime", "2024-01-01T06:06:00-01:00"),
        ("RangeBeginningTime", "06:00:00+01:00"),
        ("RangeEndingTime", "06:06:00-01:00"),
    ],
)
def test_offsets_cannot_hide_inconsistent_acquisition_labels(tmp_path, field, label):
    fire, geo = _inputs(tmp_path)
    with netcdf.Dataset(fire.path, "a") as file:
        file.setncattr(field, label)
    with pytest.raises(ViirsReaderError, match="PAIR_IDENTITY"):
        _inspect((_pin(fire.path, "VNP14IMG"), geo))


@pytest.mark.parametrize(
    "overrun_us",
    [0, 397_179, 564_000, 564_001, 14_040_000_000],
)
def test_scan_endpoint_at_profile_boundary(tmp_path, overrun_us):
    fire, geo = _inputs(tmp_path)
    # The nominal end of this synthetic 06:00–06:06 granule is TAI93 978242770.
    coverage_end = _CLOCK + 360
    last = coverage_end + overrun_us / 1_000_000
    with netcdf.Dataset(geo.path, "a") as file:
        scan = file["/scan_line_attributes"]
        scan["scan_start_time"][1] = coverage_end - 0.167
        scan["ev_mid_time"][1] = coverage_end - 0.050
        scan["scan_end_time"][1] = last
    pins = (fire, _pin(geo.path, "VNP03IMG"))
    if overrun_us <= 564_000:
        result = _inspect(pins)
        assert result.scans[1].raw["scan_end_time"] == last
        actual_end = result.scans[1].utc_start_mid_end[-1]
        assert (actual_end - result.coverage[1]).total_seconds() == overrun_us / 1_000_000
    else:
        with pytest.raises(ViirsReaderError, match="CLOCK"):
            _inspect(pins)


@pytest.mark.parametrize(
    ("category", "decoded", "reason"),
    [
        (0, 0, None),
        (7, 7, None),
        (8, None, "UNKNOWN_CATEGORY"),
        (254, None, "UNKNOWN_CATEGORY"),
        (255, None, "NETCDF_FILL"),
    ],
)
def test_land_water_categories_preserve_raw_and_distinguish_fill(
    tmp_path, category, decoded, reason
):
    fire, geo = _inputs(tmp_path)
    with netcdf.Dataset(geo.path, "a") as file:
        file["/geolocation_data/land_water_mask"][0, 0] = category
    pair = _inspect((fire, _pin(geo.path, "VNP03IMG")))
    for cell in (
        next(iter_viirs_detections(pair)).cell,
        read_viirs_native_cell(pair, row=0, sample=0),
    ):
        actual = cell.geolocation["land_water_mask"]
        assert (actual.raw, actual.value, actual.missing_reason) == (
            category,
            decoded,
            reason,
        )
        assert cell.observation_opportunity == "UNKNOWN"
