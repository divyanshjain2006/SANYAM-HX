"""Regression coverage for the four independently reproduced BE-01 findings."""

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256

import pytest
import test_be01_execution as baseline
from test_application_http import call
from test_be01_execution import (
    DATASET,
    METHOD,
    FixtureOutput,
    method,
    platform_receipt,
    qualified,
    submit,
    successful_receipt,
    synthetic_fingerprint,
    track_a_handoff,
)

from backend.app.api.application import create_app
from backend.app.persistence.sqlite import StateConflict
from backend.app.services.execution import AssociationOutput, ScientificCoreAdapter
from backend.app.services.pagination import Pages
from backend.scientific_core import Record, ScientificBundle, ScientificError, parse_json
from backend.scientific_core.identity import canonical_bytes, config_id, edge_id

pytestmark = pytest.mark.integration
provision = baseline.provision


def _rewrite_manifest(bundle, acquisition, mutate):
    artifacts = dict(bundle.artifacts)
    ref = acquisition.manifest["ref"]
    manifest = parse_json(artifacts[ref])
    mutate(manifest)
    artifacts[ref] = canonical_bytes(manifest)
    acquisition = replace(
        acquisition, manifest={"ref": ref, "sha256": sha256(artifacts[ref]).hexdigest()}
    )
    return ScientificBundle(bundle.to_dict(), artifacts), acquisition


@pytest.mark.parametrize(
    "edit",
    [
        lambda m: m["receipts"][1].update(asset=None),
        lambda m: m["receipts"][1].update(row_counts=None),
        lambda m: m["receipts"][1].update(structurally_valid=False, asset=None, row_counts=None),
        lambda m: m["receipts"][1]["row_counts"].update(accepted=2, excluded=1),
        lambda m: m["receipts"].append(deepcopy(m["receipts"][1])),
        lambda m: m["receipts"].pop(1),
        lambda m: m["receipts"][1]["asset"].update(locator="../fixture.csv"),
        lambda m: m["receipts"][1]["asset"].update(locator="fixture:unknown"),
        lambda m: m["receipts"][1]["rows"][0]["locator"].update(logical_record_ordinal=2),
        lambda m: m["receipts"][1]["response"].update(status=206),
        lambda m: m["receipts"][1]["response"].update(body_complete=False),
        lambda m: m["receipts"][1]["request"].update(source="OTHER"),
        lambda m: m["receipts"][1]["request"].update(region_crs84=[0, 0, 1, 1]),
        lambda m: m["receipts"][1].update(disposition="UNATTEMPTED"),
        lambda m: m["request_counts"].update(attempted=2),
        lambda m: m["platforms"][0]["dates"][0].update(coverage="KNOWN_MISSING_DAY"),
        lambda m: m["platforms"][0]["dates"].clear(),
        lambda m: m.update(request_execution="INCOMPLETE_REQUEST_EXECUTION"),
        lambda m: m.update(acquisition_scope="FAILED_ACQUISITION"),
        lambda m: m.update(acquisition_scope="REFUSED"),
    ],
    ids=[
        "missing-asset",
        "missing-row-counts",
        "review-reproduction",
        "invalid-partition",
        "duplicate-slot",
        "missing-slot",
        "path-reference",
        "unknown-reference",
        "wrong-ordinal",
        "partial-http-response",
        "incomplete-body",
        "wrong-source",
        "wrong-request-region",
        "unattempted-slot",
        "invalid-totals",
        "coverage-gap",
        "missing-scope-day",
        "false-completeness",
        "failed",
        "refused",
    ],
)
def test_invalid_acquisition_cannot_register_or_admit(provision, edit):
    store, detail, bundle, acquisition, decision = track_a_handoff(provision)
    bundle, acquisition = _rewrite_manifest(bundle, acquisition, edit)
    dataset = detail["item"]["id"]
    with pytest.raises((ValueError, ScientificError)):
        store.register(detail, bundle, acquisition=acquisition)
    with pytest.raises(ValueError):
        store.qualify(dataset, METHOD, decision)
    response = submit(create_app(store=store, methods=[method()]), provision[-1], dataset=dataset)
    assert (response.status_code, response.json()["code"]) == (404, "NOT_FOUND")
    assert store.pending(10) == ()


def test_valid_empty_acquisition_is_durable_and_cannot_run_without_geometry(provision):
    store, detail, bundle, acquisition, _ = track_a_handoff(provision)
    graph = bundle.to_dict()
    for name, value in graph.items():
        if isinstance(value, list) and name not in {"products"}:
            graph[name] = []
    empty = ScientificBundle(graph, dict(bundle.artifacts))

    def zero(manifest):
        counts = dict.fromkeys(("parsed", "accepted", "quarantined", "excluded"), 0)
        for i, slot in enumerate(acquisition.slots[1:], 1):
            # Header-only responses are retained in the handoff even when the graph has no assets.
            ref = "fixture:be01-empty-area"
            data = empty_bytes[ref]
            digest = sha256(data).hexdigest()
            asset = {
                "locator": ref,
                "size_bytes": len(data),
                "sha256": digest,
                "asset_id": "asset:" + digest,
                "data_origin": "SYNTHETIC",
            }
            manifest["receipts"][i] = successful_receipt(slot, asset, [], counts)
            manifest["platforms"][i - 1] = platform_receipt(slot, "ZERO_RETURNED_ROWS")
        manifest["area_row_counts"] = counts

    empty_bytes = {"fixture:be01-empty-area": b"latitude,longitude\n"}
    empty = ScientificBundle(empty.to_dict(), dict(empty.artifacts) | empty_bytes)
    empty, acquisition = _rewrite_manifest(empty, acquisition, zero)
    decision_ref = "fixture:be01-synthetic-qualification"
    decision = parse_json(empty.artifacts[decision_ref])
    decision["acquisition_manifest_sha256"] = acquisition.manifest["sha256"]
    decision_bytes = canonical_bytes(decision)
    empty = ScientificBundle(
        empty.to_dict(), dict(empty.artifacts) | {decision_ref: decision_bytes}
    )
    receipt = store.register(detail, empty, acquisition=acquisition)
    dataset = detail["item"]["id"]
    assert receipt["acquisition_scope"] == "COMPLETE_RESPONSE_SET"
    assert not store.dataset(dataset, "SYNTHETIC").observations
    assert store.publication(dataset)["row_counts"]["parsed"] == 0
    store.qualify(
        dataset, METHOD, {"ref": decision_ref, "sha256": sha256(decision_bytes).hexdigest()}
    )
    response = submit(create_app(store=store, methods=[method()]), provision[-1], dataset=dataset)
    assert (response.status_code, response.json()["code"]) == (422, "MISSING_REQUIRED_GEOMETRY")


def test_legacy_acquisition_qualification_is_visible_as_evidence_but_cannot_execute(provision):
    store, detail, bundle, acquisition, decision = track_a_handoff(provision)
    dataset = detail["item"]["id"]
    store.register(detail, bundle, acquisition=acquisition)
    store.qualify(dataset, METHOD, decision)
    with store.transaction(write=True) as db:
        db.execute("DROP TRIGGER immutable_dataset_publication_update")
        db.execute("UPDATE dataset_publications SET payload=json_remove(payload, '$.projection')")
    assert store.publication(dataset)
    assert store.qualification(dataset, METHOD) is None
    assert (dataset, *METHOD) not in store.qualified_synthetic()
    with pytest.raises(ValueError):
        store.qualify(dataset, METHOD, decision)
    response = submit(create_app(store=store, methods=[method()]), provision[-1], dataset=dataset)
    assert (response.status_code, response.json()["code"]) == (409, "CAPABILITY_UNAVAILABLE")


def _claimed(provision):
    _, store, worker, _, config = qualified(provision)
    attempt = worker.admit(DATASET, config, None, "corrected-completion-key")["run_id"]
    worker._state(worker._attempt(attempt), "PLANNED", "RUNNING")
    view = store.run(attempt)
    inputs = store.inputs(DATASET)
    result = FixtureOutput().execute(
        inputs,
        Record("AssociationConfig", config),
        attempt,
        tuple(sorted(row["observation_id"] for row in inputs.data["observations"])),
    )
    return store, view, result


def _assert_no_publication(store, attempt):
    assert store.run(attempt)["run"]["status"] == "RUNNING"
    assert store.run(attempt)["summary"] is None
    assert not store.results("listAssociations", attempt)
    assert len(store.results("listEvidence", attempt)) == 1
    with store.transaction() as db:
        assert not db.execute("SELECT ref FROM run_artifacts WHERE run_id=?", (attempt,)).fetchall()


@pytest.mark.parametrize("edges_in_rows", [True, False])
@pytest.mark.parametrize("checksum_matches", [True, False])
def test_independent_artifacts_and_summary_cannot_enter_completion(
    provision, edges_in_rows, checksum_matches
):
    store, view, output = _claimed(provision)
    attempt = view["run"]["run_id"]
    finished = view["run"]["started_at"]
    view["run"].update(status="COMPLETED", finished_at=finished)
    view["run"]["missing_reasons"].pop("/finished_at")
    ref = f"{attempt}:associations"
    contradictory = canonical_bytes([] if edges_in_rows else output.associations)
    view["run"]["outputs"] = [
        {"ref": ref, "sha256": sha256(contradictory).hexdigest() if checksum_matches else "0" * 64}
    ]
    view["summary"] = {"association_count": 777}
    rows = {
        "listAssociations": output.associations if edges_in_rows else [],
        "listDispositions": output.dispositions,
    }
    with pytest.raises(ValueError, match="single validated publication"):
        store.transition("RUNNING", view)
    with pytest.raises(TypeError, match="unexpected keyword"):
        store.transition("RUNNING", view, rows=rows, artifacts={ref: contradictory})
    _assert_no_publication(store, attempt)


@pytest.mark.parametrize(
    "bad", ["dispositions", "duplicate", "edge_id", "config", "attempt", "endpoint"]
)
def test_complete_validates_scientific_graph_inside_repository(provision, bad):
    store, view, output = _claimed(provision)
    attempt = view["run"]["run_id"]
    edges, dispositions = output.associations, output.dispositions
    if bad == "dispositions":
        dispositions.pop()
    elif bad == "duplicate":
        edges.append(edges[0].copy())
    elif bad == "edge_id":
        edges[0]["edge_id"] = "edge:" + "0" * 64
    elif bad == "config":
        edges[0]["config_id"] = "config:" + "1" * 64
        edges[0]["edge_id"] = edge_id(edges[0])
    elif bad == "attempt":
        edges[0]["run_id"] = "run:ffffffff-ffff-4fff-8fff-ffffffffffff"
    elif bad == "endpoint":
        edges[0]["modis_observation_id"] = "obs:" + "1" * 64
        edges[0]["edge_id"] = edge_id(edges[0])
    with pytest.raises((ScientificError, ValueError)):
        store.complete(attempt, view["run"]["started_at"], output)
    _assert_no_publication(store, attempt)


def test_completion_projects_persisted_rows_bytes_manifest_and_summary(provision):
    store, view, result = _claimed(provision)
    attempt = view["run"]["run_id"]
    finished = view["run"]["started_at"]
    wrong_dataset = deepcopy(view)
    wrong_dataset.update(dataset_id="dataset:other")
    wrong_dataset["run"].update(status="FAILED", finished_at=finished)
    with pytest.raises(ValueError, match="immutable run recipe"):
        store.transition("RUNNING", wrong_dataset)
    completed = store.complete(attempt, finished, result)
    with store.transaction() as db:
        artifacts = dict(
            db.execute("SELECT ref,content FROM run_artifacts WHERE run_id=?", (attempt,))
        )
        events = [
            row[0]
            for row in db.execute(
                "SELECT status FROM run_events WHERE run_id=? ORDER BY rowid", (attempt,)
            )
        ]
    assert events == ["PLANNED", "RUNNING", "COMPLETED"]
    outputs = completed["run"]["outputs"]
    for item in outputs:
        assert sha256(artifacts[item["ref"]]).hexdigest() == item["sha256"]
    evidence = store.results("listEvidence", attempt)
    assert {row["kind"]: row["artifact"] for row in evidence}["OUTPUT_MANIFEST"] == outputs[-1]
    assert parse_json(artifacts[outputs[-1]["ref"]]) == outputs[:-1]
    envelope = parse_json(artifacts[f"{attempt}:scientific-result"])
    assert envelope["candidate_associations"] == parse_json(artifacts[f"{attempt}:associations"])
    assert envelope["dispositions"] == parse_json(artifacts[f"{attempt}:dispositions"])
    for operation, key, identity in (
        ("listAssociations", "candidate_associations", "edge_id"),
        ("listDispositions", "dispositions", "disposition_id"),
    ):
        assert list(store.results(operation, attempt)) == sorted(
            envelope[key], key=lambda row: row[identity]
        )
    assert completed["summary"]["association_count"] == len(envelope["candidate_associations"])
    assert completed["summary"]["disposition_count"] == len(envelope["dispositions"])
    with pytest.raises(StateConflict):
        store.complete(attempt, finished, result)


class DetachedFixture:
    """Synthetic detached result with an injected provenance mutation."""

    def __init__(self, mutate):
        self.mutate = mutate
        self.result = None

    def __call__(self, inputs, config, *, run_id, qc_exclusion_ids):
        assert qc_exclusion_ids == ()
        self.result = FixtureOutput().execute(
            inputs,
            config,
            run_id,
            tuple(sorted(row["observation_id"] for row in inputs.data["observations"])),
        )
        encoding, checksum = synthetic_fingerprint(inputs, config)
        configuration = config.to_dict()
        if "product_descriptor_ids" in configuration:
            configuration["product_descriptor_ids"].sort()
        provenance = {
            "run_id": run_id,
            "data_origin": "SYNTHETIC",
            "configuration": configuration,
            "input_records_sha256": checksum,
            "input_records_encoding": encoding,
            "source_assets": sorted(
                (
                    {"asset_id": row["asset_id"], "sha256": row["sha256"]}
                    for row in inputs.data["raw_assets"]
                ),
                key=lambda row: row["asset_id"],
            ),
            "selected_qc_exclusion_ids": [],
        }
        self.mutate(inputs, provenance)
        self.result = replace(self.result, provenance=provenance)
        return self

    def to_dict(self):
        return {
            "provenance": self.result.provenance,
            "candidate_associations": self.result.associations,
            "dispositions": self.result.dispositions,
        }


def _other_inputs_digest(inputs, provenance):
    graph = inputs.to_dict()
    graph["fixture_note"] = "Separate synthetic input graph for negative fingerprint test."
    other = ScientificBundle(graph, dict(inputs.artifacts))
    provenance["input_records_sha256"] = synthetic_fingerprint(other, None)[1]


def _different_config(_inputs, provenance):
    configuration = provenance["configuration"]
    configuration["parameters"]["max_centroid_distance_m"] += 1
    configuration["config_id"] = config_id(configuration)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda b, p: p["source_assets"].clear(),
        lambda b, p: p["source_assets"].append(p["source_assets"][0]),
        lambda b, p: p["source_assets"].append(
            {"asset_id": "asset:" + "0" * 64, "sha256": "0" * 64}
        ),
        lambda b, p: p["source_assets"].pop(),
        lambda b, p: p["source_assets"][0].update(sha256="0" * 64),
        lambda b, p: p.update(input_records_sha256="0" * 64),
        _other_inputs_digest,
        _different_config,
        lambda b, p: p.update(run_id="run:ffffffff-ffff-4fff-8fff-ffffffffffff"),
        lambda b, p: p.update(dataset_id="dataset:unrelated"),
    ],
    ids=[
        "empty",
        "duplicate",
        "unrelated",
        "missing",
        "wrong-asset-digest",
        "wrong-fingerprint",
        "different-input",
        "different-config",
        "different-attempt",
        "wrong-dataset",
    ],
)
def test_bridge_rejects_inconsistent_fingerprint_or_provenance(provision, mutate):
    _, store, worker, _, config = qualified(
        provision, ScientificCoreAdapter(DetachedFixture(mutate)), synthetic_fingerprint
    )
    attempt = worker.admit(DATASET, config, None, "corrected-provenance")["run_id"]
    view = worker.execute(attempt)
    assert view["run"]["status"] == "FAILED" and view["failure"]["code"] == "PUBLICATION_FAILED"
    assert not store.results("listAssociations", attempt)


def test_unverified_bridge_is_disabled_for_discovery_and_admission(provision):
    _, store, _, executable, config = qualified(provision)
    adapter = replace(executable, adapter=ScientificCoreAdapter(DetachedFixture(lambda b, p: None)))
    app = create_app(store=store, methods=[adapter])
    operations = call(app, "GET", "/api/v1/algorithms").json()["items"]
    assert all(row["availability"] != "EXECUTABLE" for row in operations)
    response = submit(app, config)
    assert (response.status_code, response.json()["code"]) == (409, "CAPABILITY_UNAVAILABLE")


def test_same_attempt_equivalent_config_and_output_order_have_identical_envelope(provision):
    bridge = DetachedFixture(lambda b, p: None)
    _, store, worker, _, config = qualified(
        provision, ScientificCoreAdapter(bridge), synthetic_fingerprint
    )
    scoped = deepcopy(config)
    scoped["product_descriptor_ids"] = sorted(
        provision[3]["item"]["product_descriptor_ids"], reverse=True
    )
    scoped["config_id"] = config_id(scoped)
    sorted_config = dict(scoped, product_descriptor_ids=sorted(scoped["product_descriptor_ids"]))
    first = worker.admit(DATASET, scoped, None, "permutations")
    assert worker.admit(DATASET, sorted_config, None, "permutations") == first
    attempt = first["run_id"]
    worker._state(worker._attempt(attempt), "PLANNED", "RUNNING")
    view = store.run(attempt)
    inputs = store.inputs(DATASET)
    finished = view["run"]["started_at"]
    from backend.app.persistence.results import prepare_publication

    def serialize(configuration, reverse):
        bridge(
            inputs, Record("AssociationConfig", configuration), run_id=attempt, qc_exclusion_ids=()
        )
        output = bridge.result
        if reverse:
            output = AssociationOutput(
                list(reversed(output.associations)),
                list(reversed(output.dispositions)),
                output.provenance,
            )
        with pytest.raises(ValueError, match="pinned verification profile"):
            store.complete(attempt, finished, output)
        proposed = deepcopy(view)
        proposed["run"].update(status="COMPLETED", finished_at=finished)
        proposed["run"]["missing_reasons"].pop("/finished_at")
        _, artifacts = prepare_publication(proposed, inputs, output, synthetic_fingerprint)
        return output, artifacts

    _, original = serialize(scoped, False)
    output, permuted = serialize(sorted_config, True)
    assert original == permuted
    published = store.complete(attempt, finished, output, verify_fingerprint=synthetic_fingerprint)
    assert published["run"]["status"] == "COMPLETED"
    with store.transaction() as db:
        assert (
            dict(db.execute("SELECT ref,content FROM run_artifacts WHERE run_id=?", (attempt,)))
            == original
        )


def test_catalog_cursor_retains_original_snapshot_and_distinguishes_expiry(provision):
    _, store, _, draft, bundle, _ = provision
    now = [10.0]
    app = create_app(store=store, pages=Pages(60, clock=lambda: now[0], snapshot_limit=2))
    path = "/api/v1/datasets"
    first = call(app, "GET", path, params={"limit": 1}).json()
    token = first["next_cursor"]

    def resume(cursor=token, limit=1):
        return call(app, "GET", path, params={"limit": limit, "cursor": cursor})

    expected = resume().json()
    later = deepcopy(draft)
    later["item"]["id"] = "dataset:000-appended"
    store.register(later, bundle)
    assert resume().json() == expected
    assert expected["next_cursor"] is None
    assert (
        call(app, "GET", path, params={"limit": 1}).json()["items"][0]["id"] == later["item"]["id"]
    )
    for invalid in (
        resume("!"),
        resume(("A" if token[0] != "A" else "B") + token[1:]),
        resume(limit=2),
    ):
        assert (invalid.status_code, invalid.json()["code"]) == (400, "INVALID_CURSOR")
    incompatible = call(app, "GET", "/api/v1/products", params={"limit": 1, "cursor": token})
    assert (incompatible.status_code, incompatible.json()["code"]) == (400, "INVALID_CURSOR")

    newest = call(app, "GET", path, params={"limit": 1}).json()["next_cursor"]
    gone = resume()
    assert (gone.status_code, gone.json()["code"]) == (410, "CURSOR_EXPIRED")
    now[0] = 70.0
    expired = resume(newest)
    assert (expired.status_code, expired.json()["code"]) == (410, "CURSOR_EXPIRED")
