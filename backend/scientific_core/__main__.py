"""Offline CLI for the scientific record foundation."""

import argparse
import json
import sys
from pathlib import Path

from . import (
    SCHEMA_VERSION,
    Diagnostic,
    Record,
    ScientificError,
    load_synthetic_bundle,
    read_json,
    sha256_file,
    validate_configuration,
)
from .fixtures import DEFAULT_ARTIFACTS, DEFAULT_BUNDLE


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise ScientificError(
            Diagnostic("usage", "INVALID_COMMAND", "Invalid command or arguments. See --help.")
        )


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="python -m scientific_core", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("schema-version", help="Report the loaded contract version.")
    for name, help_text in (
        (
            "validate-observation",
            "Check the structure and record-local invariants of one observation.",
        ),
        ("validate-config", "Check a configuration and return its canonical identifier."),
        ("sha256", "Hash the exact bytes of a local file."),
    ):
        commands.add_parser(name, help=help_text).add_argument("path", type=Path)
    bundle = commands.add_parser(
        "validate-synthetic", help="Validate the synthetic graph and sidecar."
    )
    bundle.add_argument("--bundle", type=Path, default=DEFAULT_BUNDLE)
    bundle.add_argument("--artifacts", type=Path, default=DEFAULT_ARTIFACTS)
    return parser


def _run(args: argparse.Namespace) -> dict:
    match args.command:
        case "schema-version":
            return {"schema_version": SCHEMA_VERSION}
        case "validate-observation":
            record = Record("Observation", read_json(args.path))
            return {"observation_id": record.identifier, "validation_scope": "RECORD_LOCAL"}
        case "validate-config":
            record = validate_configuration(read_json(args.path))
            return {"config_id": record.identifier, "validation_scope": "RECORD_LOCAL"}
        case "validate-synthetic":
            bundle = load_synthetic_bundle(args.bundle, args.artifacts)
            return {
                "schema_version": bundle.data["schema_version"],
                "data_origin": bundle.data["data_origin"],
                "observations": len(bundle.data["observations"]),
                "associations": len(bundle.data["candidate_associations"]),
                "validation_scope": "SYNTHETIC_GRAPH",
            }
        case "sha256":
            return {"sha256": sha256_file(args.path)}
        case _:
            raise AssertionError("Unhandled internal command")


def main(argv: list[str] | None = None) -> int:
    try:
        result = _run(_parser().parse_args(argv))
    except ScientificError as error:
        print(json.dumps({"error": error.diagnostic.to_dict()}), file=sys.stderr)
        return 2 if error.diagnostic.category == "usage" else 1
    except OSError:
        detail = Diagnostic("io", "LOCAL_FILE_IO", "A required local file could not be read.")
        print(json.dumps({"error": detail.to_dict()}), file=sys.stderr)
        return 3
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
