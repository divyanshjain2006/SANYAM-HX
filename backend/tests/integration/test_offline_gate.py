"""Keep the offline entry point from accepting a pytest session that skipped its checks."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

CONFTEST = Path(__file__).resolve().parents[1] / "conftest.py"


@pytest.mark.integration
@pytest.mark.regression
@pytest.mark.parametrize(
    ("body", "extra", "exit_code", "diagnostic"),
    [
        ("pass", [], 0, "1 passed"),
        ("pass", ["--collect-only"], 1, "requires actual test passes"),
        ("pytest.skip('example')", [], 1, "requires actual test passes"),
        ("pytest.xfail('example')", [], 1, "requires actual test passes"),
        ("assert False", [], 1, "1 failed"),
    ],
)
def test_offline_gate_exit_status(tmp_path, body, extra, exit_code, diagnostic):
    (tmp_path / "conftest.py").write_bytes(CONFTEST.read_bytes())
    (tmp_path / "test_example.py").write_text(
        f"import pytest\n\ndef test_example():\n    {body}\n", encoding="utf-8"
    )
    env = dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_PLUGINS", None)
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--require-offline-tests",
            *extra,
        ],
        cwd=tmp_path,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )
    assert result.returncode == exit_code, result.stdout + result.stderr
    assert diagnostic in result.stdout
