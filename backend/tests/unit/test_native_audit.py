"""Offline controls for the bounded SCI-INT-01 audit and abstention adapter."""

from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from threading import Event

import pytest

from scientific_core.errors import ScientificError
from scientific_core.ingestion import native_audit as audit


@pytest.fixture
def intake(tmp_path, monkeypatch):
    manifest = tmp_path / "manifest.json"
    manifest.write_bytes(b"manifest")
    monkeypatch.setattr(audit, "MANIFEST_BYTES", 8)
    monkeypatch.setattr(audit, "MANIFEST_SHA256", sha256(b"manifest").hexdigest())
    monkeypatch.setattr(audit, "BLOCK_BYTES", 3)
    originals = tuple(tmp_path / pin.name for pin in audit.PINS)
    pins = []
    for index, (path, pin) in enumerate(zip(originals, audit.PINS, strict=True)):
        content = bytes([index]) * 7
        path.write_bytes(content)
        pins.append(replace(pin, size=len(content), sha256=sha256(content).hexdigest()))
    monkeypatch.setattr(audit, "PINS", tuple(pins))
    return manifest, originals


def sample_row(fire, geo, ordinal, *, line=5, sample=7):
    return audit._row(
        fire,
        geo,
        "registered-test-acquisition",
        "test/path",
        ordinal,
        line,
        sample,
        2,
        audit._point(None, "UNAVAILABLE"),
        {"raw": -1.0, "scale": "TAI93"},
        {"mask": 8, "reserved_bits": 1 << 22},
        {"native_zero": 0, "absent": None, "native_fill": -999},
    )


@contextmanager
def expect_failure(code):
    with pytest.raises(ScientificError) as captured:
        yield
    assert captured.value.diagnostic.code == code


@pytest.mark.parametrize("sensor", ["MODIS", "VIIRS"])
def test_exact_time_screen_and_authoritative_row_identity(intake, monkeypatch, sensor):
    manifest, originals = intake
    fire, geo = (pin for pin in audit.PINS if pin.sensor == sensor)
    rows = [
        sample_row(fire, geo, index, sample=index) for index in range(audit.EXPECTED_COUNTS[sensor])
    ]
    monkeypatch.setattr(audit, f"_{sensor.lower()}", lambda *_: ("registered", {}, {}, rows))
    encoded = audit.audit_pair(sensor, manifest, originals)
    assert encoded == audit.audit_pair(sensor, manifest, originals[::-1])
    record = json.loads(encoded)
    assert record["recipe"]["sensor"] == sensor
    assert record["sparse_count"] == record["time_excluded_count"] == len(rows)
    assert record["inclusive_baseline_gate_s"] == 1800
    assert record["nominal_window_gap_s"] == 2940
    assert record["nominal_window_gate_pass"] is False
    assert len({row["source_id"] for row in record["observations"]}) == len(rows)
    for row in record["observations"]:
        assert row["disposition"] == "UNUSABLE_ACQUISITION_TIME"
        assert row["pixel_time"]["utc"] is None
        assert row["association"] == "ABSTAINED"
        assert row["observation_opportunity"] == "UNKNOWN"
        assert row["valid_non_detection"] is None
        assert row["position"]["lon_lat"] is None
        assert row["position"]["footprint"] is None
        assert row["qualified_frp"] is None
        assert row["qa"] == {"mask": 8, "reserved_bits": 1 << 22}
        assert row["native_fields"] == {"native_zero": 0, "absent": None, "native_fill": -999}


@pytest.mark.parametrize(
    ("problem", "code"),
    [
        ("duplicate", "NATIVE_AUDIT_INPUT_SET"),
        ("unknown", "NATIVE_AUDIT_INPUT_SET"),
        ("manifest", "NATIVE_AUDIT_DIGEST"),
        ("short", "NATIVE_AUDIT_EXTENT"),
        ("long", "NATIVE_AUDIT_EXTENT"),
        ("same-length", "NATIVE_AUDIT_DIGEST"),
        ("wrong-role", "NATIVE_AUDIT_DIGEST"),
    ],
)
def test_reject_incompatible_inputs_before_decode(intake, monkeypatch, problem, code):
    manifest, originals = intake
    monkeypatch.setattr(audit, "_modis", lambda *_: pytest.fail("read occurred before admission"))
    match problem:
        case "duplicate":
            originals = (originals[0], *originals[1:-1], originals[0])
        case "unknown":
            originals = (*originals[:-1], originals[-1].with_name("wrong-product"))
        case "manifest":
            manifest.write_bytes(b"MANIFEST")
        case "short":
            originals[-1].write_bytes(b"short")
        case "long":
            originals[-1].write_bytes(b"too long")
        case "same-length":
            originals[-1].write_bytes(b"changed")
        case "wrong-role":
            originals[1].write_bytes(originals[0].read_bytes())
    with expect_failure(code):
        audit.audit_pair("MODIS", manifest, originals)


def test_symlink_is_not_an_original(intake, monkeypatch, tmp_path):
    manifest, originals = intake
    monkeypatch.setattr(audit, "_viirs", lambda *_: pytest.fail("decoded a symlink"))
    moved = tmp_path / "relocated"
    originals[0].rename(moved)
    originals[0].symlink_to(moved)
    with pytest.raises(OSError):
        audit.audit_pair("VIIRS", manifest, originals)


@pytest.mark.parametrize("problem", ["duplicate-cell", "out-of-order", "missing", "asset-mutation"])
def test_reader_reconciliation(intake, monkeypatch, problem):
    manifest, originals = intake
    fire, geo = audit.PINS[:2]
    rows = [sample_row(fire, geo, index, sample=index) for index in range(11)]

    def read(*_):
        match problem:
            case "duplicate-cell":
                rows[1]["native_locator"]["sample"] = 0
            case "out-of-order":
                rows.reverse()
            case "missing":
                rows.pop()
            case "asset-mutation":
                originals[-1].write_bytes(b"changed")
        return "registered", {}, {}, rows

    monkeypatch.setattr(audit, "_modis", read)
    code = "NATIVE_AUDIT_DIGEST" if problem == "asset-mutation" else "NATIVE_AUDIT_SPARSE_CENSUS"
    with expect_failure(code):
        audit.audit_pair("MODIS", manifest, originals)


def test_invalid_sensor_and_interruption_precede_io(tmp_path):
    missing = tmp_path / "missing"
    with expect_failure("NATIVE_AUDIT_SENSOR"):
        audit.audit_pair("UNKNOWN", missing, ())
    cancel = Event()
    cancel.set()
    with expect_failure("NATIVE_AUDIT_INTERRUPTED"):
        audit.audit_pair("MODIS", missing, (), cancel=cancel)


def test_signed_zero_nan_and_fill_are_not_collapsed():
    encoded = audit._canonical({"nan": float("nan"), "negative_zero": -0.0, "missing": None})
    assert json.loads(encoded)["nan"] == {"ieee754_binary64_be": "7ff8000000000000"}
    assert b'"negative_zero":-0.0' in encoded
    assert b'"missing":null' in encoded


def test_verified_publication_cannot_overwrite(tmp_path):
    target = tmp_path / "result.json"
    audit._publish(target, b'{"complete":true}\n', Event())
    with pytest.raises(FileExistsError):
        audit._publish(target, b'{"different":true}\n', Event())
    assert target.read_bytes() == b'{"complete":true}\n'
    assert list(tmp_path.iterdir()) == [target]


def test_cancel_after_staging_leaves_no_completed_output(tmp_path, monkeypatch):
    cancel = Event()
    original_fsync = audit.os.fsync

    def cancel_at_final_byte(fd):
        original_fsync(fd)
        cancel.set()

    monkeypatch.setattr(audit.os, "fsync", cancel_at_final_byte)
    with expect_failure("NATIVE_AUDIT_INTERRUPTED"):
        audit._publish(tmp_path / "result.json", b'{"complete":true}\n', cancel)
    assert list(tmp_path.iterdir()) == []


def test_cli_returns_explicit_failure_without_creating_report(tmp_path, monkeypatch, capsys):
    target = tmp_path / "audit.json"
    monkeypatch.setattr(
        audit.sys,
        "argv",
        ["native_audit", "MODIS", "--manifest", "manifest", "--output", str(target)]
        + [str(Path("same"))] * 4,
    )
    assert audit.main() == 1
    assert capsys.readouterr().err.strip() == "NATIVE_AUDIT_INPUT_SET"
    assert not target.exists()


def test_reader_window_must_match_the_approved_native_pair():
    actual = tuple(datetime.fromisoformat(value) for value in audit.SELECTED_WINDOWS["MODIS"])
    audit._require_window("MODIS", actual)
    with expect_failure("NATIVE_AUDIT_TIMING"):
        audit._require_window("VIIRS", actual)
