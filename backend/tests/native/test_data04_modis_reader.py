"""Explicit pinned Linux acceptance against the four sealed MODIS pairs."""

import json
import os
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import pytest

from scientific_core.ingestion.modis import VerifiedModisPair, open_c61_pair
from scientific_core.provenance import verify_bytes

pytestmark = pytest.mark.live_data

_MANIFEST_SHA = "2dfc0262717eec94e0e1d94bb983279cf5b8384bcf3dd476bd51789549274010"
_FIXTURES_SHA = "22ef9844fde336e60113e81c614f7e6e56e1659ab32c7653ab712793df33d120"


def test_four_frozen_pairs():
    if os.environ.get("SANYAM_DATA04_NATIVE") != "1":
        pytest.skip("DATA-04 native execution requires SANYAM_DATA04_NATIVE=1.")
    manifest = Path(os.environ["SANYAM_DATA04_MANIFEST"])
    library = Path(os.environ["SANYAM_DATA04_HDF4_LIB"])
    fixtures = Path(os.environ["SANYAM_DATA04_FIXTURES"]).read_bytes()
    verify_bytes(fixtures, _FIXTURES_SHA)
    verified = json.loads(fixtures)
    relocated = os.environ.get("SANYAM_DATA04_ASSET_DIR")
    totals = Counter()

    for case in verified["source_bound_cases"]:
        # Original absolute paths are recorded in the manifest. A local Linux
        # copy can supply explicit paths while preserving each exact file name.
        fire, geo = (Path(item["path"]).name for item in case["file_pairs"])
        spec = VerifiedModisPair(
            manifest,
            _MANIFEST_SHA,
            fire,
            library,
            Path(relocated) / fire if relocated else None,
            Path(relocated) / geo if relocated else None,
        )
        with open_c61_pair(spec) as granule:
            for role, digests in case["independent_payload_sha256_big_endian"].items():
                for name, expected in digests.items():
                    assert granule.payload_sha256(role, name) == expected
                    totals["sds"] += 1
            assert granule.metadata["shape"] == tuple(case["shape"])
            assert granule.metadata["fire_count"] == case["expected_firepix"]
            assert granule.metadata["class_0_count"] == case["native_mask_counts"][0]
            totals["class_0"] += granule.metadata["class_0_count"]
            assert "2 not processed (obsolete)" in granule.metadata["mask_legend"]

            metadata = granule.metadata
            for role, source, version in (
                ("fire", "ProcessVersionNumber", "6.2.3"),
                ("geolocation", "CoreMetadata.0:LOCALVERSIONID", "6.0.4"),
            ):
                asset = metadata[role]
                assert asset["producer"]["process_version"] == version
                assert asset["producer"]["process_version_source"] == source
                assert asset["manifest_process_version"] == version
                assert asset["process_version_verification"] == "VERIFIED_AGREEMENT"

            mask_counts = Counter()
            examples = defaultdict(list)
            for pixel in case["pixels"]:
                examples[pixel["scan_index"]].append(pixel)
            previous_centre = None
            for scan_index in range(granule.metadata["scan_count"]):
                scan = granule.read_scan(scan_index)
                assert scan.start_clock.status == scan.centre_clock.status == "AVAILABLE"
                assert scan.start_clock.raw_tai93 <= scan.centre_clock.raw_tai93
                if previous_centre is not None:
                    assert previous_centre < scan.start_clock.raw_tai93
                previous_centre = scan.centre_clock.raw_tai93
                assert scan.status == "COMPLETE_FRAME_COUNT"
                assert scan.native_scan_number == scan_index + 1
                assert scan.geolocation_raw["L1 scan quality"][0] == 1
                mask_counts.update(scan.fire_raw["fire mask"])
                for pixel in examples[scan_index]:
                    row, sample = pixel["detector_row_in_file_scan"], pixel["sample"]
                    offset = row * case["shape"][1] + sample
                    assert scan.fire_raw["fire mask"][offset] == pixel["mask"]
                    assert scan.fire_qa(row, sample)["qa_raw_uint32"] == pixel["qa_uint32"]
                    assert scan.fire_qa(row, sample)["mask_state"] == pixel["expected_mask_meaning"]
                    for field, value in pixel["geo_raw"].items():
                        assert scan.geolocation_value(field, row, sample)["raw"] == value
                    assert scan.native_scan_number == pixel["scan_number_native"]
                    assert scan.start_clock.raw_tai93 == pixel["scan_raw_tai93"]
                    assert scan.frames == pixel["ev_frames"]
                    assert list(scan.geolocation_raw["L1 scan quality"]) == pixel["l1_scan_quality"]
                    assert (
                        list(scan.geolocation_raw["Geo scan quality"]) == pixel["geo_scan_quality"]
                    )
            assert [mask_counts[i] for i in range(10)] == case["native_mask_counts"]

            rows = list(granule.iter_fire_pixels())
            for actual, expected in zip(rows, case["sparse_fire_records"], strict=True):
                assert actual["provenance"]["sparse_ordinal"] == expected["sparse_ordinal"]
                assert actual["provenance"]["line"] == expected["FP_line"]
                assert actual["provenance"]["sample"] == expected["FP_sample"]
                assert actual["centre"]["lon_lat"] == (
                    expected["FP_longitude"],
                    expected["FP_latitude"],
                )
                assert actual["qualified_frp"] is actual["pixel_time"] is None
                for key, value in expected.items():
                    if key.startswith("FP_"):
                        assert actual["native_fields"][key]["raw"] == value
                totals["sparse"] += 1
            first = granule.read_scan(0)
            last = granule.read_scan(granule.metadata["scan_count"] - 1)
            # HDF float64 preserves more than microsecond serialization precision.
            for actual, expected in (
                (first.start_clock.civil_utc, case["scan_start_first_utc"]),
                (last.start_clock.civil_utc, case["scan_start_last_utc"]),
            ):
                delta = datetime.fromisoformat(actual) - datetime.fromisoformat(expected)
                assert abs(delta.total_seconds()) <= 1e-6
            if fire.startswith("MOD14.A2024001.1620"):
                assert last.start_relative_to_granule == "AT_OR_AFTER_NOMINAL_END"
                assert last.start_clock.utc == "2024-01-01T16:25:00.206467Z"

    assert totals == {"sds": 161, "sparse": 101, "class_0": 9}
