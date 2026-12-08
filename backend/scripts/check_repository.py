"""Scan staged or committed Git blobs for high-confidence data handling violations."""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import PurePosixPath

MAX_BYTES = 512 * 1024
SKH_DOCUMENT = "research/references/SKH_MASTER_Documentation.md"
# Match the pinned size before reading the blob, then check its digest.
SIZE_EXCEPTIONS = {
    SKH_DOCUMENT: (683427, "6161ddbc3a80fa29fbe62c33fdcbdb5ade1be269ee038335263ebc6a23ffe71d"),
}
LOCAL_DIRS = {
    ".venv",
    "venv",
    "env",
    ".conda",
    "node_modules",
    "__pycache__",
    ".hypothesis",
    ".credentials",
    ".secrets",
    ".earthdata",
}
RAW_ROOTS = (
    "datasets/raw/",
    "datasets/processed/",
    "datasets/standardized/",
    "datasets/downloads/",
    "datasets/reference/",
    "datasets/cache/",
    "validation/reference_data/",
    "results/",
    "evidence/processing_logs/",
)
CREDENTIAL_FILE = re.compile(
    r"^(?:\.netrc(?:\.local)?|_netrc|\.urs_cookies.*|\.earthdata(?:-token.*)?|"
    r"earthdata-token.*|firms-(?:token|key).*|service-account.*\.json|tokens\.local\.json|"
    r".*\.token(?:\.json)?|\.npmrc(?:\.local)?|\.pypirc|pip\.conf\.local)$"
)
PRIVATE_SUFFIX = re.compile(r"\.(?:pem|key|p12|pfx)$")
DATABASE = re.compile(r"\.(?:db|sqlite3?)(?:-(?:wal|shm|journal))?$")
DATA_ARTIFACT = re.compile(
    r"\.(?:hdf[45]?|h5|he5|hdf-eos|nc4?|tiff?|gpkg|parquet)(?:\.(?:gz|zip|bz2|xz))?$"
)
PRIVATE_KEY = re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----")
TOKEN_ASSIGNMENT = re.compile(
    rb"(?mi)^\s*(?:export\s+)?(?:NASA_FIRMS_MAP_KEY|EARTHDATA_TOKEN)\s*=\s*[\"']?([A-Za-z0-9_./+=-]{8,})"
)


def path_violations(path, size):
    normalized = path.casefold()
    parts = PurePosixPath(normalized).parts
    name = parts[-1]
    if LOCAL_DIRS.intersection(parts[:-1]) or name in {"pyvenv.cfg", ".coverage"}:
        yield "local runtime artifact"
    if (name == ".env" or name.startswith(".env.")) and name != ".env.example":
        yield "local environment file"
    if CREDENTIAL_FILE.fullmatch(name) or PRIVATE_SUFFIX.search(name):
        yield "credential filename"
    if DATABASE.search(name):
        yield "local database artifact"
    if DATA_ARTIFACT.search(name) or any(p.endswith(".zarr") for p in parts):
        yield "native or bulk geospatial data"
    if normalized.startswith(RAW_ROOTS) and not (name == ".gitkeep" and size == 0):
        yield "local data or generated output path"


def content_violations(data, *, documented_example_line=None):
    if PRIVATE_KEY.search(data):
        yield "private key marker"
    for match in TOKEN_ASSIGNMENT.finditer(data):
        line = data.count(b"\n", 0, match.start(1)) + 1
        if line != documented_example_line or not re.fullmatch(rb"your_[a-z_]+", match[1].lower()):
            yield "credential assignment marker"
            break


def git(*args):
    return subprocess.check_output(("git", *args))


def selected_blobs(staged):
    listing = git("ls-files", "--stage", "-z") if staged else git("ls-tree", "-r", "-z", "HEAD")
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        header, path = entry.split(b"\t", 1)
        mode, middle, last = header.decode("ascii").split()
        if staged and last != "0":
            raise ValueError("Resolve unmerged index paths before scanning")
        if mode != "160000":
            yield path.decode("utf-8", "surrogateescape"), middle if staged else last


def scan(staged):
    count = violations = 0
    for path, oid in selected_blobs(staged):
        count += 1
        size = int(git("cat-file", "-s", oid))
        issues = list(path_violations(path, size))
        exception = SIZE_EXCEPTIONS.get(path)
        matching_size = exception is not None and size == exception[0]
        if size > MAX_BYTES and not matching_size:
            issues.append(f"blob exceeds {MAX_BYTES} bytes")
        elif not issues:
            data = git("cat-file", "blob", oid)
            expected_bytes = matching_size and hashlib.sha256(data).hexdigest() == exception[1]
            if size > MAX_BYTES and not expected_bytes:
                issues.append("reviewed size exception checksum changed")
            # The pinned SKH Markdown has one example assignment inside a fenced block.
            issues.extend(
                content_violations(
                    data,
                    documented_example_line=2627
                    if path == SKH_DOCUMENT and expected_bytes
                    else None,
                )
            )
        for issue in issues:
            # JSON quoting prevents a filename from injecting extra diagnostic lines.
            print(f"{json.dumps(path)}: {issue}")
        violations += len(issues)
    print(f"Scanned {count} {'index' if staged else 'HEAD'} paths. Violations: {violations}.")
    return int(bool(violations))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--head", action="store_true", help="scan the committed checkout")
    mode.add_argument(
        "--staged", action="store_true", help="scan the full index, including staged changes"
    )
    raise SystemExit(scan(parser.parse_args().staged))
