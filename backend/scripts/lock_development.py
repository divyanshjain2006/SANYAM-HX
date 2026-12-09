"""Compile the observed Mac and Linux wheel selections into one exact lock."""

import argparse
import hashlib
import re
from email.parser import BytesParser
from pathlib import Path
from zipfile import ZipFile


def wheel_pins(directory):
    pins = {}
    for path in sorted(directory.glob("*.whl")):
        with ZipFile(path) as wheel:
            (metadata,) = [
                name for name in wheel.namelist() if name.endswith(".dist-info/METADATA")
            ]
            info = BytesParser().parsebytes(wheel.read(metadata))
        name = re.sub(r"[-_.]+", "-", info["Name"]).lower()
        if name in pins:
            raise ValueError(f"Multiple wheels selected for {name}")
        pins[name] = (info["Version"], hashlib.sha256(path.read_bytes()).hexdigest())
    if not pins:
        raise ValueError(f"No selected wheels in {directory}")
    return pins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mac_wheels", type=Path)
    parser.add_argument("linux_wheels", type=Path, nargs="?")
    parser.add_argument(
        "--input", choices=("development.in", "application.in"), default="development.in"
    )
    args = parser.parse_args()
    mac = wheel_pins(args.mac_wheels)
    if args.linux_wheels is None:
        for name, (ver, _) in mac.items():
            print(f"{name}=={ver}")
        return
    linux = wheel_pins(args.linux_wheels)
    if {name: pin[0] for name, pin in mac.items()} != {name: pin[0] for name, pin in linux.items()}:
        raise ValueError("Wheelhouses do not have the same resolved names and versions")
    print(f"# Generated from {args.input} by the documented two-platform wheel resolution.")
    print("# CPython 3.12, x86-64 Linux (glibc 2.28+) and Intel macOS (10.15+).")
    for name, (ver, sha) in sorted(mac.items()):
        hashes = " ".join(f"--hash=sha256:{h}" for h in sorted({sha, linux[name][1]}))
        print(f"{name}=={ver} {hashes}")


if __name__ == "__main__":
    main()
