"""Private storage for immutable synthetic response bytes."""

import os
import re
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from ..identity import asset_id
from .transport import AdmittedBody

_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


class StorageFailure(Exception):
    """Storage error carrying a constant, credential-free reason."""


@dataclass(frozen=True)
class RawAssetReference:
    asset_id: str
    sha256: str
    size_bytes: int
    locator: str
    data_origin: str = "SYNTHETIC"


@contextmanager
def _private_directory(root: Path) -> Iterator[int]:
    if ".." in root.parts or root.anchor not in {"", "/"}:
        raise StorageFailure("UNSAFE_OUTPUT_PATH")
    directory = os.open("/", _DIRECTORY)
    try:
        for segment in root.absolute().parts[1:]:
            child = os.open(segment, _DIRECTORY, dir_fd=directory)
            os.close(directory)
            directory = child
        info = os.fstat(directory)
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise StorageFailure("UNSAFE_OUTPUT_PATH")
        yield directory
    finally:
        os.close(directory)


def _read_existing(directory: int, name: str, expected: bytes) -> None:
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as existing:
        info = os.fstat(existing.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.geteuid()
            or stat.S_IMODE(info.st_mode) != 0o400
            or info.st_size != len(expected)
            or existing.read(len(expected) + 1) != expected
        ):
            raise StorageFailure("RAW_ASSET_CONFLICT")


class SyntheticAssetStore:
    """Publish byte-identical assets once into an existing private directory."""

    _origin = "SYNTHETIC"

    def __init__(self, root: Path, *, identity: tuple[int, int] | None = None) -> None:
        self._root = root
        self._identity = identity

    def _check_identity(self, directory: int) -> None:
        if self._identity is not None:
            info = os.fstat(directory)
            if self._identity != (info.st_dev, info.st_ino):
                raise StorageFailure("RAW_ASSET_DIRECTORY_MISMATCH")

    def validate(self) -> None:
        try:
            with _private_directory(self._root) as directory:
                self._check_identity(directory)
        except OSError:
            raise StorageFailure("UNSAFE_OUTPUT_PATH") from None

    def retain(self, body: AdmittedBody) -> RawAssetReference:
        match = re.fullmatch(r"asset:([0-9a-f]{64})", body.identity)
        if match is None or asset_id(body.data) != body.identity:
            raise StorageFailure("RAW_ASSET_CONFLICT")
        digest = match[1]
        name = f"{self._origin.lower()}-{digest}.csv"
        temporary = f".tmp-{uuid4().hex}"
        try:
            with _private_directory(self._root) as directory:
                self._check_identity(directory)
                fd = os.open(
                    temporary,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=directory,
                )
                try:
                    with os.fdopen(fd, "wb") as output:
                        output.write(body.data)
                        output.flush()
                        os.fchmod(output.fileno(), 0o400)
                        os.fsync(output.fileno())
                    try:
                        os.link(
                            temporary,
                            name,
                            src_dir_fd=directory,
                            dst_dir_fd=directory,
                            follow_symlinks=False,
                        )
                    except FileExistsError:
                        try:
                            _read_existing(directory, name, body.data)
                        except OSError:
                            raise StorageFailure("RAW_ASSET_CONFLICT") from None
                    os.fsync(directory)
                finally:
                    os.unlink(temporary, dir_fd=directory)
        except OSError:
            raise StorageFailure("RAW_STORAGE_FAILURE") from None
        return RawAssetReference(body.identity, digest, len(body.data), name, self._origin)


class _ProductionAssetStore(SyntheticAssetStore):
    """Use the same immutable publication protocol for provider evidence."""

    _origin = "REAL"
