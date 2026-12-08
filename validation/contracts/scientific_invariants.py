"""Offline graph and evidence checks. Input bundles must first pass structural validation."""

import copy
import csv
import hashlib
import io
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import rfc8785
from identity_vectors import parse_input

ROOT = Path(__file__).resolve().parents[2]
PRODUCT_KEYS = [
    "data_origin",
    "source_namespace",
    "instrument",
    "platform",
    "product_code",
    "processing_level",
    "collection",
    "processing_version",
    "processing_mode",
]
RECIPE_KEYS = [
    "schema_version",
    "data_origin",
    "purpose",
    "config_id",
    "manifest",
    "inputs",
    "algorithm_versions",
    "source_commit",
    "dependency_versions",
    "random_seeds",
    "execution_parameters",
]


def digest(content):
    return hashlib.sha256(content).hexdigest()


def key(prefix, *values):
    return prefix + ":" + digest(rfc8785.dumps([prefix, "1", *values]))


def without(row, field):
    return {k: v for k, v in row.items() if k != field}


def index(records, field):
    by_id = {r[field]: r for r in records}
    assert len(by_id) == len(records), f"duplicate {field}"
    return by_id


def utc(value):
    return datetime.fromisoformat(value)


def check_acquisition(stamp):
    value = stamp["utc"]
    if value is not None:
        instant = utc(value)
        assert value.endswith("Z")
        precision = stamp["precision"]
        if precision == "DAY":
            assert (instant.hour, instant.minute) == (0, 0)
        if precision in {"DAY", "MINUTE"}:
            assert instant.second == 0
        if precision in {"DAY", "MINUTE", "SECOND"}:
            assert instant.microsecond == 0
        if precision == "MILLISECOND":
            assert instant.microsecond % 1000 == 0
    if "interval" in stamp:
        interval = stamp["interval"]
        start, end = utc(interval["start_utc"]), utc(interval["end_utc"])
        assert start < end
        if value is not None and interval["basis"] != "TIMESTAMP_PRECISION":
            assert start <= instant < end


def check_missing(row):
    """Resolve relative reason pointers; each present null needs a reason."""
    reasons = row["missing_reasons"]
    for pointer in reasons:
        value = row
        tokens = [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]
        for part in tokens[:-1]:
            value = value[int(part)] if isinstance(value, list) else value[part]
        assert isinstance(value, dict) and value.get(tokens[-1]) is None, pointer

    def visit(value, path):
        if value is None:
            assert path in reasons, path
        elif isinstance(value, dict):
            if "missing_reasons" in value:
                check_missing(value)
            else:
                for k, child in value.items():
                    visit(child, path + "/" + k.replace("~", "~0").replace("/", "~1"))
        elif isinstance(value, list):
            for i, child in enumerate(value):
                visit(child, path + "/" + str(i))

    for k, child in row.items():
        if k != "missing_reasons":
            visit(child, "/" + k)


def check_graph(b, artifacts):
    assets = index(b["raw_assets"], "asset_id")
    products = index(b["products"], "descriptor_id")
    records = index(b["source_records"], "record_id")
    obs = index(b["observations"], "observation_id")
    runs = index(b["runs"], "run_id")
    configs = index(b["configs"], "config_id")
    geoms = index(b["geometries"], "geometry_id")
    qc = index(b["qc_results"], "qc_id")
    edges = index(b["candidate_associations"], "edge_id")
    index(b["dispositions"], "disposition_id")
    for group in (assets, products, obs, runs, geoms, edges):
        for row in group.values():
            check_missing(row)
    occurrence_ids = set()
    for record in [*assets.values(), *products.values(), *obs.values(), *runs.values()]:
        assert record["data_origin"] == b["data_origin"]
    for a in assets.values():
        raw = artifacts[a["locator"]].encode()
        assert a["size_bytes"] == len(raw) and a["sha256"] == digest(raw)
        assert a["asset_id"] == "asset:" + a["sha256"]
    for p in products.values():
        assert (p["instrument"] == "MODIS") == (p["platform"] in {"TERRA", "AQUA"})
        assert p["product_version_id"] == key("product", *(p[k] for k in PRODUCT_KEYS))
        assert p["descriptor_id"] == key("descriptor", without(p, "descriptor_id"))
    for r in records.values():
        assert r["asset_id"] in assets
        assert r["record_id"] == key("record", r["asset_id"], r["locator"], r["member_key"])
    for o in obs.values():
        rec = records[o["source_record_id"]]
        desc = products[o["descriptor_id"]]
        assert o["observation_id"] == key("obs", desc["product_version_id"], rec["record_id"])
        assert runs[o["ingestion_run_id"]]["purpose"] in {
            "INGESTION",
            "SYNTHETIC_FIXTURE",
        }
        check_acquisition(o["acquisition"])
        if o["position"] is not None:
            assert -180 <= o["position"][0] < 180 and -90 <= o["position"][1] <= 90
        conf = o["native_confidence"]
        if conf and desc.get("confidence_encoding"):
            assert conf["encoding"] == desc["confidence_encoding"]
        for m in o["native_measurements"]:
            mid = key("measurement", o["observation_id"], m["source_key"])
            assert m["measurement_id"] == mid and mid not in occurrence_ids
            occurrence_ids.add(mid)
            if m["value"] is None:
                assert "/value" in m["missing_reasons"]
            else:
                assert "/value" not in m["missing_reasons"]
        if "native_geometry_id" in o:
            g = geoms[o["native_geometry_id"]]
            assert g["quality"] == "NATIVE_CORNERS" and g["observation_id"] == o["observation_id"]
    for g in geoms.values():
        assert g["observation_id"] in obs and g["geometry_id"] == key(
            "geometry", without(g, "geometry_id")
        )
        if "derivation_run_id" in g:
            assert g["derivation_run_id"] in runs
        geom = g["geometry"]
        if geom and geom["type"] in {"Polygon", "MultiPolygon"}:
            polygons = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
            assert all(ring[0] == ring[-1] for polygon in polygons for ring in polygon)
    for q in qc.values():
        assert q["observation_id"] in obs and q["run_id"] in runs
        assert q["qc_id"] == key(
            "qc",
            q["run_id"],
            q["observation_id"],
            q["rule_id"],
            q["rule_version"],
            q.get("purpose"),
        )
    for c in configs.values():
        assert c["config_id"] == key("config", without(c, "config_id"))
        allowed = c["parameters"].get("allowed_geometry_qualities", [])
        assert allowed == sorted(allowed)
        selected = c.get("product_descriptor_ids", [])
        assert selected == sorted(selected) and set(selected) <= products.keys()
        filters = c.get("native_confidence_filters", [])
        assert filters == sorted(filters, key=rfc8785.dumps)
        assert len({(f["descriptor_id"], f["scheme"]) for f in filters}) == len(filters)
        for f in filters:
            assert f["descriptor_id"] in products
            if f["operator"] == "IN_SET":
                assert f["value"] == sorted(f["value"])
    for r in runs.values():
        if r["config_id"] is not None:
            assert r["config_id"] in configs
        assert r["recipe_id"] == key("recipe", {k: r[k] for k in RECIPE_KEYS if k in r})
        for entry in [r["manifest"], *r["inputs"], *r["outputs"]]:
            assert digest(artifacts[entry["ref"]].encode()) == entry["sha256"]
        timeline = [
            utc(r[k]) for k in ("created_at", "started_at", "finished_at") if r[k] is not None
        ]
        assert timeline == sorted(timeline)
    degree = Counter()
    for e in edges.values():
        endpoints = (e["modis_observation_id"], e["viirs_observation_id"])
        assert [products[obs[i]["descriptor_id"]]["instrument"] for i in endpoints] == [
            "MODIS",
            "VIIRS",
        ]
        c = configs[e["config_id"]]
        assert runs[e["run_id"]]["config_id"] == c["config_id"]
        assert e["algorithm"] == c["algorithm"] and e["algorithm_version"] == c["algorithm_version"]
        assert e["edge_id"] == key("edge", e["run_id"], c["config_id"], *endpoints)
        assert e["association_probability"] is None
        for name, endpoint in zip(
            ("modis_geometry_id", "viirs_geometry_id"), endpoints, strict=True
        ):
            if e.get(name) is not None:
                assert geoms[e[name]]["observation_id"] == endpoint
        times = [obs[i]["acquisition"] for i in endpoints]
        if all(t["utc"] for t in times) and e["acquisition_delta_s"] is not None:
            delta = abs((utc(times[0]["utc"]) - utc(times[1]["utc"])).total_seconds())
            assert e["acquisition_delta_s"] == delta
        if e["outcome"] == "ELIGIBLE":
            assert all(t["utc"] and t["precision"] not in {"UNKNOWN", "DAY"} for t in times)
            assert e["acquisition_delta_s"] <= c["max_acquisition_delta_s"]
            if c["algorithm"] == "HAVERSINE_BASELINE":
                assert all(obs[i]["position"] is not None for i in endpoints)
                assert e["centroid_distance_m"] <= c["parameters"]["max_centroid_distance_m"]
            degree.update((e["run_id"], i) for i in endpoints)
    for d in b["dispositions"]:
        rid, oid = d["run_id"], d["observation_id"]
        assert rid in runs and oid in obs and d["disposition_id"] == key("disposition", rid, oid)
        if d["state"] == "UNMATCHED":
            assert runs[rid]["status"] == "COMPLETED" and obs[oid]["acquisition"]["utc"] is not None
            if configs[runs[rid]["config_id"]]["algorithm"] == "HAVERSINE_BASELINE":
                assert obs[oid]["position"] is not None
        if d["state"] != "AMBIGUOUS":
            assert (degree[rid, oid] > 0) == (d["state"] == "HAS_ELIGIBLE_EDGE")
    for pair in b["identity_assessments"]:
        a, z = pair["first_observation_id"], pair["second_observation_id"]
        assert a in obs and z in obs and a < z
    known_refs = set(artifacts).union(
        assets, products, records, obs, geoms, qc, configs, runs, edges, occurrence_ids
    )
    for row in [
        *geoms.values(),
        *qc.values(),
        *edges.values(),
        *b["identity_assessments"],
    ]:
        for ref in row.get("source_refs", []) + row.get("evidence_refs", []):
            assert ref in known_refs, ref
    for o in obs.values():
        for measurement in o["native_measurements"]:
            # A support key is product-scoped and opaque. A linker needs
            # independently resolvable evidence before consolidating retrievals.
            for ref in measurement.get("retrieval_lineage", []):
                assert ref in known_refs, ref
    return degree


def verify():
    if not __debug__:
        raise RuntimeError("Run without -O")
    examples = ROOT / "contracts/examples"
    b = parse_input((examples / "synthetic_observation_bundle.json").read_text())
    support = parse_input((examples / "synthetic_observation_artifacts.json").read_text())
    artifacts = support["artifacts"]
    degree = check_graph(b, artifacts)
    assert sorted(degree.values()) == [2, 2, 2, 2]
    observations = b["observations"]
    snapshot = rfc8785.dumps(observations)
    assert json.loads(artifacts["fixture:result-observations"]) == observations
    # Raw ID equality cannot certify that a redecoded projection is identical.
    original_by_id = {o["observation_id"]: rfc8785.dumps(o) for o in observations}
    conflict = dict(observations[0], source_detection=False)
    assert original_by_id[conflict["observation_id"]] != rfc8785.dumps(conflict)
    for group, name in (
        ("geometries", "geometry"),
        ("qc_results", "qc"),
        ("candidate_associations", "edges"),
    ):
        assert json.loads(artifacts["fixture:result-" + name]) == b[group]
    assert {m["value"] for o in observations for m in o["native_measurements"]} >= {
        None,
        0,
    }
    for o, r in zip(observations, b["source_records"], strict=True):
        assert o["source_record_id"] == r["record_id"]
        a = next(a for a in b["raw_assets"] if a["asset_id"] == r["asset_id"])
        rows = list(csv.DictReader(io.StringIO(artifacts[a["locator"]])))
        native = rows[r["locator"]["ordinal"] - 1]
        assert r["native_fields"] == native
        assert o["native_confidence"]["raw_value"] == native["confidence"]
        assert o["native_measurements"][0]["raw_value"] == native["frp"]
        assert o["acquisition"]["native_time"] == native["time"]
    first, second = observations[:2]
    assert first["position"] == second["position"] and first["acquisition"] == second["acquisition"]
    assert first["observation_id"] != second["observation_id"]
    probe = support["repeated_ingestion"]
    product = b["products"][0]
    rid = key("record", probe["asset_id"], probe["locator"], probe["member_key"])
    assert key("obs", product["product_version_id"], rid) == probe["expected_observation_id"]
    source = artifacts[b["raw_assets"][0]["locator"]].splitlines(keepends=True)
    for alternate, ordinal in (
        ([source[0], source[1]], 1),
        ([source[0], *source[:0:-1]], len(source) - 1),
    ):
        assert alternate[ordinal] == source[1]
        asset = "asset:" + digest("".join(alternate).encode())
        record = key(
            "record",
            asset,
            dict(probe["locator"], ordinal=ordinal),
            probe["member_key"],
        )
        assert key("obs", product["product_version_id"], record) != probe["expected_observation_id"]
    changed = dict(product, collection="SYNTHETIC_NEXT")
    version = key("product", *(changed[k] for k in PRODUCT_KEYS))
    assert (
        version != product["product_version_id"]
        and key("obs", version, rid) != first["observation_id"]
    )
    config = without(b["configs"][0], "config_id")
    assert key("config", dict(reversed(list(config.items())))) == b["configs"][0]["config_id"]
    assert key("config", dict(config, max_acquisition_delta_s=1801)) != b["configs"][0]["config_id"]
    e = b["candidate_associations"][0]
    assert (
        key(
            "edge",
            "run:00000000-0000-4000-8000-000000000099",
            e["config_id"],
            e["modis_observation_id"],
            e["viirs_observation_id"],
        )
        != e["edge_id"]
    )
    revised = copy.deepcopy(b)
    # Append separately identified derived evidence; validate the amended graph.
    g = dict(revised["geometries"][0], method="fixture-review-2")
    g["geometry_id"] = key("geometry", without(g, "geometry_id"))
    revised["geometries"].append(g)
    q = dict(revised["qc_results"][0], rule_version="fixture-review-2", outcome="UNCERTAIN")
    q["qc_id"] = key(
        "qc",
        q["run_id"],
        q["observation_id"],
        q["rule_id"],
        q["rule_version"],
        q.get("purpose"),
    )
    revised["qc_results"].append(q)
    check_graph(revised, artifacts)
    assert rfc8785.dumps(revised["observations"]) == snapshot
    assert key("obs", product["product_version_id"], rid) == first["observation_id"]
    unknown = {
        "utc": None,
        "precision": "UNKNOWN",
        "provenance": "fixture missing source time",
    }
    check_acquisition(unknown)
    assert first["ingested_at"] != first["acquisition"]["utc"]
    assert "published_at" not in b["raw_assets"][0]
    assert "available_at" not in first
    before_midnight = utc("2000-12-31T23:31:00Z")
    for seconds, eligible in ((1799, True), (1800, True), (1801, False)):
        reported = before_midnight + timedelta(seconds=seconds)
        assert reported.year == 2001
        assert (
            (reported - before_midnight).total_seconds() <= config["max_acquisition_delta_s"]
        ) == eligible

    mutations = [
        ("observations", 0, {"position": [180, 0]}),
        ("observations", 0, {"missing_reasons": {}}),
        (
            "observations",
            0,
            {"missing_reasons": {"/native_qa": "NOT_PROVIDED", "/position": "UNKNOWN"}},
        ),
        (
            "observations",
            0,
            {
                "acquisition": dict(
                    first["acquisition"],
                    interval={
                        "basis": "SOURCE_ACQUISITION",
                        "start_utc": "2000-01-01T00:01:00Z",
                        "end_utc": "2000-01-01T00:00:00Z",
                    },
                )
            },
        ),
        ("observations", 0, {"descriptor_id": "descriptor:" + "0" * 64}),
        ("observations", 1, {"observation_id": first["observation_id"]}),
        (
            "observations",
            0,
            {"acquisition": dict(first["acquisition"], utc="2000-01-01T00:00:30Z")},
        ),
        ("products", 0, {"platform": "NOAA_20"}),
        ("raw_assets", 0, {"sha256": "0" * 64}),
        (
            "candidate_associations",
            0,
            {"viirs_observation_id": first["observation_id"]},
        ),
        ("candidate_associations", 0, {"acquisition_delta_s": 1800}),
        ("dispositions", -1, {"state": "UNMATCHED"}),
        ("identity_assessments", 0, {"second_observation_id": first["observation_id"]}),
    ]
    for group, index_, changes in mutations:
        variant = copy.deepcopy(b)
        variant[group][index_].update(changes)
        try:
            check_graph(variant, artifacts)
        except (AssertionError, KeyError):
            continue
        raise AssertionError((group, index_, changes))
    print(
        f"Scientific graph passed; {len(mutations)} negative mutations rejected. Replay, overlapping queries, revision, ordering, derived changes and temporal boundaries passed."
    )


if __name__ == "__main__":
    verify()
