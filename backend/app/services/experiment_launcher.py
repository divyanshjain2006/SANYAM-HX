"""Explicit local launcher for a provisioned synthetic grouped-sensitivity profile."""

import argparse
import os
import platform
import re
import stat
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from time import monotonic
from uuid import uuid4

from backend.app.api.application import create_app
from backend.app.api.uvicorn_protocol import WireTargetHTTPProtocol
from backend.app.config import Settings
from backend.app.persistence.grouped_budget import PHYSICAL_QUOTA, StorePermit
from backend.scientific_core import parse_json

from .experiment_controller import Controller, HeldSlice, _slice_path
from .experiment_ipc import LinuxCompute, compute_entry
from .experiment_systemd import UnitManager
from .experiment_worker import GroupWorker, WorkerIdentity
from .experiments import Experiments
from .int01 import SyntheticVerification

_ROOT = Path("/etc/sanyam-hx/api03")
_RUNTIME = Path("/run/sanyam-api03")


def _root_path(path: Path, *, directory=False) -> None:
    if path.resolve(strict=True) != path:
        raise ValueError("Registered paths must be absolute and direct.")
    for current in (path, *path.parents):
        info = current.lstat()
        if info.st_uid != 0 or info.st_mode & 0o022:
            raise ValueError("Registered control files require root-owned nonwritable ancestry.")
        if (
            current == path
            and not directory
            and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1)
        ):
            raise ValueError("Registered control file must be a unique regular file.")


@dataclass(frozen=True, slots=True)
class Profile:
    store_id: str
    database: Path
    db_device: int
    db_inode: int
    storage: Path
    worker_uid: int
    worker_gid: int
    compute_uid: int
    compute_gid: int
    http_uid: int
    qc_exclusion_ids: tuple[str, ...]

    @property
    def runtime(self):
        return _RUNTIME / self.store_id

    @classmethod
    def load(cls, identifier: str):
        path = _ROOT / f"{identifier}.json"
        _root_path(path)
        if path.stat().st_size > 8192:
            raise ValueError("Registered grouped-profile document is too large.")
        values = parse_json(path.read_bytes())
        values["database"] = Path(values["database"])
        values["storage"] = Path(values["storage"])
        values["qc_exclusion_ids"] = tuple(values["qc_exclusion_ids"])
        profile = cls(store_id=identifier, **values)
        _root_path(profile.runtime, directory=True)
        for value in (
            profile.worker_uid,
            profile.worker_gid,
            profile.compute_uid,
            profile.compute_gid,
            profile.http_uid,
        ):
            if type(value) is not int or value <= 0:
                raise ValueError("Grouped service identities must be distinct non-root accounts.")
        if profile.worker_uid != profile.http_uid:
            raise ValueError("HTTP and worker require the same private SQLite publisher account.")
        if profile.compute_uid in {profile.worker_uid, profile.http_uid} or (
            profile.worker_gid == profile.compute_gid
        ):
            raise ValueError("Compute cannot share a publisher account or group.")
        return profile

    def available(self) -> int:
        if self.storage.resolve(strict=True) != self.storage or not os.path.ismount(self.storage):
            raise ValueError("Grouped storage must use a dedicated local mount.")
        if self.database.resolve(strict=True) != self.database or not self.database.is_relative_to(
            self.storage
        ):
            raise ValueError("The registered database must remain inside its allocation.")
        info = self.database.stat()
        if (info.st_dev, info.st_ino) != (
            self.db_device,
            self.db_inode,
        ) or info.st_dev != self.storage.stat().st_dev:
            raise ValueError("Registered database identity changed.")
        filesystem = os.statvfs(self.storage)
        if filesystem.f_blocks * filesystem.f_frsize > PHYSICAL_QUOTA:
            raise ValueError("The registered grouped allocation exceeds 1 GiB.")
        return filesystem.f_bavail * filesystem.f_frsize

    def lock(self, name: str) -> StorePermit:
        path = self.runtime / (name + ".lock")
        _root_path(path)
        info = path.stat()
        return StorePermit(path, (info.st_dev, info.st_ino))


def start(argv=None):
    invoked_at = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["controller", "compute", "worker", "http"])
    parser.add_argument("provisioned_store")
    parser.add_argument("--configuration-resolution", action="store_true")
    parser.add_argument("--run-discovery", action="store_true")
    args = parser.parse_args(argv)
    if (
        platform.system() != "Linux"
        or platform.machine() != "x86_64"
        or not re.fullmatch(
            r"[0-9a-f]{32}",
            args.provisioned_store,
        )
    ):
        parser.error("An explicitly provisioned managed Linux x86-64 store is required.")
    if args.role != "http" and (args.run_discovery or args.configuration_resolution):
        parser.error("API-02 flags apply only to the registered HTTP role.")
    runtime = _RUNTIME / args.provisioned_store
    if args.role == "compute":
        _root_path(runtime, directory=True)
        if os.geteuid() == 0:
            parser.error("The compute service requires its dedicated non-root account.")
        compute_entry(runtime / "compute.sock")
        return
    profile = Profile.load(args.provisioned_store)
    if args.role == "controller":
        if os.geteuid() != 0:
            parser.error("The trusted launcher requires the root-owned controller service.")
        with profile.lock("controller").hold(), UnitManager.connect() as manager:
            slice_ = HeldSlice(_slice_path(profile.store_id))
            try:
                controller = Controller(manager, slice_, profile)
                try:
                    controller.serve()
                finally:
                    controller.close()
            finally:
                os.close(slice_.fd)
        return
    expected_uid = profile.worker_uid if args.role == "worker" else profile.http_uid
    if os.geteuid() != expected_uid:
        parser.error("The selected role requires its registered service account.")
    profile.available()
    os.environ["SQLITE_TMPDIR"] = str(profile.storage)
    invocation = os.environ.get("INVOCATION_ID", "")
    if args.role == "worker" and not re.fullmatch(r"[0-9a-f]{32}", invocation):
        parser.error("The worker requires a systemd invocation.")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    environment = SyntheticVerification(profile.database, qc_exclusion_ids=profile.qc_exclusion_ids)
    controller = LinuxCompute(
        runtime / "controller.sock", WorkerIdentity(boot, invocation), profile.compute_uid
    )
    experiments = Experiments(
        environment.worker,
        profile.lock("writer"),
        available_bytes=profile.available,
        admit_allowed=controller.status,
        claim_owner_alive=controller.owns_worker,
        admission_owner={"boot": boot, "invocation": uuid4().hex},
        register_admission_owner=partial(controller.admission_authority, "register-admission"),
        prove_admission_owner=partial(controller.admission_authority, "admission-owner"),
    )
    if args.role == "worker":
        GroupWorker(
            experiments,
            profile.lock("worker"),
            controller,
            register_recovery=controller.register_recovery,
            prove_publication_owner=controller.prove_publication_owner,
        ).run(invoked_at)
    else:
        import uvicorn

        with profile.lock("http").hold():
            uvicorn.run(
                create_app(
                    store=environment.store,
                    repository=environment.catalog,
                    methods=(environment.method,),
                    experiments=experiments,
                    settings=Settings(
                        configuration_resolution=args.configuration_resolution,
                        run_discovery=args.run_discovery,
                    ),
                ),
                host="127.0.0.1",
                port=8000,
                http=WireTargetHTTPProtocol,
                ws="none",
                proxy_headers=False,
                workers=1,
                access_log=False,
            )


if __name__ == "__main__":
    start()
