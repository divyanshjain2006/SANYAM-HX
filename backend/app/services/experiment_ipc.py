"""Linux local IPC and peer identity for the grouped compute service."""

import array
import os
import select
import socket
import struct
from contextlib import closing, contextmanager
from dataclasses import asdict
from time import monotonic

from backend.app.persistence.grouped_budget import (
    DRAIN_SECONDS,
    MAX_MEMBER_BYTES,
    busy,
    require_time,
)
from backend.app.services.errors import ProblemError
from backend.scientific_core import parse_json
from backend.scientific_core.identity import canonical_bytes

from .experiment_compute import MAX_WIRE_INPUT, compute, decode_output
from .experiment_worker import ComputeFailure, WorkerIdentity

# Linux x86-64 uapi. The managed profile checks kernel availability before use.
_PEER_PIDFD = 77
_HEADER = struct.Struct("!I")
_MAX_CONTROL = 8192


def time_left(deadline):
    require_time(deadline)
    return max(0.000_001, deadline - monotonic())


def read_exact(channel, length, deadline):
    data = bytearray()
    while len(data) < length:
        channel.settimeout(time_left(deadline))
        block = channel.recv(length - len(data))
        if not block:
            raise EOFError("Grouped IPC closed before a complete message.")
        data.extend(block)
    require_time(deadline)
    return bytes(data)


def send(channel, payload, deadline):
    channel.settimeout(time_left(deadline))
    channel.sendall(_HEADER.pack(len(payload)) + payload)
    require_time(deadline)


def receive(channel, maximum, deadline):
    (length,) = _HEADER.unpack(read_exact(channel, _HEADER.size, deadline))
    if not 0 < length <= maximum:
        raise ValueError("Grouped IPC frame exceeds its bound.")
    return read_exact(channel, length, deadline)


def send_control(channel, value, deadline):
    send(channel, canonical_bytes(value), deadline)


def receive_control(channel, deadline):
    payload = receive(channel, _MAX_CONTROL, deadline)
    value = parse_json(payload)
    if type(value) is not dict or canonical_bytes(value) != payload:
        raise ValueError("Invalid grouped control message.")
    return value


def peer_credentials(channel):
    return struct.unpack("iii", channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))


@contextmanager
def peer_process(channel):
    pid, uid, _ = peer_credentials(channel)
    (descriptor,) = struct.unpack(
        "i",
        channel.getsockopt(socket.SOL_SOCKET, _PEER_PIDFD, struct.calcsize("i")),
    )
    try:
        os.set_inheritable(descriptor, False)
        require_live(descriptor)
        yield pid, uid, descriptor
    finally:
        os.close(descriptor)


def require_live(pidfd):
    if select.select([pidfd], [], [], 0)[0]:
        raise RuntimeError("Peer process has exited.")


def send_peer(channel, endpoint, deadline):
    channel.settimeout(time_left(deadline))
    if (
        channel.sendmsg(
            [b"F"], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [endpoint.fileno()]))]
        )
        != 1
    ):
        raise RuntimeError("Compute file descriptor handoff failed.")


def receive_peer(channel, deadline):
    channel.settimeout(time_left(deadline))
    data, controls, flags, _ = channel.recvmsg(
        1,
        socket.CMSG_SPACE(array.array("i").itemsize),
        socket.MSG_CMSG_CLOEXEC,
    )
    descriptors = []
    for level, kind, raw in controls:
        if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
            values = array.array("i")
            values.frombytes(raw[: len(raw) - len(raw) % values.itemsize])
            descriptors.extend(values)
    if data != b"F" or flags & socket.MSG_CTRUNC or len(descriptors) != 1:
        for descriptor in descriptors:
            os.close(descriptor)
        raise RuntimeError("Compute file descriptor handoff was ambiguous.")
    return socket.socket(fileno=descriptors[0])


@contextmanager
def connect(path, expected_uid, deadline):
    with closing(socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)) as channel:
        channel.settimeout(time_left(deadline))
        channel.connect(str(path))
        if peer_credentials(channel)[1] != expected_uid:
            raise RuntimeError("Grouped IPC peer has the wrong service identity.")
        yield channel


class LinuxCompute:
    """Worker-side client for the trusted controller's fixed compute channel."""

    def __init__(self, control_path, worker: WorkerIdentity, compute_uid: int) -> None:
        self.control_path = control_path
        self.identity = worker
        self.compute_uid = compute_uid

    def status(self, *, drained=False) -> bool:
        deadline = monotonic() + 0.1
        try:
            with connect(self.control_path, 0, deadline) as channel:
                send_control(channel, {"operation": "status"}, deadline)
                reply = receive_control(channel, deadline)
                return reply.get("drained" if drained else "admission") is True
        except (OSError, RuntimeError, EOFError, ValueError, ProblemError):
            return False

    def require_drained(self) -> None:
        if not self.status(drained=True):
            raise busy()

    def register_recovery(self) -> None:
        deadline = monotonic() + 0.1
        with connect(self.control_path, 0, deadline) as channel:
            send_control(channel, {"operation": "recovered"}, deadline)
            if receive_control(channel, deadline) != {"registered": True}:
                raise busy()

    def prove_publication_owner(self, owner: WorkerIdentity) -> None:
        deadline = monotonic() + 0.1
        try:
            with connect(self.control_path, 0, deadline) as channel:
                send_control(
                    channel, {"operation": "publication-owner", "owner": asdict(owner)}, deadline
                )
                if receive_control(channel, deadline) == {"settled": True}:
                    return
        except (OSError, RuntimeError, EOFError, ValueError, ProblemError):
            pass
        raise busy()

    def owns_worker(self, identity: dict) -> bool:
        deadline = monotonic() + 0.1
        try:
            with connect(self.control_path, 0, deadline) as channel:
                send_control(channel, {"operation": "owns", "worker": identity}, deadline)
                return receive_control(channel, deadline) == {"owns": True}
        except (OSError, RuntimeError, EOFError, ValueError, ProblemError):
            return False

    def admission_authority(self, operation: str, owner: dict) -> None:
        deadline = monotonic() + 0.1
        try:
            with connect(self.control_path, 0, deadline) as channel:
                send_control(channel, {"operation": operation, "owner": owner}, deadline)
                if receive_control(channel, deadline) == {"allowed": True}:
                    return
        except (OSError, RuntimeError, EOFError, ValueError, ProblemError):
            pass
        raise busy()

    def stop(self) -> None:
        deadline = monotonic() + DRAIN_SECONDS
        with connect(self.control_path, 0, deadline) as channel:
            send_control(channel, {"operation": "stop"}, deadline)
            if receive_control(channel, deadline) != {"drained": True}:
                raise ComputeFailure("The old compute domain is not settled.")

    def execute(self, claim, inputs: bytes, deadline: float, bind) -> bytes:
        try:
            with connect(self.control_path, 0, deadline) as control:
                send_control(
                    control,
                    {"operation": "start", "claim": asdict(claim), "deadline": deadline},
                    deadline,
                )
                with (
                    receive_peer(control, deadline) as peer,
                    peer_process(peer) as (pid, uid, pidfd),
                ):
                    grant = receive_control(control, deadline)
                    identity = grant["identity"]
                    if uid != self.compute_uid or identity["pid"] != pid:
                        raise RuntimeError(
                            "The authorized main process does not own the compute connection."
                        )
                    bind(identity)
                    send_control(peer, {"ticket": grant["ticket"]}, deadline)
                    send(peer, inputs, deadline)
                    payload = receive(peer, MAX_MEMBER_BYTES, deadline)
                    decode_output(payload)
                    require_live(pidfd)
                    require_time(deadline)
                    send_control(peer, {"accepted": True}, deadline)
                settle_by = deadline + DRAIN_SECONDS
                if receive_control(control, settle_by) != {"drained": True, "clean": True}:
                    raise ComputeFailure("The compute domain did not settle successfully.")
                return payload
        except (OSError, RuntimeError, EOFError, ValueError, KeyError, ProblemError) as err:
            raise ComputeFailure("The controlled compute exchange did not complete.") from err


def compute_entry(socket_path) -> None:
    """Fixed Type=exec process under the compute UID, with no database access."""
    initial = monotonic() + 10
    with connect(socket_path, 0, initial) as peer:
        grant = receive_control(peer, initial)
        deadline = min(initial, grant["deadline"])
        if receive_control(peer, deadline) != {"ticket": grant["ticket"]}:
            raise RuntimeError("The compute ticket is invalid.")
        inputs = receive(peer, MAX_WIRE_INPUT, deadline)
        result = compute(inputs)
        send(peer, result, deadline)
        if receive_control(peer, deadline) != {"accepted": True}:
            raise RuntimeError("The compute result was not acknowledged within its authority.")
