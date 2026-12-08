import subprocess

import pytest

from verify_environment import isolated_repository_venv, main, tool_version


@pytest.mark.unit
def test_reported_missing_tool_and_nonstandard_output(monkeypatch):
    def result(*args, **kwargs):
        return subprocess.CompletedProcess(args, 0, stdout="unexpected output")

    monkeypatch.setattr(subprocess, "run", result)
    assert tool_version("node", r"v(\d+\.\d+\.\d+)") is None

    def missing(*args, **kwargs):
        raise FileNotFoundError("synthetic missing executable")

    monkeypatch.setattr(subprocess, "run", missing)
    assert tool_version("node", r"v(\d+\.\d+\.\d+)") is None


@pytest.mark.unit
def test_repository_venv_requires_no_system_packages(tmp_path, monkeypatch):
    env = tmp_path / ".venv"
    env.mkdir()
    cfg = env / "pyvenv.cfg"
    monkeypatch.setattr("sys.prefix", str(env))
    assert not isolated_repository_venv(tmp_path)
    cfg.write_text("include-system-site-packages = false\n")
    assert isolated_repository_venv(tmp_path)
    cfg.write_text("include-system-site-packages = true\n")
    assert not isolated_repository_venv(tmp_path)


@pytest.mark.unit
def test_incompatible_platform_cannot_pass(monkeypatch, capsys):
    monkeypatch.setattr("verify_environment.platform.system", lambda: "Darwin")
    assert main() == 1
    assert "Linux x86-64" in capsys.readouterr().err
