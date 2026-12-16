"""Single-use grants issued through a protected local operator directory."""

import hashlib
import json
import os
import re
import ssl
import stat
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from .csv_profiles import AVAILABILITY_HEADER, CsvFailure, availability, parse_csv
from .journal import (
    BatchTiming,
    JournalError,
    _read,
    _strict_json,
    prefix_digest,
    verified_prefix,
    verify_deadlines,
)
from .scope import BATCH_SECONDS, PILOT, PILOT_ID, REQUESTS, Request
from .storage import StorageFailure, _private_directory

PRODUCTION_AUTHORITY = Path("/etc/sanyam-hx/acquisition")
_ID = re.compile(r"[0-9a-f]{32}")
_NAME = re.compile(r"[a-z][a-z0-9-]{1,62}")
_SHA = re.compile(r"[0-9a-f]{64}")
_REVISION = re.compile(r"[0-9a-f]{40}")
_DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
_RECORD_LIMIT = 32 * 1024
_POLICY_FIELDS = {
    "mode",
    "deployment_id",
    "runner_uid",
    "api_uid",
    "source_revision",
    "credential_channel",
    "tls_sha256",
    "resolver_sha256",
    "deployment_evidence_sha256",
    "ledger_device",
    "ledger_inode",
}
_GRANT_FIELDS = {
    "version",
    "mode",
    "grant_id",
    "owner_approval",
    "deployment_sha256",
    "scope",
    "credential_channel",
    "journal_id",
    "journal_device",
    "journal_inode",
    "asset_device",
    "asset_inode",
    "issued_at",
    "expires_at",
}


class AuthorizationError(PermissionError):
    """A bounded, credential-free authorization diagnostic."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _match(pattern: re.Pattern, value: object) -> bool:
    return type(value) is str and pattern.fullmatch(value) is not None


def _encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def scope_document() -> dict:
    """Return the exact grant scope derived from the accepted pilot constants."""
    return json.loads(
        _encode(
            {
                **asdict(PILOT),
                "first_day": PILOT.first_day.isoformat(),
                "last_day": PILOT.last_day.isoformat(),
                "pilot_id": PILOT_ID,
                "batch_seconds": BATCH_SECONDS,
            }
        )
    )


def _decode(data: bytes) -> dict:
    try:
        payload = _strict_json(data)
        if type(payload) is not dict:
            raise ValueError
        return payload
    except (UnicodeError, ValueError, RecursionError):
        raise AuthorizationError("INVALID_AUTHORIZATION_RECORD") from None


def _regular(directory: int, name: str, owner: int, limit: int, *, secret: bool = False) -> bytes:
    fd = os.open(name, _READ, dir_fd=directory)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != owner
            or info.st_nlink != 1
            or info.st_mode & 0o022
            or (secret and stat.S_IMODE(info.st_mode) not in (0o400, 0o440))
            or not 0 < info.st_size <= limit
        ):
            raise AuthorizationError("UNSAFE_AUTHORIZATION_FILE")
        data = source.read(limit + 1)
        if len(data) != info.st_size:
            raise AuthorizationError("INVALID_AUTHORIZATION_RECORD")
        return data


@contextmanager
def _root_owned(path: Path) -> Iterator[int]:
    """Walk a fixed privileged path without permitting symlink or writable ancestry."""
    if not path.is_absolute() or ".." in path.parts:
        raise AuthorizationError("UNSAFE_AUTHORITY_PATH")
    fd = os.open("/", _DIRECTORY)
    try:
        info = os.fstat(fd)
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise AuthorizationError("UNSAFE_AUTHORITY_PATH")
        for part in path.parts[1:]:
            next_fd = os.open(part, _DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            info = os.fstat(fd)
            if info.st_uid != 0 or info.st_mode & 0o022:
                raise AuthorizationError("UNSAFE_AUTHORITY_PATH")
        yield fd
    finally:
        os.close(fd)


def _system_file(path: Path, limit: int) -> bytes:
    # Only root-managed leaf links are allowed. Resolving an unchecked link
    # chain would allow a writable intermediate link to redirect the resolver.
    for _ in range(16):
        with _root_owned(path.parent) as directory:
            info = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
            if info.st_uid != 0:
                raise AuthorizationError("UNSAFE_SYSTEM_POLICY_FILE")
            if not stat.S_ISLNK(info.st_mode):
                return _regular(directory, path.name, 0, limit)
            target = os.readlink(path.name, dir_fd=directory)
        path = Path(os.path.normpath(path.parent / target))
    raise AuthorizationError("UNSAFE_SYSTEM_POLICY_FILE")


@dataclass(frozen=True)
class Grant:
    evidence: dict
    journal_dir: Path
    asset_dir: Path
    authority_identity: tuple[int, int]
    ledger_identity: tuple[int, int]
    journal_identity: tuple[int, int]
    asset_identity: tuple[int, int]
    expires_at: int
    issued_at: int
    tls_sha256: str
    resolver_sha256: str
    deployment_evidence_sha256: str


def _identity(directory: int) -> tuple[int, int]:
    info = os.fstat(directory)
    return info.st_dev, info.st_ino


@contextmanager
def _private_child(root: int, name: str, expected: tuple[int, int]) -> Iterator[int]:
    fd = os.open(name, _DIRECTORY, dir_fd=root)
    try:
        info = os.fstat(fd)
        if (
            info.st_uid != os.geteuid()
            or info.st_mode & 0o077
            or (info.st_dev, info.st_ino) != expected
        ):
            raise AuthorizationError("AUTHORIZATION_DIRECTORY_MISMATCH")
        yield fd
    finally:
        os.close(fd)


@dataclass(frozen=True)
class Authority:
    """Production is resolved from a fixed root-owned location, never from a caller."""

    root: Path
    mode: str

    @contextmanager
    def _open(self) -> Iterator[tuple[int, int]]:
        try:
            if self.mode == "PRODUCTION" and self.root == PRODUCTION_AUTHORITY:
                if sys.platform != "linux":
                    raise AuthorizationError("UNSUPPORTED_PRODUCTION_PLATFORM")
                with _root_owned(self.root) as fd:
                    yield fd, 0
            elif self.mode == "LOOPBACK":
                with _private_directory(self.root) as fd:
                    yield fd, os.geteuid()
            else:
                raise AuthorizationError("INVALID_AUTHORITY")
        except AuthorizationError:
            raise
        except (OSError, StorageFailure):
            raise AuthorizationError("DATA-03_AUTHORITY_UNAVAILABLE") from None

    def load(self, grant_id: str) -> Grant:
        if not _match(_ID, grant_id):
            raise AuthorizationError("INVALID_GRANT_ID")
        with self._open() as (root, owner):
            policy_bytes = _regular(root, "deployment.json", owner, _RECORD_LIMIT)
            data = _regular(root, f"grant-{grant_id}.json", owner, _RECORD_LIMIT)
            policy = _decode(policy_bytes)
            record = _decode(data)
            if (
                set(policy) != _POLICY_FIELDS
                or policy["mode"] != self.mode
                or type(policy["runner_uid"]) is not int
                or policy["runner_uid"] != os.geteuid()
                or os.getuid() != os.geteuid()
                or type(policy["api_uid"]) is not int
                or policy["api_uid"] <= 0
                or policy["api_uid"] == os.geteuid()
                or (self.mode == "PRODUCTION" and os.geteuid() == 0)
                or not _match(_NAME, policy["deployment_id"])
                or not _match(_NAME, policy["credential_channel"])
                or not _match(_REVISION, policy["source_revision"])
                or any(
                    type(policy[key]) is not int or policy[key] < 0
                    for key in ("ledger_device", "ledger_inode")
                )
                or any(
                    not _match(_SHA, policy[key])
                    for key in ("tls_sha256", "resolver_sha256", "deployment_evidence_sha256")
                )
            ):
                raise AuthorizationError("DEPLOYMENT_POLICY_MISMATCH")
            try:
                valid = (
                    set(record) == _GRANT_FIELDS
                    and type(record["version"]) is int
                    and record["version"] == 1
                    and record["mode"] == self.mode
                    and record["grant_id"] == grant_id
                    and _match(_NAME, record["owner_approval"])
                    and _match(_ID, record["journal_id"])
                    and record["deployment_sha256"] == _sha(policy_bytes)
                    and record["credential_channel"] == policy["credential_channel"]
                    and _encode(record["scope"]) == _encode(scope_document())
                    and all(
                        type(record[field]) is int and 0 <= record[field] <= 253402300799
                        for field in ("issued_at", "expires_at")
                    )
                    and all(
                        type(record[field]) is int and record[field] >= 0
                        for field in (
                            "journal_device",
                            "journal_inode",
                            "asset_device",
                            "asset_inode",
                        )
                    )
                )
            except (ValueError, RecursionError):
                valid = False
            if not valid:
                raise AuthorizationError("GRANT_SCOPE_OR_BINDING_MISMATCH")
            grant = Grant(
                evidence={
                    "grant_id": grant_id,
                    "grant_sha256": _sha(data),
                    "deployment_sha256": _sha(policy_bytes),
                    "mode": self.mode,
                    "journal_id": record["journal_id"],
                    "owner_approval": record["owner_approval"],
                    "deployment_id": policy["deployment_id"],
                    "source_revision": policy["source_revision"],
                    "credential_channel": policy["credential_channel"],
                },
                journal_dir=self.root / ("journal-" + record["journal_id"]),
                asset_dir=self.root / ("assets-" + record["journal_id"]),
                authority_identity=_identity(root),
                ledger_identity=(policy["ledger_device"], policy["ledger_inode"]),
                journal_identity=(record["journal_device"], record["journal_inode"]),
                asset_identity=(record["asset_device"], record["asset_inode"]),
                expires_at=record["expires_at"],
                issued_at=record["issued_at"],
                tls_sha256=policy["tls_sha256"],
                resolver_sha256=policy["resolver_sha256"],
                deployment_evidence_sha256=policy["deployment_evidence_sha256"],
            )
            self._check_live(root, owner, grant)
            try:
                with (
                    _private_child(root, grant.journal_dir.name, grant.journal_identity) as journal,
                    _private_child(root, grant.asset_dir.name, grant.asset_identity) as assets,
                    _private_child(root, "consumed", grant.ledger_identity),
                ):
                    if _identity(journal) == _identity(assets):
                        raise AuthorizationError("AUTHORIZATION_DIRECTORY_MISMATCH")
            except OSError:
                raise AuthorizationError("JOURNAL_OR_ASSET_IDENTITY_MISMATCH") from None
        return grant

    def _check_live(self, root: int, owner: int, grant: Grant) -> None:
        if not grant.issued_at <= time.time() < grant.expires_at:
            raise AuthorizationError("GRANT_OUTSIDE_VALIDITY")
        try:
            os.stat(f"revoked-{grant.evidence['grant_id']}", dir_fd=root, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise AuthorizationError("GRANT_REVOKED")
        evidence = _regular(root, "deployment-evidence.json", owner, _RECORD_LIMIT)
        if _sha(evidence) != grant.deployment_evidence_sha256:
            raise AuthorizationError("DEPLOYMENT_EVIDENCE_MISMATCH")

    def recheck(self, grant: Grant) -> None:
        if self.load(grant.evidence["grant_id"]) != grant:
            raise AuthorizationError("GRANT_CHANGED")

    def validate_environment(self, grant: Grant) -> str | None:
        """Pin the production system trust and configured local resolver inputs."""
        if self.mode != "PRODUCTION":
            return None
        try:
            system_ca = ssl.get_default_verify_paths().openssl_cafile
            trust = _system_file(Path(system_ca), 2 * 1024 * 1024)
            resolver = _system_file(Path("/etc/resolv.conf"), _RECORD_LIMIT)
            if _sha(trust) != grant.tls_sha256 or _sha(resolver) != grant.resolver_sha256:
                raise AuthorizationError("TLS_OR_RESOLVER_POLICY_MISMATCH")
            return trust.decode("ascii")
        except AuthorizationError:
            raise
        except (OSError, UnicodeError, RuntimeError, TypeError):
            raise AuthorizationError("DEPLOYMENT_PREREQUISITES_MISSING") from None

    def credential(self, grant: Grant) -> bytes:
        if self.mode != "PRODUCTION":
            raise AuthorizationError("PRODUCTION_CREDENTIAL_CHANNEL_REQUIRED")
        self.recheck(grant)
        with self._bound(grant) as (root, owner):
            return _regular(
                root,
                "secret-" + grant.evidence["credential_channel"],
                owner,
                129,
                secret=True,
            ).removesuffix(b"\n")

    @contextmanager
    def _bound(self, grant: Grant) -> Iterator[tuple[int, int]]:
        with self._open() as (root, owner):
            if (
                _identity(root) != grant.authority_identity
                or _sha(_regular(root, "deployment.json", owner, _RECORD_LIMIT))
                != grant.evidence["deployment_sha256"]
                or _sha(
                    _regular(root, f"grant-{grant.evidence['grant_id']}.json", owner, _RECORD_LIMIT)
                )
                != grant.evidence["grant_sha256"]
            ):
                raise AuthorizationError("GRANT_CHANGED")
            self._check_live(root, owner, grant)
            yield root, owner

    def _claim(self, grant: Grant, name: str, data: dict, duplicate: str) -> None:
        with (
            self._bound(grant) as (root, _),
            _private_child(root, "consumed", grant.ledger_identity) as directory,
        ):
            try:
                fd = os.open(
                    name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                    0o600,
                    dir_fd=directory,
                )
            except FileExistsError:
                raise AuthorizationError(duplicate) from None
            with os.fdopen(fd, "wb") as output:
                output.write(_encode(data))
                output.flush()
                os.fsync(output.fileno())
            os.fsync(directory)

    def clock_id(self) -> str:
        if self.mode == "LOOPBACK":
            return "LOOPBACK"
        try:
            value = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
        except (OSError, UnicodeError):
            raise AuthorizationError("BOOT_CLOCK_UNAVAILABLE") from None
        if not re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value):
            raise AuthorizationError("BOOT_CLOCK_UNAVAILABLE")
        return value

    def consume(self, grant: Grant, run_id: str, timing: BatchTiming) -> None:
        self.recheck(grant)
        self._claim(
            grant,
            "pilot-" + PILOT_ID,
            {**grant.evidence, "run_id": run_id, "timing": asdict(timing)},
            "GRANT_ALREADY_CONSUMED",
        )

    def reserve_worker_slot(self, grant: Grant, run_id: str, reservation: dict) -> None:
        self._claim(
            grant,
            f"dispatch-{grant.evidence['grant_id']}-{reservation['number']}",
            {"run_id": run_id, "reservation": reservation},
            "WORKER_SLOT_ALREADY_RESERVED",
        )

    def _verify_standard_stream(
        self, grant: Grant, request: Request, reservation: dict, control: dict | None
    ) -> None:
        if control is None:
            if (
                request.number != 1
                or reservation["eligibility"] is not None
                or reservation["control_sha256"] is not None
            ):
                raise AuthorizationError("UNVERIFIED_STANDARD_STREAM")
            return
        asset = control["asset"]
        checksum = asset["sha256"]
        size = asset["size_bytes"]
        availability_request = REQUESTS[0]
        origin = "REAL" if self.mode == "PRODUCTION" else "SYNTHETIC"
        name = f"{origin.lower()}-{checksum}.csv"
        if (
            not _match(_SHA, checksum)
            or reservation["control_sha256"] != checksum
            or asset["asset_id"] != f"asset:{checksum}"
            or asset["data_origin"] != origin
            or asset["locator"] != name
            or type(size) is not int
            or not 0 < size <= availability_request.byte_limit
        ):
            raise AuthorizationError("UNVERIFIED_STANDARD_STREAM")
        with (
            self._bound(grant) as (root, _),
            _private_child(root, grant.asset_dir.name, grant.asset_identity) as directory,
        ):
            body = _regular(directory, name, os.geteuid(), availability_request.byte_limit)
        if len(body) != size or _sha(body) != checksum:
            raise AuthorizationError("UNVERIFIED_STANDARD_STREAM")
        # The receiver admits only its approved CSV encodings. UTF-8 can also decode ASCII.
        rows = parse_csv(body, AVAILABILITY_HEADER, availability_request.row_limit, None)
        result = availability(rows)[request.source]
        if result.reason != "ELIGIBLE" or result.as_evidence() != reservation["eligibility"]:
            raise AuthorizationError("UNVERIFIED_STANDARD_STREAM")

    def claim_worker_slot(
        self, grant: Grant, run_id: str, slot: int, inherited_deadline: float
    ) -> float:
        self.recheck(grant)
        if type(slot) is not int or not 1 <= slot <= len(REQUESTS):
            raise AuthorizationError("UNRESERVED_WORKER_SLOT")
        request = REQUESTS[slot - 1]
        try:
            with (
                self._bound(grant) as (root, _),
                _private_child(root, "consumed", grant.ledger_identity) as ledger,
                _private_child(root, grant.journal_dir.name, grant.journal_identity) as journal,
            ):
                state = _read(journal)
                if (
                    state is None
                    or state["batch_state"] != "RUNNING"
                    or state["run_id"] != run_id
                    or state.get("authorization") != grant.evidence
                ):
                    raise AuthorizationError("UNRESERVED_WORKER_SLOT")
                batch = state["timing"]
                entry = state["slots"][slot - 1]
                if entry["state"] != "DISPATCHED" or entry["source"] != request.source:
                    raise AuthorizationError("UNRESERVED_WORKER_SLOT")
                reservation = entry["reservation"]
                pilot = _decode(_regular(ledger, "pilot-" + PILOT_ID, os.geteuid(), _RECORD_LIMIT))
                dispatch = _decode(
                    _regular(
                        ledger,
                        f"dispatch-{grant.evidence['grant_id']}-{slot}",
                        os.geteuid(),
                        _RECORD_LIMIT,
                    )
                )
                if (
                    _encode(pilot) != _encode({**grant.evidence, "run_id": run_id, "timing": batch})
                    or _encode(dispatch) != _encode({"run_id": run_id, "reservation": reservation})
                    or type(reservation["number"]) is not int
                    or reservation["number"] != slot
                    or reservation["source"] != request.source
                ):
                    raise AuthorizationError("GRANT_RESERVATION_MISMATCH")
                clock_id = self.clock_id()
                verify_deadlines(clock_id, batch, reservation, inherited_deadline)
                prefix = state["slots"][: slot - 1]
                control = verified_prefix(prefix, request)
                if prefix_digest(prefix) != reservation["prefix_sha256"]:
                    raise AuthorizationError("GRANT_RESERVATION_MISMATCH")
                self._verify_standard_stream(grant, request, reservation, control)
            self._claim(
                grant,
                f"worker-{grant.evidence['grant_id']}-{slot}",
                {"run_id": run_id, "reservation": reservation},
                "WORKER_SLOT_ALREADY_CLAIMED",
            )
            self.recheck(grant)
            return verify_deadlines(clock_id, batch, reservation, inherited_deadline)
        except AuthorizationError:
            raise
        except (
            OSError,
            StorageFailure,
            JournalError,
            CsvFailure,
            KeyError,
            ValueError,
            TypeError,
            IndexError,
        ):
            raise AuthorizationError("UNVERIFIED_WORKER_RESERVATION") from None


def production_authority() -> Authority:
    return Authority(PRODUCTION_AUTHORITY, "PRODUCTION")
