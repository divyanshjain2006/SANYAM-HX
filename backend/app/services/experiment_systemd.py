"""Systemd system-bus primitives for the fixed synthetic compute service."""

import ctypes as c
import os
from contextlib import contextmanager
from time import monotonic

from backend.app.persistence.grouped_budget import require_time

DEST = b"org.freedesktop.systemd1"
ROOT = b"/org/freedesktop/systemd1"
MANAGER = DEST + b".Manager"
UNIT = DEST + b".Unit"
SERVICE = DEST + b".Service"
DBUS = b"org.freedesktop.DBus"
DBUS_ROOT = b"/org/freedesktop/DBus"
P = c.c_void_p
S = c.c_char_p
INT = c.c_int
U = c.c_uint32
Q = c.c_uint64
CALLBACK = c.CFUNCTYPE(INT, P, P, P)


def _ok(value: int) -> int:
    if value < 0:
        raise OSError(-value, os.strerror(-value))
    return value


class UnitManager:
    """Retain one sd-bus connection and correlate jobs before another start is legal."""

    def __init__(self, lib, bus) -> None:
        self._lib = lib
        self._bus = bus
        self._unit = None
        self._jobs: dict[bytes, tuple[bytes, bytes]] = {}
        self._callback = CALLBACK(self._on_job_removed)
        self._epoch = self._owner(monotonic() + 2)
        with self._call(
            monotonic() + 2,
            DEST,
            ROOT,
            MANAGER,
            b"Subscribe",
            b"",
        ):
            pass
        match = (
            b"type='signal',sender='"
            + self._epoch
            + b"',path='"
            + ROOT
            + b"',interface='"
            + MANAGER
            + b"',member='JobRemoved'"
        )
        _ok(self._lib.sd_bus_add_match(bus, None, match, self._callback, None))

    @classmethod
    @contextmanager
    def connect(cls):
        lib = c.CDLL("libsystemd.so.0")
        signatures = {
            "sd_bus_open_system": (INT, [c.POINTER(P)]),
            "sd_bus_set_method_call_timeout": (INT, [P, Q]),
            "sd_bus_call_method": (INT, [P, S, S, S, S, P, c.POINTER(P), S]),
            "sd_bus_message_read": (INT, [P, S]),
            "sd_bus_message_read_array": (INT, [P, c.c_char, c.POINTER(P), c.POINTER(c.c_size_t)]),
            "sd_bus_message_unref": (P, [P]),
            "sd_bus_unref": (P, [P]),
            "sd_bus_add_match": (INT, [P, P, S, CALLBACK, P]),
            "sd_bus_process": (INT, [P, P]),
            "sd_bus_wait": (INT, [P, Q]),
            "sd_bus_get_property": (INT, [P, S, S, S, S, P, c.POINTER(P), S]),
        }
        for name, (result, parameters) in signatures.items():
            entry = getattr(lib, name)
            entry.restype, entry.argtypes = result, parameters
        bus = P()
        _ok(lib.sd_bus_open_system(c.byref(bus)))
        try:
            yield cls(lib, bus)
        finally:
            lib.sd_bus_unref(bus)

    def _timeout(self, deadline: float) -> None:
        require_time(deadline)
        _ok(
            self._lib.sd_bus_set_method_call_timeout(
                self._bus,
                max(1, int((deadline - monotonic()) * 1_000_000)),
            )
        )

    @contextmanager
    def _call(self, deadline, address, path, interface, method, types, *arguments):
        self._timeout(deadline)
        message = P()
        try:
            _ok(
                self._lib.sd_bus_call_method(
                    self._bus,
                    address,
                    path,
                    interface,
                    method,
                    None,
                    c.byref(message),
                    types,
                    *arguments,
                )
            )
            yield message
        finally:
            self._lib.sd_bus_message_unref(message)

    def _owner(self, deadline):
        with self._call(deadline, DBUS, DBUS_ROOT, DBUS, b"GetNameOwner", b"s", S(DEST)) as reply:
            output = S()
            _ok(self._lib.sd_bus_message_read(reply, b"s", c.byref(output)))
            return output.value

    def require_epoch(self, deadline: float) -> None:
        if self._owner(deadline) != self._epoch:
            raise RuntimeError("Systemd manager identity changed.")

    def track(self, unit: str) -> None:
        if self._unit is not None:
            raise RuntimeError("The manager adapter is bound to exactly one compute unit.")
        self._unit = unit.encode("ascii")

    def _on_job_removed(self, message, _data, _error) -> int:
        job_id, path, unit, result = U(), S(), S(), S()
        rc = self._lib.sd_bus_message_read(
            message,
            b"uoss",
            c.byref(job_id),
            c.byref(path),
            c.byref(unit),
            c.byref(result),
        )
        if rc > 0 and unit.value == self._unit:
            self._jobs[path.value] = (unit.value, result.value)
        return 0

    def _unit_job(self, deadline: float, method, mode) -> bytes:
        if self._unit is None:
            raise RuntimeError("No fixed compute unit is registered.")
        with self._call(
            deadline,
            self._epoch,
            ROOT,
            MANAGER,
            method,
            b"ss",
            S(self._unit),
            S(mode),
        ) as reply:
            path = S()
            _ok(self._lib.sd_bus_message_read(reply, b"o", c.byref(path)))
            return path.value

    def start(self, deadline: float) -> bytes:
        return self._unit_job(deadline, b"StartUnit", b"fail")

    def stop(self, deadline: float) -> bytes:
        return self._unit_job(deadline, b"StopUnit", b"replace")

    def wait_job(self, path: bytes, deadline: float) -> str:
        while path not in self._jobs:
            require_time(deadline)
            if _ok(self._lib.sd_bus_process(self._bus, None)) == 0:
                _ok(
                    self._lib.sd_bus_wait(
                        self._bus,
                        max(1, int((deadline - monotonic()) * 1_000_000)),
                    )
                )
        return self._jobs.pop(path)[1].decode("ascii")

    def by_pidfd(self, descriptor: int, deadline: float) -> tuple[bytes, str, str]:
        with self._call(
            deadline,
            self._epoch,
            ROOT,
            MANAGER,
            b"GetUnitByPIDFD",
            b"h",
            INT(descriptor),
        ) as reply:
            path, name = S(), S()
            _ok(self._lib.sd_bus_message_read(reply, b"os", c.byref(path), c.byref(name)))
            identity, length = P(), c.c_size_t()
            _ok(
                self._lib.sd_bus_message_read_array(reply, b"y", c.byref(identity), c.byref(length))
            )
            if length.value != 16:
                raise RuntimeError("Systemd returned no invocation identity for the peer.")
            return path.value, name.value.decode("ascii"), c.string_at(identity, length.value).hex()

    def load(self, unit: str, deadline: float) -> None:
        with self._call(
            deadline, self._epoch, ROOT, MANAGER, b"LoadUnit", b"s", S(unit.encode("ascii"))
        ):
            pass

    def unit_path(self, unit: str, deadline: float) -> bytes:
        with self._call(
            deadline,
            self._epoch,
            ROOT,
            MANAGER,
            b"GetUnit",
            b"s",
            S(unit.encode("ascii")),
        ) as reply:
            output = S()
            _ok(self._lib.sd_bus_message_read(reply, b"o", c.byref(output)))
            return output.value

    @contextmanager
    def _property(self, path, interface, name, signature, deadline):
        self._timeout(deadline)
        reply = P()
        try:
            _ok(
                self._lib.sd_bus_get_property(
                    self._bus,
                    self._epoch,
                    path,
                    interface,
                    name,
                    None,
                    c.byref(reply),
                    signature,
                )
            )
            yield reply
        finally:
            self._lib.sd_bus_message_unref(reply)

    def property(self, path, interface, name, signature, default_type, deadline):
        with self._property(path, interface, name, signature, deadline) as reply:
            value = default_type()
            _ok(self._lib.sd_bus_message_read(reply, signature, c.byref(value)))
            return value.value

    def require_terminal(self, unit: str, deadline: float) -> None:
        path = self.unit_path(unit, deadline)
        with self._property(path, UNIT, b"Job", b"(uo)", deadline) as reply:
            job, object_path = U(), S()
            _ok(self._lib.sd_bus_message_read(reply, b"(uo)", c.byref(job), c.byref(object_path)))
        state = self.property(path, UNIT, b"ActiveState", b"s", S, deadline)
        if job.value or state not in {b"inactive", b"failed"}:
            raise RuntimeError("The fixed compute unit still has activation or stop work.")
        self.require_epoch(deadline)
