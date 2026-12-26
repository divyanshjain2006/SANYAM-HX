"""Privileged launcher authority for exactly one registered synthetic compute slice."""

import ctypes as c
import os
import select
import socket
import stat
from contextlib import closing, contextmanager, suppress
import sqlite3
from pathlib import Path
from threading import Event, Lock, Thread
from time import monotonic
from uuid import uuid4

from backend.app.persistence.experiments import grouped_running
from backend.app.persistence.grouped_budget import (
    COMPUTE_SECONDS,
    DRAIN_SECONDS,
    MIB,
    TaskBudget,
    grouped_snapshot,
    require_time,
)
from backend.app.services.errors import ProblemError
from backend.scientific_core import parse_json

from .experiment_ipc import (
    peer_credentials,
    peer_process,
    receive_control,
    require_live,
    send_control,
    send_peer,
    time_left,
)
from .experiment_systemd import SERVICE

_ROOT = Path("/sys/fs/cgroup")
_BOOT = Path("/proc/sys/kernel/random/boot_id")


def _slice_path(store_id: str) -> str:
    return f"/sanyam.slice/sanyam-api03.slice/sanyam-api03-{store_id}.slice"


def _unit(role: str, store_id: str) -> str:
    return f"sanyam-api03-{role}@{store_id}.service"


@contextmanager
def listener(path: Path, gid: int):
    if path.exists():
        if not stat.S_ISSOCK(path.lstat().st_mode) or path.lstat().st_uid != 0:
            raise RuntimeError("The registered socket location is occupied.")
        path.unlink()
    with closing(socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)) as endpoint:
        endpoint.bind(str(path))
        os.chown(path, 0, gid)
        path.chmod(0o660)
        endpoint.listen(8)
        try:
            yield endpoint
        finally:
            path.unlink(missing_ok=True)


class HeldSlice:
    def __init__(self, cgroup: str) -> None:
        self.name = cgroup
        self.path = _ROOT / cgroup.lstrip("/")
        self.fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        self.identity = os.fstat(self.fd)

    def require_identity(self) -> None:
        info = self.path.stat()
        if (info.st_dev, info.st_ino) != (self.identity.st_dev, self.identity.st_ino):
            raise RuntimeError("The registered compute slice was replaced.")

    def kill(self) -> None:
        self.require_identity()
        fd = os.open("cgroup.kill", os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=self.fd)
        try:
            if os.write(fd, b"1") != 1:
                raise RuntimeError("Whole-slice kill was not issued.")
        finally:
            os.close(fd)

    def empty(self) -> bool:
        self.require_identity()
        fd = os.open("cgroup.events", os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=self.fd)
        with os.fdopen(fd, "rb") as records:
            return b"populated 0" in records.read(256).splitlines()


class Controller:
    """Own start, PIDFD attribution, cutoff and job/slice settlement."""

    def __init__(self, manager, slice_, config) -> None:
        self.manager = manager
        self.slice = slice_
        self.config = config
        self.boot = _BOOT.read_text().strip()
        self.compute_unit = _unit("compute", config.store_id)
        self.worker_unit = _unit("worker", config.store_id)
        self.manager.track(self.compute_unit)
        self._ready = False
        self._working = False
        self._lane = Lock()
        self._stop = Event()
        self._worker_owner = None
        self._http_owner = None

    def _mark(self, clean: bool) -> None:
        target = self.config.runtime / "launch-state"
        temporary = target.with_name("launch-state.tmp")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, "w") as writer:
                writer.write(f"{self.boot} {'clean' if clean else 'pending'}\n")
                writer.flush()
                os.fsync(writer.fileno())
            temporary.replace(target)
            fd = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            temporary.unlink(missing_ok=True)

    def initialize(self) -> None:
        state = self.config.runtime / "launch-state"
        if state.exists():
            previous = state.read_text().strip().split()
            if (
                len(previous) != 2
                or previous[1] not in {"clean", "pending"}
                or (previous == [self.boot, "pending"])
            ):
                raise RuntimeError("Previous launcher lost manager continuity on this boot.")
        deadline = monotonic() + DRAIN_SECONDS
        self.manager.load(self.compute_unit, deadline)
        self.manager.require_terminal(self.compute_unit, deadline)
        if not self.slice.empty():
            raise RuntimeError("The registered compute cgroup is populated.")
        self._mark(True)
        self._ready = True

    def _identity(self, pid, pidfd, expected, deadline) -> dict:
        require_live(pidfd)
        path, unit, invocation = self.manager.by_pidfd(pidfd, deadline)
        manager_pid = self.manager.property(path, SERVICE, b"MainPID", b"u", c.c_uint32, deadline)
        require_live(pidfd)
        if unit != expected or pid != manager_pid:
            raise RuntimeError("The IPC peer is not the fixed service main process.")
        cgroup = Path(f"/proc/{pid}/cgroup").read_text().strip().removeprefix("0::")
        require_live(pidfd)
        if expected == self.compute_unit:
            if cgroup != f"{self.slice.name}/{self.compute_unit}":
                raise RuntimeError("The compute peer is outside the registered service cgroup.")
            self.slice.require_identity()
            leaf = self.slice.path / self.compute_unit
            for resource, limit in (
                ("memory.max", 512 * MIB),
                ("memory.swap.max", 0),
                ("pids.max", 16),
            ):
                if (leaf / resource).read_text().strip() != str(limit):
                    raise RuntimeError("The registered compute controller limits are not active.")
        return {
            "boot": self.boot,
            "unit": unit,
            "invocation": invocation,
            "pid": pid,
            "cgroup": cgroup,
            "slice_inode": self.slice.identity.st_ino,
        }

    def _check_claim(self, claim: dict) -> None:
        self.config.available()
        uri = self.config.database.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=0.1)) as db:
            row = db.execute(
                "SELECT generation, length(active_claim) FROM experiment_control "
                "WHERE id = 1 AND pending_publication IS NULL AND pending_admission IS NULL "
                "AND pending_transition IS NULL"
            ).fetchone()
            if row is None or row[0] != claim["generation"] or not 0 < (row[1] or 0) <= 8192:
                raise RuntimeError("The launcher request has no current durable worker claim.")
            stored = db.execute(
                "SELECT active_claim FROM experiment_control WHERE id = 1 "
                "AND generation = ? AND pending_publication IS NULL AND pending_admission IS NULL "
                "AND pending_transition IS NULL",
                (claim["generation"],),
            ).fetchone()
            if stored is None or stored[0] is None:
                raise RuntimeError("The durable worker claim changed during verification.")
            active_claim = parse_json(stored[0])
            if (
                active_claim["claim"] != claim
                or active_claim["cancelled"]
                or active_claim["compute"]
            ):
                raise RuntimeError("The launcher request disagrees with the durable worker claim.")

    def _register_recovered_worker(self, channel, deadline: float) -> None:
        # Called after worker recovery under both the worker reservation and a
        # fresh SQLite writer barrier. The controller starts with no owner proof.
        with peer_process(channel) as (pid, uid, pidfd):
            identity = self._identity(pid, pidfd, self.worker_unit, deadline)
            if uid != self.config.worker_uid:
                raise RuntimeError("Unexpected worker UID.")
            with grouped_snapshot(self.config.database, TaskBudget(deadline)) as db:
                if db.execute(
                    "SELECT active_claim, pending_publication, pending_admission, pending_transition "
                    "FROM experiment_control WHERE id = 1"
                ).fetchone() != (None, None, None, None) or grouped_running(db):
                    raise RuntimeError("An earlier grouped claim is still unresolved.")
            require_live(pidfd)
            owner = (
                {"boot": identity["boot"], "invocation": identity["invocation"]},
                pid,
                os.dup(pidfd),
            )
        if self._worker_owner is not None:
            os.close(self._worker_owner[2])
        self._worker_owner = owner

    def _publication_owner_settled(self, channel, owner: dict, deadline: float) -> bool:
        if (
            not self._ready
            or self._working
            or self._stop.is_set()
            or not isinstance(owner, dict)
            or owner.keys() != {"boot", "invocation"}
            or not all(isinstance(value, str) and value for value in owner.values())
        ):
            return False
        self.manager.require_epoch(deadline)
        with peer_process(channel) as (pid, uid, pidfd):
            if uid != self.config.worker_uid:
                return False
            identity = self._identity(pid, pidfd, self.worker_unit, deadline)
            require_live(pidfd)
            if owner == {"boot": identity["boot"], "invocation": identity["invocation"]}:
                # The exact owner has obtained a fresh writer barrier after close.
                return True
            if owner["boot"] != self.boot:
                return True
            previous = self._worker_owner
            # A missing pidfd or an error proves nothing about the old invocation.
            return bool(
                previous and previous[0] == owner and select.select([previous[2]], [], [], 0)[0]
            )

    def _owns_worker(self, identity: dict | None = None, *, pid: int | None = None) -> bool:
        owner = self._worker_owner
        if owner is None:
            return False
        binding, owner_pid, pidfd = owner
        if (identity is not None and identity != binding) or (pid is not None and pid != owner_pid):
            return False
        try:
            require_live(pidfd)
        except (OSError, RuntimeError):
            return False
        return True

    def _http_authority(self, channel, operation: str, owner: dict, deadline: float) -> bool:
        if (
            not isinstance(owner, dict)
            or owner.keys() != {"boot", "invocation"}
            or not all(isinstance(value, str) and value for value in owner.values())
        ):
            return False
        with peer_process(channel) as (pid, uid, pidfd):
            if uid != self.config.http_uid:
                return False
            require_live(pidfd)
            previous = self._http_owner
            exact = previous is not None and previous[0] == owner
            exited = previous is not None and bool(select.select([previous[2]], [], [], 0)[0])
            if operation == "admission-owner":
                # A prior boot or the retained exact peer proves exit. A live
                # original peer can instead prove settlement at its writer barrier.
                return owner["boot"] != self.boot or (exact and (exited or previous[1] == pid))
            if owner["boot"] != self.boot:
                return False
            if previous is not None and not exited:
                return exact and previous[1] == pid
            # Registration is called while the HTTP launcher holds its process
            # lock and writer permit. Keep the old pidfd through reconciliation.
            with grouped_snapshot(self.config.database, TaskBudget(deadline)) as db:
                if db.execute(
                    "SELECT pending_admission FROM experiment_control WHERE id = 1"
                ).fetchone() != (None,):
                    return False
            self._http_owner = (owner, pid, os.dup(pidfd))
            if previous is not None:
                os.close(previous[2])
            return True

    def close(self) -> None:
        if self._worker_owner is not None:
            os.close(self._worker_owner[2])
            self._worker_owner = None
        if getattr(self, "_http_owner", None) is not None:
            os.close(self._http_owner[2])
            self._http_owner = None

    def _drain(self, start_job, start_settled: bool, deadline: float, *, force: bool) -> None:
        self._ready = False
        if force:
            self.slice.kill()
        if start_job is None:
            self.manager.stop(deadline)
            raise RuntimeError("Compute start disposition was lost.")
        if not start_settled:
            provisional = self.manager.stop(deadline)
            self.manager.wait_job(start_job, deadline)
            self.manager.wait_job(provisional, deadline)
        stop_job = self.manager.stop(deadline)
        if force:
            self.slice.kill()
        if self.manager.wait_job(stop_job, deadline) != "done":
            raise RuntimeError("The replacing stop did not complete.")
        self.manager.require_terminal(self.compute_unit, deadline)
        if not self.slice.empty():
            raise RuntimeError("The old compute subtree remains populated.")
        self._mark(True)
        self._ready = True

    def serve(self) -> None:
        self.initialize()
        with (
            listener(self.config.runtime / "controller.sock", self.config.worker_gid) as control,
            listener(self.config.runtime / "compute.sock", self.config.compute_gid) as compute,
        ):
            while True:
                channel, _ = control.accept()
                with closing(channel):
                    deadline = monotonic() + 0.1
                    try:
                        pid, uid, _ = peer_credentials(channel)
                        if uid not in {self.config.worker_uid, self.config.http_uid}:
                            continue
                        command = receive_control(channel, deadline)
                        if command == {"operation": "status"}:
                            # Unowned sd-bus calls are serialized with the compute lane.
                            if self._ready and self._lane.acquire(blocking=False):
                                try:
                                    self.manager.require_epoch(deadline)
                                except Exception:
                                    self._ready = False
                                finally:
                                    self._lane.release()
                            send_control(
                                channel,
                                {
                                    "admission": self._ready and not self._stop.is_set(),
                                    "drained": self._ready and not self._working,
                                },
                                deadline,
                            )
                        elif (
                            uid == self.config.http_uid
                            and command.keys() == {"operation", "owner"}
                            and command["operation"] in ("register-admission", "admission-owner")
                        ):
                            allowed = self._http_authority(
                                channel, command["operation"], command["owner"], deadline
                            )
                            send_control(channel, {"allowed": allowed}, deadline)
                        elif (
                            command.keys() == {"operation", "worker"}
                            and command["operation"] == "owns"
                        ):
                            send_control(
                                channel,
                                {"owns": self._ready and self._owns_worker(command["worker"])},
                                deadline,
                            )
                        elif uid == self.config.worker_uid and command == {
                            "operation": "recovered"
                        }:
                            if self._ready and self._lane.acquire(blocking=False):
                                try:
                                    self._register_recovered_worker(channel, deadline)
                                    send_control(channel, {"registered": True}, deadline)
                                finally:
                                    self._lane.release()
                        elif (
                            uid == self.config.worker_uid
                            and command.keys() == {"operation", "owner"}
                            and command["operation"] == "publication-owner"
                            and self._lane.acquire(blocking=False)
                        ):
                            try:
                                settled = self._publication_owner_settled(
                                    channel, command["owner"], deadline
                                )
                                send_control(channel, {"settled": settled}, deadline)
                            finally:
                                self._lane.release()
                        elif (
                            uid == self.config.worker_uid
                            and command == {"operation": "stop"}
                            and self._owns_worker(pid=pid)
                        ):
                            self._stop.set()
                            with self._lane:
                                drained = self._ready
                                if drained:
                                    self._stop.clear()
                                send_control(channel, {"drained": drained}, monotonic() + 0.1)
                        elif (
                            uid == self.config.worker_uid
                            and command.get("operation") == "start"
                            and self._owns_worker(pid=pid)
                        ):
                            if self._lane.acquire(blocking=False):
                                try:
                                    if self._ready and not self._working:
                                        self._working = True
                                        self._stop.clear()
                                        duplicate = channel.dup()
                                        Thread(
                                            target=self._execute,
                                            args=(duplicate, command, compute),
                                            daemon=True,
                                        ).start()
                                    else:
                                        self._lane.release()
                                except BaseException:
                                    self._working = False
                                    self._lane.release()
                                    raise
                    except (OSError, RuntimeError, ValueError, EOFError, ProblemError):
                        continue

    def _execute(self, channel, command, compute) -> None:
        armed = Event()
        done = Event()
        forced = Event()
        ready = False
        start_job = None
        start_settled = False
        watchdog = None
        cutoff = monotonic()
        try:
            with peer_process(channel) as (pid, uid, worker_fd):
                worker = command["claim"]["worker"]
                cutoff = command["deadline"]
                if (
                    type(cutoff) is not float
                    or not monotonic() < cutoff <= monotonic() + COMPUTE_SECONDS
                ):
                    raise RuntimeError("Invalid compute cutoff.")
                identity = self._identity(pid, worker_fd, self.worker_unit, cutoff)
                if uid != self.config.worker_uid or worker != {
                    "boot": identity["boot"],
                    "invocation": identity["invocation"],
                }:
                    raise RuntimeError("The launch request does not own this worker invocation.")
                self._check_claim(command["claim"])
                self._mark(False)
                armed.set()
                watchdog = Thread(
                    target=self._watch,
                    args=(channel, worker_fd, cutoff, done, forced),
                    daemon=True,
                )
                watchdog.start()
                start_job = self.manager.start(cutoff)
                outcome = self.manager.wait_job(start_job, cutoff)
                start_settled = True
                if outcome != "done" or forced.is_set():
                    raise RuntimeError("The compute start did not settle successfully.")
                compute.settimeout(time_left(cutoff))
                endpoint, _ = compute.accept()
                with closing(endpoint), peer_process(endpoint) as (pid, uid, compute_fd):
                    if uid != self.config.compute_uid:
                        raise RuntimeError("Unexpected compute peer UID.")
                    compute_identity = self._identity(pid, compute_fd, self.compute_unit, cutoff)
                    self._check_claim(command["claim"])
                    ticket = uuid4().hex
                    send_control(endpoint, {"ticket": ticket, "deadline": cutoff}, cutoff)
                    send_peer(channel, endpoint, cutoff)
                    send_control(channel, {"identity": compute_identity, "ticket": ticket}, cutoff)
                    if (
                        not select.select([compute_fd], [], [], time_left(cutoff))[0]
                        or forced.is_set()
                    ):
                        raise RuntimeError("Compute did not terminate cleanly before cutoff.")
                    require_time(cutoff)
                    path = self.manager.unit_path(self.compute_unit, cutoff)
                    code = self.manager.property(
                        path, SERVICE, b"ExecMainCode", b"i", c.c_int, cutoff
                    )
                    status = self.manager.property(
                        path, SERVICE, b"ExecMainStatus", b"i", c.c_int, cutoff
                    )
                    ready = code == 1 and status == 0
                done.set()
                watchdog.join()
                ready = ready and not forced.is_set()
        except Exception:
            ready = False
        finally:
            done.set()
            if watchdog is not None:
                watchdog.join()
            try:
                if armed.is_set():
                    settle_by = min(cutoff, monotonic()) + DRAIN_SECONDS
                    self._drain(start_job, start_settled, settle_by, force=not ready)
            except Exception:
                self._ready = False
            # Report the proven drain as soon as it exists. The lane still
            # excludes a new start until this exchange has been disposed of.
            self._working = False
            try:
                with suppress(OSError, EOFError, RuntimeError, ProblemError):
                    send_control(
                        channel, {"drained": self._ready, "clean": ready}, monotonic() + 0.1
                    )
            finally:
                try:
                    channel.close()
                finally:
                    self._working = False
                    self._lane.release()

    def _watch(self, channel, worker_fd, cutoff, done, forced) -> None:
        while not done.is_set():
            left = cutoff - monotonic()
            if left <= 0 or self._stop.is_set():
                break
            try:
                ready, _, _ = select.select([channel, worker_fd], [], [], min(0.02, left))
            except OSError:
                break
            if ready:
                break
        if not done.is_set():
            self._ready = False
            forced.set()
            with suppress(OSError, RuntimeError):
                self.slice.kill()
