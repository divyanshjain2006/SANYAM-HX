"""Byte-level source integrity without resolving provider locators."""

import hashlib
from collections.abc import Mapping
from pathlib import Path

from ..errors import require


def sha256_file(path: Path) -> str:
    """Hash the exact bytes of an explicitly selected local file."""
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verify_bytes(content: bytes, sha256: str, *, size_bytes: int | None = None) -> None:
    require(
        size_bytes is None or len(content) == size_bytes,
        "SIZE_MISMATCH",
        "Artifact byte count disagrees with declared size.",
    )
    require(
        hashlib.sha256(content).hexdigest() == sha256,
        "CHECKSUM_MISMATCH",
        "Artifact bytes disagree with declared SHA-256.",
    )


def artifact_bytes(artifacts: Mapping[str, bytes], ref: str) -> bytes:
    """Resolve only exact keys supplied by the caller."""
    content = artifacts.get(ref)
    require(
        isinstance(content, bytes), "MISSING_ARTIFACT", "Referenced artifact bytes are missing."
    )
    return content
