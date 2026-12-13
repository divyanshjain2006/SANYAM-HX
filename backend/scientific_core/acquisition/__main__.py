"""Inspect the pilot or exercise it with generated, clearly artificial CSV."""

import argparse
import json
from dataclasses import asdict
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from .csv_profiles import AREA_HEADER, AVAILABILITY_HEADER, PLATFORM_TOKENS
from .runner import run_pilot
from .scope import PILOT, PILOT_ID, Execution, Request
from .storage import SyntheticAssetStore
from .transport import Response, SyntheticCredential, SyntheticTransport


class OfflineArguments(argparse.ArgumentParser):
    def error(self, _message: str) -> None:
        super().error("Invalid offline acquisition arguments.")


def _demonstration(
    request: Request, _credential: SyntheticCredential, _deadline: float
) -> Response:
    if request.platforms:
        tokens = {platform: token for token, platform in PLATFORM_TOKENS.items()}
        version = "6.1" if request.source == "MODIS_SP" else "2.0"
        data = [",".join(AREA_HEADER)]
        data.extend(
            f"28,75,2024-01-01,{tokens[platform]},{version}" for platform in request.platforms
        )
    else:
        data = [",".join(AVAILABILITY_HEADER)]
        data.extend(f"{item.source},2024-01-01,2024-01-05" for item in PILOT.requests[1:])

    body = BytesIO(("\n".join(data) + "\n").encode("ascii"))
    return Response(
        200, (("Content-Type", "text/csv; charset=us-ascii"),), lambda size, _: body.read(size)
    )


def main() -> None:
    parser = OfflineArguments(prog="python -m scientific_core.acquisition", description=__doc__)
    parser.add_argument("--simulate", action="store_true", help="Use artificial responses only.")
    parser.add_argument("--source-revision", help="Optional Git SHA for synthetic provenance.")
    args = parser.parse_args()
    if args.simulate:
        with TemporaryDirectory(prefix="sanyam-firms-synthetic-") as scratch:
            report = run_pilot(
                SyntheticTransport(_demonstration),
                lambda: SyntheticCredential(b"SYNTHETIC_OFFLINE_FIXTURE"),
                SyntheticAssetStore(Path(scratch).resolve()),
                execution=Execution.SYNTHETIC,
                source_revision=args.source_revision,
            )
        report["asset_storage"] = "TEMPORARY_DEMONSTRATION_ASSETS_REMOVED"
    else:
        report = {
            "pilot_id": PILOT_ID,
            "execution": "DRY_RUN",
            "live_authorized": False,
            "authorization_status": "LIVE_DISABLED_TASK_011B1_A",
            "region_crs": "OGC:CRS84",
            "tls_hostname_and_certificate_verification_required": True,
            "scope": asdict(PILOT),
            "availability_gate": "EXACT_STANDARD_STREAM_BOUNDS_MUST_SPAN_ALL_FIVE_UTC_DATES",
            "firms_weighted_transactions": None,
        }
    print(json.dumps(report, default=str, indent=2))


if __name__ == "__main__":
    main()
