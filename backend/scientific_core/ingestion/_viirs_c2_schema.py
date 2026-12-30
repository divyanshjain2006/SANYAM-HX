"""Literal schemas for the source-inspected Suomi NPP Collection 2 builds."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Field:
    dtype: str
    units: str | None = None
    fill: int | float | None = None
    limits: tuple[int | float, int | float] | None = None
    packing: tuple[float, float] | None = None
    categories: range | None = None


KELVINS = Field("float32", "kelvins")
DEGREES = Field("float32", "degrees")
RADIANCE = Field("float32", "W/(m^2*sr*μm)")
SPARSE_FIELDS = {
    "FP_AdjCloud": Field("uint16"),
    "FP_AdjWater": Field("uint16"),
    "FP_MAD_DT": KELVINS,
    "FP_MAD_T4": KELVINS,
    "FP_MAD_T5": KELVINS,
    "FP_MeanDT": KELVINS,
    "FP_MeanRad13": RADIANCE,
    "FP_MeanT4": KELVINS,
    "FP_MeanT5": KELVINS,
    "FP_Rad13": RADIANCE,
    "FP_SolAzAng": DEGREES,
    "FP_SolZenAng": DEGREES,
    "FP_T4": KELVINS,
    "FP_T5": KELVINS,
    "FP_ViewAzAng": DEGREES,
    "FP_ViewZenAng": DEGREES,
    "FP_WinSize": Field("uint16"),
    "FP_confidence": Field("uint8"),
    "FP_day": Field("uint8"),
    "FP_latitude": Field("float32"),
    "FP_line": Field("uint16"),
    "FP_longitude": Field("float32"),
    "FP_power": Field("float32", "MW"),
    "FP_sample": Field("uint16"),
}
DENSE_FIELDS = {"fire mask": Field("uint8"), "algorithm QA": Field("uint32", "bit field")}

# The provider stores the scale as a binary32 attribute.
ANGLE_PACKING = (0.009999999776482582, 0.0)
AZIMUTH = Field("int16", "degrees", -32768, (-18000, 18000), ANGLE_PACKING)
ZENITH = Field("int16", "degrees", -32768, (0, 18000), ANGLE_PACKING)
GEO_FIELDS = {
    "latitude": Field("float32", "degrees_north", -999.9000244140625, (-90, 90)),
    "longitude": Field("float32", "degrees_east", -999.9000244140625, (-180, 180)),
    "height": Field("int16", "meters", -32768, (-1000, 10000), (1.0, 0.0)),
    "range": Field("int16", "meters", -32768, (0, 32767), (100.0, 800000.0)),
    "sensor_azimuth": AZIMUTH,
    "sensor_zenith": ZENITH,
    "solar_azimuth": AZIMUTH,
    "solar_zenith": ZENITH,
    "land_water_mask": Field("uint8", fill=255, categories=range(8)),
    "quality_flag": Field("uint8"),
}
TAI93 = Field("float64", "seconds", -999.9, (0, 2_000_000_000))
CLOCK_FIELDS = ("scan_start_time", "ev_mid_time", "scan_end_time")
SCAN_FIELDS = {
    **dict.fromkeys(CLOCK_FIELDS, TAI93),
    "HAM_side": Field("uint8", fill=255, limits=(0, 1)),
    "sensor_mode": Field("uint8", fill=255),
    "scan_quality": Field("int16", fill=-999),
}
CLOCK_LABELS = {
    "scan_start_time": "Scan start time (TAI93)",
    "ev_mid_time": "Earth view mid time (TAI93)",
    "scan_end_time": "Scan end time (TAI93)",
}

# Table 3 guide sentinels. The fire HDF5 creation fill is separate.
GUIDE_ZERO_FILL = frozenset(
    {
        "FP_MAD_DT",
        "FP_MAD_T4",
        "FP_MAD_T5",
        "FP_MeanDT",
        "FP_MeanRad13",
        "FP_MeanT4",
        "FP_MeanT5",
        "FP_Rad13",
        "FP_WinSize",
        "FP_power",
    }
)
ANGLE_PAIRS = {
    "sensor_azimuth": "FP_ViewAzAng",
    "sensor_zenith": "FP_ViewZenAng",
    "solar_azimuth": "FP_SolAzAng",
    "solar_zenith": "FP_SolZenAng",
}

# Exact publicly named source assets from the approved intake. Paths are supplied locally.
SEALED_PAIRS = {
    "A2024001.0700": (
        (
            "VNP14IMG.A2024001.0700.002.2024006105919.nc",
            2546637,
            "7195a508cdb1c70c15a041a7a31e0b13b89887726732a2b7e0dbd264ee6ebc21",
        ),
        (
            "VNP03IMG.A2024001.0700.002.2024006073605.nc",
            180012329,
            "58419399d70ef30d1474415cc676181caa54fe5810a31b5fe533be07ebba3b18",
        ),
    ),
    "A2024001.1930": (
        (
            "VNP14IMG.A2024001.1930.002.2024006110010.nc",
            839937,
            "1557182f6c54bdc32acdb293fd72b42f8286714506c5a6cc1ae1db051d7e574c",
        ),
        (
            "VNP03IMG.A2024001.1930.002.2024006075000.nc",
            173683238,
            "374f4a31a63c035aef4b4236744416392e6f0e65b22bdb848cc1ba77cd4a2081",
        ),
    ),
}
INTAKE_SHA256 = "2dfc0262717eec94e0e1d94bb983279cf5b8384bcf3dd476bd51789549274010"
