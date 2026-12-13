"""Contract-level ALG-01 checks for the proposed Track A handoff, using artificial rows."""

import csv
import io
from collections import Counter
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import pytest
from alg01_fixtures import artifact, run_id, synthetic_payload, utc_label
from alg01_reference import exhaustive
from scientific_core import ScientificBundle, ScientificError, haversine_configuration, identity
from scientific_core.matching.baseline import (
    ALGORITHM_VERSION,
    REFERENCE_RADIUS_M,
    run_baseline,
    sensitivity_grid,
)

pytestmark = pytest.mark.scientific

# Synthetic labels, coordinates, times and values exercise the proposed study shape.
# They communicate no claim about a real collection, retrieval, platform or day.
STREAMS = (
    ("MODIS", "TERRA", "STANDARD", [("75", 0, "TRUE", "0"), ("75", 0, "FALSE", "8")]),
    ("MODIS", "AQUA", "STANDARD", [("75.006", 0, "TRUE", "2")]),
    ("VIIRS", "SUOMI_NPP", "STANDARD", [("75.003", 60, "TRUE", "")]),
    ("VIIRS", "NOAA_20", "STANDARD", [("75.01", 600, "TRUE", "-1"), ("75", 86_400, "TRUE", "3")]),
    ("MODIS", "TERRA", "NRT", [("75", 0, "TRUE", "4")]),
    ("VIIRS", "NOAA_21", "NRT", [("75.001", 0, "TRUE", "5")]),
)


def _measurement(obs_id, source_id, token):
    if token == "":
        value, status, reason = None, "MISSING", "NOT_PROVIDED"
    elif token == "-1":
        value, status, reason = None, "INVALID", "INVALID"
    else:
        value, status, reason = int(token), "VALID", None
    return {
        "measurement_id": identity.measurement_id(obs_id, "frp"),
        "source_key": "frp",
        "quantity": "FRP",
        "raw_value": token,
        "value": value,
        "unit": "MW",
        "validity": status,
        "missing_reasons": {"/value": reason} if reason else {},
        "retrieval_lineage": [source_id],
    }


@pytest.fixture(scope="module")
def handoff_bundle():
    data, artifacts = synthetic_payload([])
    data["fixture_note"] = "SYNTHETIC Track A compatibility fixture. No satellite observations."
    templates = {row["instrument"]: row for row in data["products"]}
    data["products"] = []
    ingest = data["runs"][0]
    ingest["created_at"] = ingest["started_at"] = ingest["finished_at"] = "2024-01-06T00:00:00Z"
    ingest["algorithm_versions"] = {"alg01_track_a_synthetic_decoder": "1"}
    start = datetime(2024, 1, 1, tzinfo=UTC)

    for sensor, platform, mode, samples in STREAMS:
        product = deepcopy(templates[sensor])
        product.pop("descriptor_id")
        product.update(
            source_namespace="alg01-track-a-synthetic",
            platform=platform,
            processing_mode=mode,
            collection="fixture-collection",
            processing_version="fixture-v1",
            missing_reasons={},
        )
        product["product_version_id"] = identity.product_version_id(product)
        product["descriptor_id"] = identity.descriptor_id(product)
        data["products"].append(product)
        native_rows = [
            {
                "platform": platform,
                "mode": mode,
                "longitude": longitude,
                "latitude": "27",
                "acquisition_utc": utc_label(start + timedelta(seconds=seconds)),
                "detection": detection,
                "frp": frp,
            }
            for longitude, seconds, detection, frp in samples
        ]
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=tuple(native_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(native_rows)
        content = stream.getvalue().encode()
        asset_id = identity.asset_id(content)
        locator = f"alg01-track-a-synthetic:{platform}-{mode}.csv"
        asset_hash = sha256(content).hexdigest()
        artifacts[locator] = content
        data["raw_assets"].append(
            {
                "asset_id": asset_id,
                "data_origin": "SYNTHETIC",
                "source_namespace": product["source_namespace"],
                "locator": locator,
                "sha256": asset_hash,
                "size_bytes": len(content),
                "media_type": "text/csv",
                "missing_reasons": {},
            }
        )
        ingest["inputs"].append({"ref": locator, "sha256": asset_hash})
        for ordinal, native in enumerate(native_rows, 1):
            row_locator = {"kind": "CSV", "ordinal": ordinal, "dialect_id": "alg01-track-a-v1"}
            source_id = identity.record_id(asset_id, row_locator, "record")
            obs_id = identity.observation_id(product["product_version_id"], source_id)
            data["source_records"].append(
                {
                    "record_id": source_id,
                    "asset_id": asset_id,
                    "locator": row_locator,
                    "member_key": "record",
                    "native_fields": native,
                }
            )
            data["observations"].append(
                {
                    "schema_version": "0.1.0",
                    "identity_version": "1",
                    "data_origin": "SYNTHETIC",
                    "observation_id": obs_id,
                    "descriptor_id": product["descriptor_id"],
                    "source_record_id": source_id,
                    "ingestion_run_id": ingest["run_id"],
                    "ingested_at": ingest["finished_at"],
                    "acquisition": {
                        "utc": native["acquisition_utc"],
                        "precision": "MINUTE",
                        "provenance": "Artificial minute label",
                    },
                    "native_position": {
                        "longitude_raw": native["longitude"],
                        "latitude_raw": native["latitude"],
                        "crs": "OGC:CRS84",
                        "unit": "degree",
                    },
                    "position": [float(native["longitude"]), float(native["latitude"])],
                    "standard_position_provenance": "Artificial CRS84 detection centre",
                    "source_detection": native["detection"] == "TRUE",
                    "native_measurements": [_measurement(obs_id, source_id, native["frp"])],
                    "native_confidence": None,
                    "native_qa": None,
                    "missing_reasons": {
                        "/native_confidence": "NOT_PROVIDED",
                        "/native_qa": "NOT_PROVIDED",
                        "/native_geometry_id": "UNSUPPORTED_PRODUCT",
                    },
                }
            )

    ingest["manifest"] = artifact(artifacts, "alg01-synthetic:manifest", ingest["inputs"])
    ingest["outputs"] = [artifact(artifacts, "alg01-synthetic:observations", data["observations"])]
    ingest["recipe_id"] = identity.recipe_id(ingest)
    return ScientificBundle(data, artifacts)


def _scope(bundle, mode):
    return [
        row["descriptor_id"] for row in bundle.data["products"] if row["processing_mode"] == mode
    ]


def _config(descriptor_ids):
    return haversine_configuration(
        earth_radius_m=REFERENCE_RADIUS_M,
        algorithm_version=ALGORITHM_VERSION,
        product_descriptor_ids=descriptor_ids,
    )


def _pair_ids(result):
    return {
        (edge["modis_observation_id"], edge["viirs_observation_id"])
        for edge in result.candidate_associations
    }


def test_standard_products_and_frp_survive_matching(handoff_bundle):
    approved = handoff_bundle.to_dict()
    scope = _scope(handoff_bundle, "STANDARD")
    result = run_baseline(handoff_bundle, _config(scope), run_id=run_id(70))
    by_state = Counter(row["state"] for row in result.dispositions)
    assert by_state == {"AMBIGUOUS": 4, "UNMATCHED": 1, "NOT_EVALUATED": 3}
    assert len(_pair_ids(result)) == 4
    assert set(result.provenance["configuration"]["product_descriptor_ids"]) == set(scope)
    endpoints = {endpoint for pair in _pair_ids(result) for endpoint in pair}
    joined = {}
    for identifier in endpoints:
        observation = handoff_bundle.records[identifier].data
        descriptor = handoff_bundle.records[observation["descriptor_id"]].data
        source = handoff_bundle.records[observation["source_record_id"]].data
        measurement = observation["native_measurements"][0]
        assert descriptor["processing_mode"] == source["native_fields"]["mode"] == "STANDARD"
        assert descriptor["platform"] == source["native_fields"]["platform"]
        assert descriptor["collection"] == "fixture-collection"
        assert descriptor["processing_version"] == "fixture-v1"
        assert identifier == identity.observation_id(
            descriptor["product_version_id"], source["record_id"]
        )
        assert measurement["raw_value"] == source["native_fields"]["frp"]
        assert "native_geometry_id" not in observation
        joined[descriptor["platform"]] = (
            measurement["raw_value"],
            measurement["value"],
            measurement["unit"],
            measurement["validity"],
            measurement["missing_reasons"].get("/value"),
        )
    assert joined == {
        "TERRA": ("0", 0, "MW", "VALID", None),
        "AQUA": ("2", 2, "MW", "VALID", None),
        "SUOMI_NPP": ("", None, "MW", "MISSING", "NOT_PROVIDED"),
        "NOAA_20": ("-1", None, "MW", "INVALID", "INVALID"),
    }
    assert handoff_bundle.to_dict() == approved
    assert Counter(
        row["reason_codes"] for row in result.dispositions if row["state"] == "NOT_EVALUATED"
    ) == {("SOURCE_NON_DETECTION",): 1, ("OUTSIDE_PRODUCT_SCOPE",): 2}


def test_nrt_only_and_no_rows_do_not_substitute_for_standard(handoff_bundle):
    data, artifacts = handoff_bundle.to_dict(), handoff_bundle.artifacts
    standard, nrt = (_scope(handoff_bundle, mode) for mode in ("STANDARD", "NRT"))
    data["observations"] = [row for row in data["observations"] if row["descriptor_id"] in nrt]
    bundle = ScientificBundle(data, artifacts)
    excluded = run_baseline(bundle, _config(standard), run_id=run_id(71))
    assert not excluded.candidate_associations
    assert len(excluded.dispositions) == 2
    assert {(row["state"], row["reason_codes"]) for row in excluded.dispositions} == {
        ("NOT_EVALUATED", ("OUTSIDE_PRODUCT_SCOPE",))
    }
    nrt_result = run_baseline(bundle, _config(nrt), run_id=run_id(72))
    assert len(nrt_result.candidate_associations) == 1
    all_results = run_baseline(handoff_bundle, _config(None), run_id=run_id(74))
    assert _pair_ids(nrt_result) < _pair_ids(all_results)

    data["observations"] = []
    empty = run_baseline(ScientificBundle(data, artifacts), _config(standard), run_id=run_id(73))
    assert empty.candidate_associations == empty.dispositions == ()
    assert set(empty.to_dict()) == {"candidate_associations", "dispositions", "provenance"}


def test_stream_identity_and_explicit_scope_validation(handoff_bundle):
    data = handoff_bundle.to_dict()
    standard = _scope(handoff_bundle, "STANDARD")
    assert _config(standard).identifier == _config(list(reversed(standard))).identifier
    with pytest.raises(ScientificError):
        _config([])
    with pytest.raises(ScientificError):
        _config([standard[0], standard[0]])
    with pytest.raises(ScientificError, match="both instruments"):
        run_baseline(handoff_bundle, _config(standard[:1]), run_id=run_id(74))

    terra = [row for row in data["products"] if row["platform"] == "TERRA"]
    assert len({row["product_version_id"] for row in terra}) == 2
    # Holding the source record fixed isolates mode in the identity preimage.
    source_id = data["observations"][0]["source_record_id"]
    assert (
        len({identity.observation_id(row["product_version_id"], source_id) for row in terra}) == 2
    )
    # Relabeling an actual record without changing its ID fails admission.
    data["observations"][0]["descriptor_id"] = terra[1]["descriptor_id"]
    with pytest.raises(ScientificError, match="Observation identity"):
        ScientificBundle(data, handoff_bundle.artifacts)


@pytest.mark.parametrize("validity", ["MISSING", "INVALID"])
def test_unavailable_frp_cannot_be_encoded_as_zero(handoff_bundle, validity):
    payload = handoff_bundle.to_dict()
    for row in payload["observations"]:
        measurement = row["native_measurements"][0]
        if measurement["validity"] == validity:
            measurement["value"] = 0
            measurement["missing_reasons"] = {}
    with pytest.raises(ScientificError):
        ScientificBundle(payload, handoff_bundle.artifacts)


def test_all_sensitivity_configurations_with_standard_scope_match_exhaustive(handoff_bundle):
    standard = _scope(handoff_bundle, "STANDARD")
    config = _config(standard)
    reference = handoff_bundle.to_dict()
    reference["observations"] = [
        row for row in reference["observations"] if row["descriptor_id"] in standard
    ]
    run_ids = [run_id(80 + index) for index in range(16)]
    results = list(sensitivity_grid(handoff_bundle, config, run_ids=run_ids))
    reordered = handoff_bundle.to_dict()
    for key in ("products", "observations", "raw_assets", "source_records"):
        reordered[key].reverse()
    assert results == list(
        sensitivity_grid(
            ScientificBundle(reordered, handoff_bundle.artifacts), config, run_ids=run_ids
        )
    )

    sets = {}
    for result in results:
        settings = result.provenance["configuration"]
        distance = settings["parameters"]["max_centroid_distance_m"]
        seconds = settings["max_acquisition_delta_s"]
        expected = exhaustive(reference, REFERENCE_RADIUS_M, distance, seconds)
        assert _pair_ids(result) == expected.keys()
        for edge in result.candidate_associations:
            distance_m, delta_s = expected[
                edge["modis_observation_id"], edge["viirs_observation_id"]
            ]
            assert edge["centroid_distance_m"] == pytest.approx(distance_m, abs=2e-8, rel=0)
            assert edge["acquisition_delta_s"] == delta_s
        sets[distance, seconds] = _pair_ids(result)
    assert len(sets) == 16
    assert len(sets[2000, 1800]) == 4
    for (distance, time), pairs in sets.items():
        for (wider_distance, wider_time), wider_pairs in sets.items():
            if distance <= wider_distance and time <= wider_time:
                assert pairs <= wider_pairs


@pytest.mark.parametrize("include_nrt", [False, True], ids=("standard", "mixed"))
def test_descriptor_permutation_replays_the_canonical_result(handoff_bundle, include_nrt):
    descriptor_ids = sorted(
        _scope(handoff_bundle, "STANDARD") + (_scope(handoff_bundle, "NRT") if include_nrt else [])
    )
    configs = [_config(descriptor_ids), _config(list(reversed(descriptor_ids)))]
    assert configs[0].identifier == configs[1].identifier
    assert configs[0].data["product_descriptor_ids"] != configs[1].data["product_descriptor_ids"]
    attempt = run_id(7201)
    output = [run_baseline(handoff_bundle, config, run_id=attempt) for config in configs]
    pairs = [identity.canonical_bytes(result.to_dict()) for result in output]
    assert pairs[0] == pairs[1]
    assert sha256(pairs[0]).hexdigest() == sha256(pairs[1]).hexdigest()
    assert output[0].provenance["configuration"]["product_descriptor_ids"] == tuple(descriptor_ids)
    assert output[1].provenance["run_id"] == attempt

    grid_ids = [run_id(i) for i in range(80, 96)]
    grids = [
        identity.canonical_bytes(
            [result.to_dict() for result in sensitivity_grid(handoff_bundle, cfg, run_ids=grid_ids)]
        )
        for cfg in configs
    ]
    assert grids[0] == grids[1]

    different_scope = _config(descriptor_ids[1:])
    different_result = run_baseline(handoff_bundle, different_scope, run_id=attempt)
    assert different_scope.identifier != configs[0].identifier
    assert identity.canonical_bytes(different_result.to_dict()) != pairs[0]

    different_attempt = run_baseline(handoff_bundle, configs[0], run_id=run_id(7202))
    assert different_attempt.provenance["configuration"] == output[0].provenance["configuration"]
    assert _pair_ids(different_attempt) == _pair_ids(output[0])
    assert {row["edge_id"] for row in different_attempt.candidate_associations}.isdisjoint(
        row["edge_id"] for row in output[0].candidate_associations
    )
    assert identity.canonical_bytes(different_attempt.to_dict()) != pairs[0]
