"""Expose the checkout's scientific package in an isolated virtual environment."""

import argparse
import sys
import sysconfig
from importlib.util import find_spec
from pathlib import Path


def check_import_origin(backend: Path) -> None:
    spec = find_spec("scientific_core")
    expected = backend / "scientific_core" / "__init__.py"
    if spec is None or spec.origin is None or Path(spec.origin).resolve() != expected:
        raise SystemExit(
            "scientific_core does not resolve to this checkout. Register it in this worktree's venv."
        )
    from scientific_core.schema import SCHEMA_PATH, SCHEMA_VERSION

    contract = (
        backend.parent / "contracts/schemas" / f"common_observation_{SCHEMA_VERSION}.schema.json"
    )
    if SCHEMA_PATH.resolve() != contract or not contract.is_file():
        raise SystemExit("The scientific schema must resolve to this checkout's local contract.")
    print("Verified scientific_core import and schema resolve to this checkout.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify registration without writing.")
    args = parser.parse_args()
    if sys.prefix == sys.base_prefix:
        raise SystemExit("Use the repository virtual environment or another isolated environment.")
    backend = Path(__file__).resolve().parents[1]
    if args.check:
        check_import_origin(backend)
        return
    if "\n" in str(backend) or "\r" in str(backend):
        raise SystemExit("The checkout path cannot contain a line break.")
    purelib = Path(sysconfig.get_path("purelib"))
    (purelib / "sanyam_hx_scientific_core.pth").write_text(str(backend) + "\n", encoding="utf-8")
    print("Registered the scientific_core checkout in this virtual environment.")


if __name__ == "__main__":
    main()
