import hashlib
import subprocess

import pytest

import check_repository
from check_repository import content_violations, path_violations, scan


@pytest.mark.unit
@pytest.mark.parametrize(
    "path",
    [
        "backend/.env",
        "backend/.env.test",
        "a/local.P12",
        "a/.urs_cookies.cache",
        "a/_netrc",
        "earthdata-token.txt",
        "a/service-account-fixture.json",
        "a/.venv/bin/python",
        ".hypothesis/constants/example",
        "a/observations.sqlite3-wal",
        "a/granule.HDF.gz",
        "a/demo.ZARR/metadata",
        "datasets/raw/file.csv",
        "results/python/generated.csv",
        "evidence/processing_logs/run.jsonl",
    ],
)
def test_refuses_prohibited_paths(path):
    assert list(path_violations(path, 0))


@pytest.mark.unit
@pytest.mark.parametrize(
    "path",
    [
        ".env.example",
        "results/python/.gitkeep",
        "evidence/test_reports/review.md",
        "datasets/manifests/fixture.json",
    ],
)
def test_permits_repository_artifacts(path):
    assert not list(path_violations(path, 0))


@pytest.mark.unit
def test_flags_only_synthetic_sensitive_markers():
    marker = b"-----BEGIN " + b"PRIVATE KEY-----"
    assert list(content_violations(marker)) == ["private key marker"]
    fixture = b"EARTHDATA_TOKEN=" + b"synthetic_example_only"
    assert list(content_violations(fixture)) == ["credential assignment marker"]
    assert not list(content_violations(b"# EARTHDATA_TOKEN=\n"))


@pytest.mark.integration
def test_index_scanner_reads_staged_bytes_instead_of_worktree(tmp_path, monkeypatch, capsys):
    def git(*args):
        subprocess.run(("git", *args), check=True, capture_output=True, cwd=tmp_path)

    git("init", "-q")
    fixture = tmp_path / "fixture.md"
    fixture.write_bytes(b"EARTHDATA_TOKEN=" + b"synthetic_example_only")
    git("add", "fixture.md")
    fixture.write_text("Worktree intentionally differs from index.\n")
    monkeypatch.chdir(tmp_path)
    assert scan(staged=True) == 1
    output = capsys.readouterr().out
    assert "credential assignment marker" in output
    assert "synthetic_example_only" not in output


@pytest.mark.regression
def test_documentation_example_does_not_create_a_global_secret_exception():
    placeholder = b"EARTHDATA_TOKEN=" + b"your_documented_example"
    assert list(content_violations(placeholder)) == ["credential assignment marker"]
    assert not list(content_violations(placeholder, documented_example_line=1))
    assert list(content_violations(b"\n" + placeholder, documented_example_line=1))


@pytest.mark.regression
def test_pinned_skh_example_cannot_hide_findings_in_another_file(monkeypatch, capsys):
    placeholder = b"EARTHDATA_TOKEN=" + b"your_documented_example"
    other_secret = b"-----BEGIN " + b"PRIVATE KEY-----"
    data = b"\n" * 2626 + placeholder + b"\n" + other_secret
    skh = check_repository.SKH_DOCUMENT
    other = "research/references/synthetic.md"
    exception = (len(data), hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(check_repository, "SIZE_EXCEPTIONS", {skh: exception, other: exception})
    monkeypatch.setattr(check_repository, "selected_blobs", lambda _: [(skh, "id"), (other, "id")])
    monkeypatch.setattr(
        check_repository,
        "git",
        lambda _, operation, oid: str(len(data)).encode() if operation == "-s" else data,
    )
    assert scan(staged=True) == 1
    output = capsys.readouterr().out
    assert f'"{skh}": private key marker' in output
    assert f'"{skh}": credential assignment marker' not in output
    assert f'"{other}": credential assignment marker' in output


@pytest.mark.regression
def test_unexpected_exception_size_is_rejected_before_loading_blob(monkeypatch, capsys):
    skh = check_repository.SKH_DOCUMENT
    monkeypatch.setattr(check_repository, "selected_blobs", lambda _: [(skh, "id")])

    def git(_, operation, oid):
        assert operation == "-s", "oversized unpinned blobs must not be loaded"
        return b"1000000"

    monkeypatch.setattr(check_repository, "git", git)
    assert scan(staged=True) == 1
    assert "blob exceeds 524288 bytes" in capsys.readouterr().out
