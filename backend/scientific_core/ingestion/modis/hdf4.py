"""Read-only scientific dataset access for the exact approved HDF4 Linux build."""

import ctypes as c
import os
import platform
from array import array
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from math import prod
from pathlib import Path

from ...errors import require
from ...provenance import sha256_file

HDF4_VERSION = (4, 4, 0)
HDF4_ARCHIVE_SHA256 = "c154959aa7fbb69049f7f118b8c78aefa220e3730dd3ff3216fd26179b6edaba"
LIBRARIES = {
    "libhdf.so.11.0.0": "447b8f87bf761e6697a346aa506c412ee8b4a70421a40afa401929e0ea4e6408",
    "libmfhdf.so.11.0.0": "1acbe211c0edfc5a7f7eb131244a71688157bf2ce29ff2d1aba25eb07e92e7f9",
}
TYPE_CODES = {4: "b", 5: "f", 6: "d", 20: "b", 21: "B", 22: "h", 23: "H", 24: "i", 25: "I"}
_NUM = c.c_int32
_NUMP = c.POINTER(_NUM)
_CHARP = c.POINTER(c.c_char)


@dataclass(frozen=True, slots=True)
class SDS:
    type_code: int
    shape: tuple[int, ...]
    axes: tuple[str, ...]
    attributes: dict
    ref: int


def _ok(value: int, operation: str, field: str = "") -> int:
    require(value >= 0, "HDF4_READ_ERROR", f"Read-only HDF4 {operation} failed.", field)
    return value


def _function(scope: c.CDLL, name: str, result: type, *args: type):
    call = getattr(scope, name)
    call.restype = result
    call.argtypes = args
    return call


class Hdf4:
    """Load approved, byte-verified Linux libraries only on explicit construction."""

    def __init__(self, directory: Path):
        require(
            platform.system() == "Linux" and platform.machine() == "x86_64",
            "HDF4_PLATFORM_UNQUALIFIED",
            "The pinned DATA-04 HDF4 4.4.0 runtime requires Linux x86-64.",
        )
        directory = directory.resolve(strict=True)
        for name, expected in LIBRARIES.items():
            library = directory / name
            require(
                library.is_file() and sha256_file(library) == expected,
                "HDF4_LIBRARY_PIN_MISMATCH",
                "HDF4 shared library bytes differ from the approved release.",
                name,
            )
            soname = directory / name.removesuffix(".0.0")
            require(
                soname.resolve() == library,
                "HDF4_SONAME_MISMATCH",
                "HDF4 SONAME must resolve to the verified library.",
                name,
            )

        # Keep the matching dependency loaded for the lifetime of the SD binding.
        self._base = c.CDLL(str(directory / "libhdf.so.11.0.0"))
        version = _function(self._base, "Hgetlibversion", c.c_int, _NUMP, _NUMP, _NUMP, _CHARP)
        major, minor, release = _NUM(), _NUM(), _NUM()
        _ok(
            version(c.byref(major), c.byref(minor), c.byref(release), c.create_string_buffer(1024)),
            "version detection",
        )
        require(
            (major.value, minor.value, release.value) == HDF4_VERSION,
            "HDF4_LIBRARY_PIN_MISMATCH",
            "The loaded HDF4 version differs from the approved release.",
        )
        sd = c.CDLL(str(directory / "libmfhdf.so.11.0.0"))
        signatures = {
            "SDstart": (_NUM, c.c_char_p, _NUM),
            "SDend": (c.c_int, _NUM),
            "SDfileinfo": (c.c_int, _NUM, _NUMP, _NUMP),
            "SDnametoindex": (_NUM, _NUM, c.c_char_p),
            "SDselect": (_NUM, _NUM, _NUM),
            "SDendaccess": (c.c_int, _NUM),
            "SDidtoref": (_NUM, _NUM),
            "SDgetinfo": (c.c_int, _NUM, _CHARP, _NUMP, _NUMP, _NUMP, _NUMP),
            "SDgetdimid": (_NUM, _NUM, _NUM),
            "SDdiminfo": (c.c_int, _NUM, _CHARP, _NUMP, _NUMP, _NUMP),
            "SDattrinfo": (c.c_int, _NUM, _NUM, _CHARP, _NUMP, _NUMP),
            "SDreadattr": (c.c_int, _NUM, _NUM, c.c_void_p),
            "SDreaddata": (c.c_int, _NUM, _NUMP, _NUMP, _NUMP, c.c_void_p),
        }
        self.api = {name: _function(sd, name, *signature) for name, signature in signatures.items()}

    @contextmanager
    def open_verified_fd(self, fd: int) -> Iterator["SDFile"]:
        handle = _ok(self.api["SDstart"](os.fsencode(f"/proc/self/fd/{fd}"), 1), "open")
        try:
            yield SDFile(self.api, handle)
        finally:
            _ok(self.api["SDend"](handle), "close")


class SDFile:
    def __init__(self, api: dict, handle: int):
        self.api = api
        self.handle = handle

    def _attrs(self, handle: int, count: int) -> dict:
        attrs = {}
        for idx in range(count):
            name, kind, length = c.create_string_buffer(1024), _NUM(), _NUM()
            _ok(
                self.api["SDattrinfo"](handle, idx, name, c.byref(kind), c.byref(length)),
                "attribute",
            )
            code = TYPE_CODES.get(kind.value)
            require(
                code is not None and 0 <= length.value <= 8 * 1024 * 1024,
                "SDS_ATTRIBUTE_ENCODING",
                "Unsupported HDF4 attribute encoding or size.",
            )
            values = array(code, [0]) * length.value
            buffer = (c.c_ubyte * (values.itemsize * len(values))).from_buffer(values)
            _ok(self.api["SDreadattr"](handle, idx, buffer), "attribute read")
            value = (
                values.tobytes().rstrip(b"\0").decode("latin1")
                if kind.value == 4
                else values.tolist()
            )
            attrs[name.value.decode("ascii")] = (kind.value, value)
        return attrs

    def globals(self) -> dict:
        count, attrs = _NUM(), _NUM()
        _ok(self.api["SDfileinfo"](self.handle, c.byref(count), c.byref(attrs)), "file info")
        return self._attrs(self.handle, attrs.value)

    @contextmanager
    def _dataset(self, name: str) -> Iterator[int]:
        idx = self.api["SDnametoindex"](self.handle, name.encode("ascii"))
        require(idx >= 0, "SDS_MISSING", "A required native dataset is missing.", name)
        handle = _ok(self.api["SDselect"](self.handle, idx), "dataset open", name)
        try:
            yield handle
        finally:
            _ok(self.api["SDendaccess"](handle), "dataset close", name)

    def describe(self, name: str) -> SDS:
        with self._dataset(name) as handle:
            label, rank, dtype, attrs = c.create_string_buffer(1024), _NUM(), _NUM(), _NUM()
            sizes = (_NUM * 32)()
            _ok(
                self.api["SDgetinfo"](
                    handle, label, c.byref(rank), sizes, c.byref(dtype), c.byref(attrs)
                ),
                "dataset info",
                name,
            )
            axes = []
            for axis in range(rank.value):
                dim = _ok(self.api["SDgetdimid"](handle, axis), "dimension lookup", name)
                dim_name = c.create_string_buffer(1024)
                length, kind, dim_attrs = _NUM(), _NUM(), _NUM()
                _ok(
                    self.api["SDdiminfo"](
                        dim, dim_name, c.byref(length), c.byref(kind), c.byref(dim_attrs)
                    ),
                    "dimension info",
                    name,
                )
                axes.append(dim_name.value.decode("ascii"))
            return SDS(
                dtype.value,
                tuple(sizes[: rank.value]),
                tuple(axes),
                self._attrs(handle, attrs.value),
                _ok(self.api["SDidtoref"](handle), "dataset reference", name),
            )

    def read(self, name: str, sds: SDS, start: tuple[int, ...], shape: tuple[int, ...]) -> array:
        require(
            len(start) == len(shape) == len(sds.shape)
            and all(
                offset >= 0 and count >= 0 and offset + count <= limit
                for offset, count, limit in zip(start, shape, sds.shape, strict=True)
            ),
            "SDS_SELECTION",
            "HDF4 selection exceeds its verified dimensions.",
            name,
        )
        values = array(TYPE_CODES[sds.type_code], [0]) * prod(shape)
        if values:
            with self._dataset(name) as handle:
                buffer = (c.c_ubyte * (values.itemsize * len(values))).from_buffer(values)
                indices = _NUM * len(shape)
                _ok(
                    self.api["SDreaddata"](handle, indices(*start), None, indices(*shape), buffer),
                    "dataset read",
                    name,
                )
        return values
