"""Production authorization lifecycle verified only with synthetic local peers."""

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from test_data02_https import AVAILABILITY, KEY, _response, endpoint, reply, server
from test_data02_https import certificates as _tls_certificates

from backend.app.persistence.publication import (
    AcquisitionPublication,
    AcquisitionSlot,
    acquisition_record,
)
from scientific_core.acquisition import _https_worker, authorization, network_pilot
from scientific_core.acquisition.authorization import Authority, AuthorizationError, scope_document
from scientific_core.acquisition.csv_profiles import CsvFailure, Eligibility, parse_csv
from scientific_core.acquisition.journal import (
    BatchTiming,
    JournalError,
    inspect_journal,
    open_journal,
)
from scientific_core.acquisition.network_pilot import (
    run_authorized_loopback_pilot,
    run_production_pilot,
)
from scientific_core.acquisition.manifest import Receipt
from scientific_core.acquisition.scope import DAYS, PILOT, REQUESTS
from scientific_core.acquisition.storage import StorageFailure, SyntheticAssetStore
from scientific_core.acquisition.transport import AdmittedBody

certificates = _tls_certificates

CHANNEL = "channel-fixture"
REVISION = "a" * 40


def _json(path, value):
    content = json.dumps(value, sort_keys=True).encode()
    path.write_bytes(content)
    return hashlib.sha256(content).hexdigest()


@pytest.fixture
def fixture(tmp_path):
    root = tmp_path.resolve() / "authority"
    root.mkdir(mode=0o700)
    (root / "consumed").mkdir(mode=0o700)
    ledger = (root / "consumed").stat()
    evidence_sha = _json(root / "deployment-evidence.json", {"fixture": "synthetic"})
    policy = {
        "mode": "LOOPBACK",
        "deployment_id": "fixture-host",
        "runner_uid": os.geteuid(),
        "api_uid": os.geteuid() + 1,
        "source_revision": REVISION,
        "credential_channel": CHANNEL,
        "tls_sha256": "1" * 64,
        "resolver_sha256": "2" * 64,
        "deployment_evidence_sha256": evidence_sha,
        "ledger_device": ledger.st_dev,
        "ledger_inode": ledger.st_ino,
    }
    policy_sha = _json(root / "deployment.json", policy)
    jid = uuid4().hex
    journal, assets = root / f"journal-{jid}", root / f"assets-{jid}"
    journal.mkdir(mode=0o700)
    assets.mkdir(mode=0o700)
    j_info, a_info = journal.stat(), assets.stat()
    gid = uuid4().hex
    stamp = int(time.time())
    grant = {
        "version": 1,
        "mode": "LOOPBACK",
        "grant_id": gid,
        "owner_approval": "approval-fixture",
        "deployment_sha256": policy_sha,
        "scope": scope_document(),
        "credential_channel": CHANNEL,
        "journal_id": jid,
        "journal_device": j_info.st_dev,
        "journal_inode": j_info.st_ino,
        "asset_device": a_info.st_dev,
        "asset_inode": a_info.st_ino,
        "issued_at": stamp - 1,
        "expires_at": stamp + 180,
    }
    file = root / f"grant-{gid}.json"
    _json(file, grant)
    return SimpleNamespace(
        root=root,
        gid=gid,
        journal=journal,
        assets=assets,
        policy=policy,
        grant=grant,
        file=file,
        authority=Authority(root, "LOOPBACK"),
    )


def _run(fixture, local, **options):
    defaults = {
        "fixture_authority": fixture.root,
        "endpoint": local,
        "credential_channel": CHANNEL,
        "credential_provider": lambda: KEY,
    }
    return run_authorized_loopback_pilot(fixture.gid, **(defaults | options))


@pytest.mark.parametrize("failed", [None, "NOAA20"])
def test_grant_binds_real_loopback_receipts_and_be01(fixture, certificates, failed):
    def handle(_fixture, _tls, target):
        if failed and b"VIIRS_NOAA20_SP" in target:
            return reply(b"", status=429)
        return _response(target)

    with server(certificates["localhost"][0], handle) as (peer, port):
        local = endpoint(certificates, port)
        manifest = _run(fixture, local)
        with pytest.raises(JournalError, match="BATCH_ALREADY_RESERVED"):
            _run(fixture, local)
    if failed:
        assert len(peer.requests) == 4
        assert manifest["receipts"][3]["reason"] == "QUOTA_FAILURE"
        assert manifest["receipts"][4]["reason"] == "BATCH_STOPPED_QUOTA"
    else:
        assert len(peer.requests) == 5
    assert manifest["data_origin"] == "SYNTHETIC" and not manifest["live_authorized"]
    assert manifest["source_revision"] == REVISION
    assert manifest["authorization"]["grant_id"] == fixture.gid
    journal = inspect_journal(fixture.journal)
    assert journal["authorization"] == manifest["authorization"]
    assert journal["manifest"] == json.loads(json.dumps(manifest))
    stored = json.loads(
        (fixture.root / "consumed" / ("pilot-" + "FIRMS-JAN2024-PILOT")).read_text()
    )
    assert stored["run_id"] == manifest["run_id"]

    content = json.dumps(manifest).encode()
    ref = {"ref": "manifest", "sha256": hashlib.sha256(content).hexdigest()}
    artifacts = {"manifest": content}
    exclusions = {}
    for receipt in manifest["receipts"]:
        asset = receipt["asset"]
        if asset is not None:
            data = (fixture.assets / asset["locator"]).read_bytes()
            assert hashlib.sha256(data).hexdigest() == asset["sha256"]
            artifacts[asset["locator"]] = data
        for row in receipt["rows"]:
            if row["disposition"] == "ACCEPTED":
                exclusions[(asset["asset_id"], row["ordinal"])] = "LAB_QUALIFICATION_EXCLUDED"
    plan = tuple(
        AcquisitionSlot(
            r.number,
            r.source,
            r.platforms,
            tuple(d.isoformat() for d in DAYS) if r.platforms else (),
        )
        for r in REQUESTS
    )
    source = AcquisitionPublication(ref, exclusions, plan, PILOT.box)
    bundle = {
        "data_origin": "SYNTHETIC",
        "raw_assets": [],
        "source_records": [],
        "products": [],
        "observations": [],
    }
    record = acquisition_record(source, bundle, artifacts)
    assert record["acquisition_scope"] == (
        "PARTIAL_ACQUISITION" if failed else "COMPLETE_RESPONSE_SET"
    )
    assert KEY.value not in content
    assert KEY.value not in (fixture.journal / "acquisition-journal.json").read_bytes()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("host", "fixture.invalid"),
        ("port", 8443),
        ("method", "POST"),
        ("scheme", "http"),
        ("first_day", "2024-01-02"),
        ("last_day", "2024-01-06"),
        ("box", [73, 26, 79, 30]),
        ("max_requests", 6),
        ("max_body_bytes", PILOT.max_body_bytes + 1),
        ("max_logical_rows", PILOT.max_logical_rows + 1),
        ("deadline_seconds", 31),
        ("batch_seconds", 151),
        ("redirects", True),
        ("retries", 1),
        ("max_in_flight", 2),
    ],
)
def test_scope_changes_denied_before_credential_lookup(fixture, certificates, field, value):
    fixture.grant["scope"][field] = value
    _json(fixture.file, fixture.grant)
    local = endpoint(certificates, 443)
    with pytest.raises(AuthorizationError, match="GRANT_SCOPE_OR_BINDING_MISMATCH"):
        _run(fixture, local, credential_provider=lambda: pytest.fail("credential reached"))
    assert inspect_journal(fixture.journal) is None
    assert not list((fixture.root / "consumed").iterdir())


@pytest.mark.parametrize(
    "field,value",
    [
        ("source", "MODIS_NRT"),
        ("route_template", "/unapproved/{MAP_KEY}"),
        ("byte_limit", 2_097_153),
        ("platforms", ["NOAA_21"]),
    ],
)
def test_exact_per_slot_grant_scope(fixture, field, value):
    fixture.grant["scope"]["requests"][1][field] = value
    _json(fixture.file, fixture.grant)
    with pytest.raises(AuthorizationError, match="GRANT_SCOPE_OR_BINDING_MISMATCH"):
        fixture.authority.load(fixture.gid)


@pytest.mark.parametrize(
    "condition,reason",
    [
        ("missing", "DATA-03_AUTHORITY_UNAVAILABLE"),
        ("credential-binding", "GRANT_SCOPE_OR_BINDING_MISMATCH"),
        ("wrong-credential-channel", "CREDENTIAL_CHANNEL_MISMATCH"),
        ("wrong-deployment", "GRANT_SCOPE_OR_BINDING_MISMATCH"),
        ("missing-attestation", "DATA-03_AUTHORITY_UNAVAILABLE"),
        ("modified-attestation", "DEPLOYMENT_EVIDENCE_MISMATCH"),
        ("wrong-journal", "JOURNAL_OR_ASSET_IDENTITY_MISMATCH"),
        ("wrong-assets", "JOURNAL_OR_ASSET_IDENTITY_MISMATCH"),
        ("expired", "GRANT_OUTSIDE_VALIDITY"),
        ("not-yet-valid", "GRANT_OUTSIDE_VALIDITY"),
        ("revoked", "GRANT_REVOKED"),
        ("duplicate-fields", "INVALID_AUTHORIZATION_RECORD"),
        ("unsafe-grant-mode", "UNSAFE_AUTHORIZATION_FILE"),
        ("escaped-grant-id", "INVALID_GRANT_ID"),
    ],
)
def test_grant_denials_are_side_effect_free(fixture, certificates, condition, reason):
    channel = CHANNEL
    changes = {
        "credential-binding": ("credential_channel", "another-channel"),
        "wrong-deployment": ("deployment_sha256", "0" * 64),
        "wrong-journal": ("journal_inode", 0),
        "wrong-assets": ("asset_inode", 0),
        "expired": ("expires_at", int(time.time()) - 1),
        "not-yet-valid": ("issued_at", int(time.time()) + 20),
    }
    if condition == "wrong-credential-channel":
        channel = "another-channel"
    elif condition in changes:
        name, value = changes[condition]
        fixture.grant[name] = value
        _json(fixture.file, fixture.grant)
    elif condition == "missing":
        fixture.file.unlink()
    elif condition == "missing-attestation":
        (fixture.root / "deployment-evidence.json").unlink()
    elif condition == "modified-attestation":
        _json(fixture.root / "deployment-evidence.json", {"fixture": "changed"})
    elif condition == "revoked":
        (fixture.root / f"revoked-{fixture.gid}").touch()
    elif condition == "duplicate-fields":
        fixture.file.write_bytes(b'{"version":1,' + fixture.file.read_bytes()[1:])
    elif condition == "unsafe-grant-mode":
        fixture.file.chmod(0o666)
    else:
        fixture.gid = "../grant"
    with pytest.raises(AuthorizationError, match=reason):
        _run(
            fixture,
            endpoint(certificates, 443),
            credential_channel=channel,
            credential_provider=lambda: pytest.fail("credential reached"),
        )
    assert inspect_journal(fixture.journal) is None
    assert not list((fixture.root / "consumed").iterdir())


@pytest.mark.parametrize("changed", ["runner_uid", "api_uid", "resolver_sha256", "tls_sha256"])
def test_deployment_prerequisites_are_mandatory(fixture, changed):
    del fixture.policy[changed]
    fixture.grant["deployment_sha256"] = _json(fixture.root / "deployment.json", fixture.policy)
    _json(fixture.file, fixture.grant)
    with pytest.raises(AuthorizationError, match="DEPLOYMENT_POLICY_MISMATCH"):
        fixture.authority.load(fixture.gid)


def test_artificial_authority_cannot_unlock_production(fixture, monkeypatch):
    with pytest.raises(AuthorizationError, match="DATA-03"):
        run_production_pilot()
    untrusted = Authority(fixture.root, "PRODUCTION")
    monkeypatch.setattr(network_pilot, "production_authority", lambda: untrusted)
    with pytest.raises(AuthorizationError, match="INVALID_AUTHORITY"):
        run_production_pilot(fixture.gid)
    monkeypatch.setattr(authorization, "production_authority", lambda: untrusted)
    monkeypatch.setattr(_https_worker, "_address", lambda *_: pytest.fail("address reached"))
    with pytest.raises(AuthorizationError, match="INVALID_AUTHORITY"):
        _https_worker._exchange(
            None,
            {
                "mode": "production",
                "slot": 1,
                "grant_id": fixture.gid,
                "grant_sha256": "f" * 64,
                "run_id": "unissued",
            },
            KEY.value,
        )
    with pytest.raises(ValueError, match="endpoint"):
        _https_worker._exchange(
            None,
            {
                "mode": "production",
                "slot": 1,
                "grant_id": fixture.gid,
                "grant_sha256": "f" * 64,
                "run_id": "unissued",
                "certificate": "fixture-trust",
            },
            KEY.value,
        )
    assert inspect_journal(fixture.journal) is None


@pytest.mark.parametrize("change", ["revoke", "expire"])
def test_midbatch_authorization_change_stops_later_slots(
    fixture, certificates, change, monkeypatch
):
    wall = [time.time()]
    monkeypatch.setattr(authorization, "time", SimpleNamespace(time=lambda: wall[0]))

    def handle(_peer, _tls, target):
        assert b"data_availability" in target
        if change == "revoke":
            (fixture.root / f"revoked-{fixture.gid}").touch()
        else:
            wall[0] = fixture.grant["expires_at"]
        return _response(target)

    with server(certificates["localhost"][0], handle) as (peer, port):
        manifest = _run(fixture, endpoint(certificates, port))
    assert len(peer.requests) == 1 and manifest["receipts"][0]["asset"]
    assert [r["reason"] for r in manifest["receipts"][1:]] == ["BATCH_STOPPED_AUTHORIZATION"] * 4


def test_concurrent_run_cannot_reach_credentials_or_second_request(fixture, certificates):
    started, cancel = threading.Event(), threading.Event()
    result = {}

    def stall(_peer, tls, _target):
        started.set()
        try:
            assert tls.recv(1) == b""
        except (OSError, ConnectionResetError):
            pass

    with server(certificates["localhost"][0], stall) as (peer, port):
        local = endpoint(certificates, port)
        thread = threading.Thread(
            target=lambda: result.update(_run(fixture, local, cancel=cancel)),
            daemon=True,
        )
        thread.start()
        try:
            assert started.wait(3)
            with pytest.raises(JournalError, match="JOURNAL_UNAVAILABLE"):
                _run(
                    fixture,
                    local,
                    credential_provider=lambda: pytest.fail("second credential reached"),
                )
        finally:
            cancel.set()
            thread.join(5)
        assert not thread.is_alive()
    assert len(peer.requests) == 1
    assert result["receipts"][0]["reason"] == "CANCELLED"


_CRASH = """
import os, sys
from pathlib import Path
from scientific_core.acquisition.https_transport import LoopbackEndpoint
from scientific_core.acquisition.network_pilot import run_authorized_loopback_pilot
from scientific_core.acquisition.transport import SyntheticCredential
root, grant_id, port, cert, stage = sys.argv[1:]
def credential():
    if stage == 'before-dispatch':
        os._exit(74)
    return SyntheticCredential(b'SYNTHETIC_DATA02_TEST_FIXTURE')
run_authorized_loopback_pilot(
    grant_id, fixture_authority=Path(root), endpoint=LoopbackEndpoint(int(port), Path(cert).read_text()),
    credential_channel='channel-fixture', credential_provider=credential,
)
"""


@pytest.mark.parametrize("stage", ["before-dispatch", "in-flight"])
def test_crash_leaves_grant_consumed_and_no_replay(fixture, certificates, stage):
    ready = threading.Event()
    if stage == "in-flight":
        fixture.grant["expires_at"] = int(time.time()) + 4
        _json(fixture.file, fixture.grant)

    def stall(_peer, tls, _target):
        tls.sendall(
            b"HTTP/1.1 200 Fixture\r\nContent-Length: 99\r\nContent-Type: text/csv\r\n\r\nsome"
        )
        ready.set()
        try:
            assert not tls.recv(1)
        except OSError:
            pass

    with server(certificates["localhost"][0], stall) as (peer, port):
        local = endpoint(certificates, port)
        with subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                _CRASH,
                str(fixture.root),
                fixture.gid,
                str(port),
                str(certificates["localhost"][1]),
                stage,
            ],
            env={},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as proc:
            if stage == "in-flight":
                try:
                    assert ready.wait(3)
                finally:
                    proc.kill()
            assert proc.wait(timeout=5) < 0 if stage == "in-flight" else proc.wait(timeout=5) == 74
        report = inspect_journal(fixture.journal)
        assert report["batch_state"] == "INTERRUPTED"
        assert report["slots"][0]["state"] == ("UNCERTAIN" if stage == "in-flight" else "PLANNED")
        with pytest.raises((JournalError, AuthorizationError)):
            _run(
                fixture,
                local,
                credential_provider=lambda: pytest.fail("credential reached on replay"),
            )
        # Removing a journal file cannot clear the separate durable pilot consumption.
        (fixture.journal / "acquisition-journal.json").unlink()
        with pytest.raises(AuthorizationError, match="GRANT_ALREADY_CONSUMED"):
            _run(
                fixture,
                local,
                credential_provider=lambda: pytest.fail("credential reached after journal removal"),
            )
    assert len(peer.requests) == (1 if stage == "in-flight" else 0)
    assert not list(fixture.assets.iterdir())


def test_raw_provider_profile_is_bounded_and_separate():
    body = b"latitude,longitude,acq_date,satellite,version,frp\n28,75,2024-01-01,N,2.0,5\n"
    assert parse_csv(body, None, 1, "utf-8")[0][-1] == "5"
    with pytest.raises(CsvFailure, match="ROW_LIMIT_EXCEEDED"):
        parse_csv(body, None, 0, "utf-8")
    with pytest.raises(CsvFailure, match="MALFORMED_RESPONSE"):
        parse_csv(body.replace(b",version", b",satellite"), None, 1, "utf-8")


@pytest.mark.parametrize("target", ["grant", "deployment", "ancestor", "hardlink"])
def test_authority_rejects_indirections(fixture, tmp_path, target):
    if target == "ancestor":
        path = tmp_path.resolve() / "alias"
        path.symlink_to(fixture.root, target_is_directory=True)
        authority = Authority(path, "LOOPBACK")
    else:
        authority = fixture.authority
        original = fixture.root / "deployment.json" if target == "deployment" else fixture.file
        replacement = fixture.root / "alternate-record"
        if target == "hardlink":
            os.link(original, replacement)
        else:
            original.rename(replacement)
            original.symlink_to(replacement)
    with pytest.raises(
        AuthorizationError, match="UNSAFE_AUTHORIZATION_FILE|DATA-03_AUTHORITY_UNAVAILABLE"
    ):
        authority.load(fixture.gid)
    assert not tuple((fixture.root / "consumed").iterdir())


def test_protected_authority_walk_refuses_untrusted_ancestry(fixture):
    # This private fixture has a non-privileged or writable ancestor. Its
    # contents may never become production owner records.
    with pytest.raises((AuthorizationError, OSError)):
        with authorization._root_owned(fixture.root):
            pytest.fail("untrusted ancestry accepted")


@pytest.mark.parametrize("stage", ["journal-replaced", "ledger-replaced", "assets-replaced"])
def test_directory_substitution_is_rejected(fixture, stage):
    grant = fixture.authority.load(fixture.gid)
    target = {
        "journal-replaced": fixture.journal,
        "ledger-replaced": fixture.root / "consumed",
        "assets-replaced": fixture.assets,
    }[stage]
    target.rename(target.with_name(target.name + "-original"))
    target.mkdir(mode=0o700)
    with pytest.raises(AuthorizationError, match="JOURNAL_OR_ASSET_IDENTITY_MISMATCH"):
        fixture.authority.recheck(grant)
    assert not tuple(target.iterdir())


def test_journal_identity_rechecked_on_opened_directory(fixture):
    grant = fixture.authority.load(fixture.gid)
    fixture.journal.rename(fixture.journal.with_name("old-journal"))
    fixture.journal.mkdir(mode=0o700)
    with pytest.raises(JournalError, match="JOURNAL_IDENTITY_MISMATCH"):
        with open_journal(
            fixture.journal, authorization=grant.evidence, identity=grant.journal_identity
        ):
            pytest.fail("substituted journal opened")
    assert not (fixture.journal / "acquisition-journal.json").exists()


def test_raw_store_rechecks_bound_directory_at_publication(fixture):
    grant = fixture.authority.load(fixture.gid)
    store = SyntheticAssetStore(fixture.assets, identity=grant.asset_identity)
    store.validate()
    fixture.assets.rename(fixture.assets.with_name("previous-assets"))
    fixture.assets.mkdir(mode=0o700)
    body = AdmittedBody("asset:" + hashlib.sha256(b"fixture").hexdigest(), b"fixture")
    with pytest.raises(StorageFailure, match="RAW_ASSET_DIRECTORY_MISMATCH"):
        store.retain(body)
    assert not tuple(fixture.assets.iterdir())


def test_worker_claim_binds_original_hash_and_only_once(fixture):
    grant = fixture.authority.load(fixture.gid)
    timing = BatchTiming.start(fixture.authority.clock_id(), grant.expires_at)
    with open_journal(
        fixture.journal,
        authorization=grant.evidence,
        identity=grant.journal_identity,
        timing=timing,
    ) as journal:
        fixture.authority.consume(grant, journal.run_id, timing)
        reservation = journal.reservation(REQUESTS[0], None)
        deadline = reservation["deadline"]
        with pytest.raises(AuthorizationError, match="UNRESERVED_WORKER_SLOT"):
            fixture.authority.claim_worker_slot(grant, journal.run_id, 1, deadline)
        fixture.authority.reserve_worker_slot(grant, journal.run_id, reservation)
        journal.dispatch(REQUESTS[0], reservation)
        other_id = uuid4().hex
        _json(fixture.root / f"grant-{other_id}.json", fixture.grant | {"grant_id": other_id})
        with pytest.raises(
            AuthorizationError,
            match="GRANT_RESERVATION_MISMATCH|UNRESERVED_WORKER_SLOT|UNVERIFIED_WORKER_RESERVATION",
        ):
            fixture.authority.claim_worker_slot(
                fixture.authority.load(other_id), journal.run_id, 1, deadline
            )
        with pytest.raises(
            AuthorizationError,
            match="GRANT_RESERVATION_MISMATCH|UNRESERVED_WORKER_SLOT|UNVERIFIED_WORKER_RESERVATION",
        ):
            fixture.authority.claim_worker_slot(grant, "a-different-run", 1, deadline)
        fixture.authority.claim_worker_slot(grant, journal.run_id, 1, deadline)
        with pytest.raises(AuthorizationError, match="WORKER_SLOT_ALREADY_CLAIMED"):
            fixture.authority.claim_worker_slot(grant, journal.run_id, 1, deadline)
        _json(fixture.file, fixture.grant | {"owner_approval": "changed-approval"})
        with pytest.raises(AuthorizationError, match="GRANT_CHANGED"):
            fixture.authority.claim_worker_slot(grant, journal.run_id, 1, deadline)
        replacement = fixture.authority.load(fixture.gid)
        with pytest.raises(
            AuthorizationError,
            match="GRANT_RESERVATION_MISMATCH|UNRESERVED_WORKER_SLOT|UNVERIFIED_WORKER_RESERVATION",
        ):
            fixture.authority.claim_worker_slot(replacement, journal.run_id, 1, deadline)


def test_atomic_grant_replacement_between_dispatch_and_worker_blocks_wire(
    fixture, certificates, monkeypatch
):
    claim = Authority.claim_worker_slot

    def substitute(self, grant, run_id, slot, deadline):
        replacement = fixture.root / "new-owner-record"
        _json(replacement, fixture.grant | {"owner_approval": "other-approval"})
        replacement.replace(fixture.file)
        return claim(self, grant, run_id, slot, deadline)

    monkeypatch.setattr(Authority, "claim_worker_slot", substitute)
    with server(certificates["localhost"][0]) as (peer, port):
        report = _run(fixture, endpoint(certificates, port))
    assert peer.requests == []
    assert report["receipts"][0]["reason"] == "AUTHORIZATION_FAILURE"
    assert [r["reason"] for r in report["receipts"][1:]] == ["BATCH_STOPPED_AUTHORIZATION"] * 4
    assert not tuple(fixture.assets.iterdir())


def test_missing_or_changed_production_tls_and_resolver_pins_fail_offline(fixture, monkeypatch):
    authority = Authority(fixture.root, "PRODUCTION")
    pin = fixture.authority.load(fixture.gid)
    calls = []

    def fake_system_file(path, _lim):
        calls.append(path)
        return b"artificial configuration bytes"

    monkeypatch.setattr(authorization, "_system_file", fake_system_file)
    with pytest.raises(AuthorizationError, match="TLS_OR_RESOLVER_POLICY_MISMATCH"):
        authority.validate_environment(pin)
    assert len(calls) == 2


def test_production_worker_rejects_different_grant_before_any_secret_or_network(
    fixture, monkeypatch
):
    grant = fixture.authority.load(fixture.gid)
    fake_production_grant = SimpleNamespace(evidence={**grant.evidence, "mode": "PRODUCTION"})

    def forbidden(*_args):
        pytest.fail("Mismatched grant reached deployment, reservation, credentials or network")

    authority = SimpleNamespace(
        load=lambda _grant_id: fake_production_grant,
        validate_environment=forbidden,
        claim_worker_slot=forbidden,
        credential=forbidden,
    )
    monkeypatch.setattr(authorization, "production_authority", lambda: authority)
    monkeypatch.setattr(_https_worker, "_address", forbidden)
    config = {
        "mode": "production",
        "slot": 1,
        "grant_id": fixture.gid,
        "grant_sha256": "0" * 64,
        "run_id": uuid4().hex,
    }
    with pytest.raises(AuthorizationError, match="^GRANT_CHANGED$"):
        _https_worker._exchange(SimpleNamespace(deadline=time.monotonic() + 5), config, KEY.value)


def _production_refusal(fixture, monkeypatch, grant, journal, slot, deadline):
    """Use isolated grant records with sentinel credential and network boundaries."""

    def forbidden(*_args):
        pytest.fail("A denied reservation reached credentials or networking")

    authority = SimpleNamespace(
        load=lambda _grant_id: SimpleNamespace(evidence={**grant.evidence, "mode": "PRODUCTION"}),
        validate_environment=lambda _grant: "synthetic trust sentinel",
        claim_worker_slot=lambda _grant, run, number, original: fixture.authority.claim_worker_slot(
            grant, run, number, original
        ),
        credential=forbidden,
    )
    monkeypatch.setattr(authorization, "production_authority", lambda: authority)
    monkeypatch.setattr(_https_worker, "_context", forbidden)
    monkeypatch.setattr(_https_worker, "_address", forbidden)
    config = {
        "mode": "production",
        "slot": slot,
        "grant_id": fixture.gid,
        "grant_sha256": grant.evidence["grant_sha256"],
        "run_id": journal.run_id,
    }
    expected = TimeoutError if deadline <= time.monotonic() else AuthorizationError
    with pytest.raises(expected):
        _https_worker._exchange(SimpleNamespace(deadline=deadline), config, KEY.value)


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "nrt-only",
        "ambiguous",
        "short-window",
        "changed-body",
        "wrong-source",
        "stop",
        "conflicting-status",
    ],
)
def test_worker_denies_unverified_standard_stream_before_credentials(fixture, monkeypatch, case):
    grant = fixture.authority.load(fixture.gid)
    timing = BatchTiming.start(fixture.authority.clock_id(), grant.expires_at)
    request = REQUESTS[-1]
    with open_journal(
        fixture.journal,
        authorization=grant.evidence,
        identity=grant.journal_identity,
        timing=timing,
    ) as journal:
        fixture.authority.consume(grant, journal.run_id, timing)
        control = AVAILABILITY
        if case in {"missing", "nrt-only", "short-window"}:
            control = b"".join(
                line
                for line in control.splitlines(keepends=True)
                if not line.startswith(b"VIIRS_NOAA21_SP,")
            )
        if case == "nrt-only":
            control += b"VIIRS_NOAA21_NRT,2023-01-01,2025-01-01\n"
        if case == "ambiguous":
            control += b"VIIRS_NOAA21_SP,2023-01-01,2025-01-01\n"
        if case == "short-window":
            control += b"VIIRS_NOAA21_SP,2024-01-02,2024-01-05\n"
        asset = SyntheticAssetStore(grant.asset_dir).retain(
            AdmittedBody("asset:" + hashlib.sha256(control).hexdigest(), control)
        )
        journal.dispatch(REQUESTS[0])
        journal.record(Receipt(REQUESTS[0], "SUCCEEDED", "VALIDATED_AVAILABILITY", asset=asset))
        for skipped in REQUESTS[1:-1]:
            journal.record(Receipt(skipped, "UNATTEMPTED", "UNAVAILABLE_STREAM"))
        expected = Eligibility("ELIGIBLE", ((DAYS[0], DAYS[-1]),))
        reservation = journal.reservation(request, expected)
        if case == "wrong-source":
            reservation["source"] = REQUESTS[3].source
        fixture.authority.reserve_worker_slot(grant, journal.run_id, reservation)
        journal.dispatch(request, reservation)
        if case in {"stop", "conflicting-status"}:
            state = journal._state
            previous = state["slots"][3]
            if case == "stop":
                previous["state"] = "REFUSED"
                previous["receipt"].update(disposition="FAILED", reason="QUOTA_FAILURE")
            else:
                previous["state"] = "FAILED"
                previous["receipt"].update(
                    disposition="FAILED", reason="HTTP_FAILURE", response={"status": 429}
                )
            journal.save()
        if case == "changed-body":
            file = fixture.assets / asset.locator
            file.chmod(0o600)
            file.write_bytes(control + b"\n")
            file.chmod(0o400)
        _production_refusal(
            fixture, monkeypatch, grant, journal, request.number, reservation["deadline"]
        )
        assert not (fixture.root / "consumed" / f"worker-{fixture.gid}-{request.number}").exists()


@pytest.mark.parametrize(
    "case",
    [
        "missing-deadline",
        "changed-request",
        "changed-batch",
        "extended-ipc",
        "missing-original",
        "duplicate-field",
        "request-expired",
        "batch-expired",
        "grant-expired",
        "clock-changed",
    ],
)
def test_worker_denies_missing_changed_or_elapsed_timing(fixture, monkeypatch, case):
    clock = [1000.0]
    real_wall = time.time()
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "time", lambda: real_wall)
    grant = fixture.authority.load(fixture.gid)
    timing = BatchTiming.start(fixture.authority.clock_id(), grant.expires_at)
    with open_journal(
        fixture.journal,
        authorization=grant.evidence,
        identity=grant.journal_identity,
        timing=timing,
    ) as journal:
        fixture.authority.consume(grant, journal.run_id, timing)
        if case == "batch-expired":
            clock[0] = timing.deadline - 1.0
        reservation = journal.reservation(REQUESTS[0], None)
        deadline = reservation["deadline"]
        fixture.authority.reserve_worker_slot(grant, journal.run_id, reservation)
        journal.dispatch(REQUESTS[0], reservation)
        if case == "missing-deadline":
            del reservation["deadline"]
        if case == "changed-request":
            reservation["deadline"] -= 1.0
        if case == "changed-batch":
            journal._state["timing"]["deadline"] += 1.0
        if case == "extended-ipc":
            clock[0] += 5.0
            deadline += 5.0
        if case == "missing-original":
            (fixture.root / "consumed" / f"dispatch-{fixture.gid}-1").unlink()
        if case == "request-expired":
            clock[0] = deadline + 1.0
            assert clock[0] < timing.deadline
        if case == "batch-expired":
            clock[0] = timing.deadline
        if case == "grant-expired":
            monkeypatch.setattr(time, "time", lambda: grant.expires_at)
        if case == "clock-changed":
            monkeypatch.setattr(Authority, "clock_id", lambda _authority: "different-boot")
        journal.save()
        if case == "duplicate-field":
            path = fixture.journal / "acquisition-journal.json"
            path.write_bytes(path.read_bytes().replace(b'"slots":', b'"timing":{},"slots":'))
        with pytest.raises(AuthorizationError):
            fixture.authority.claim_worker_slot(grant, journal.run_id, 1, deadline)
        _production_refusal(fixture, monkeypatch, grant, journal, 1, deadline)
        assert not (fixture.root / "consumed" / f"worker-{fixture.gid}-1").exists()


def test_dispatch_latency_spends_original_request_budget(fixture, certificates, monkeypatch):
    from scientific_core.acquisition.journal import _Journal

    dispatch = _Journal.dispatch
    clock = [time.monotonic()]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])

    def delayed(journal, request, reservation):
        assert reservation["deadline"] == clock[0] + PILOT.deadline_seconds
        dispatch(journal, request, reservation)
        clock[0] += PILOT.deadline_seconds

    monkeypatch.setattr(_Journal, "dispatch", delayed)
    with server(certificates["localhost"][0]) as (peer, port):
        report = _run(fixture, endpoint(certificates, port))
    assert peer.requests == []
    assert report["receipts"][0]["response"]["diagnostic"] == "DEADLINE_EXCEEDED"
    assert all(row["disposition"] == "UNATTEMPTED" for row in report["receipts"][1:])
