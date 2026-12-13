"""Admit acquisition provenance without implementing acquisition or standardization."""

import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field

from backend.scientific_core import parse_json
from backend.scientific_core.provenance import artifact_bytes, verify_bytes

_DISPOSITIONS = {"ACCEPTED", "QUARANTINED", "EXCLUDED"}
_ATTEMPT_STATES = {"SUCCEEDED", "FAILED", "UNATTEMPTED"}
_RESOLVED_SKIPS = {"UNAVAILABLE_STREAM", "WINDOW_OUTSIDE_REPORTED_BOUNDS"}
_COMPLETE_PLATFORMS = {"PLATFORM_ROWS_RETURNED", "ZERO_RETURNED_ROWS"}
ACQUISITION_PROJECTION = "be01-acquisition-v1"


@dataclass(frozen=True, slots=True)
class AcquisitionSlot:
    """One required request from the trusted acquisition plan."""

    number: int
    source: str
    platforms: tuple[str, ...]
    days: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AcquisitionPublication:
    """Trusted internal 011B1 handoff plus explicit downstream row exclusions."""

    manifest: Mapping[str, str]
    exclusions: Mapping[tuple[str, int], str] = field(default_factory=dict)
    slots: tuple[AcquisitionSlot, ...] = ()
    region_crs84: tuple[int | float, ...] = ()


def _counts(dispositions: Counter) -> dict:
    return {
        "parsed": sum(dispositions.values()),
        **{name.lower(): dispositions[name] for name in sorted(_DISPOSITIONS)},
    }


def _recorded_counts(value: object, expected: dict) -> bool:
    return (
        isinstance(value, dict)
        and value == expected
        and all(type(count) is int for count in value.values())
    )


def _planned_receipts(
    source: AcquisitionPublication, manifest: dict
) -> dict[AcquisitionSlot, dict]:
    slots = source.slots
    plan = {slot.number: slot for slot in slots}
    if (
        len(plan) != len(slots)
        or sum(not slot.platforms for slot in slots) != 1
        or not any(slot.platforms for slot in slots)
        or any(type(slot.number) is not int or slot.number < 1 for slot in slots)
        or len(source.region_crs84) != 4
        or any(
            slot.platforms and (not slot.days or tuple(sorted(set(slot.days))) != slot.days)
            for slot in slots
        )
    ):
        raise ValueError("Acquisition requires a trusted plan with control and area slots.")
    receipts = manifest.get("receipts")
    if not isinstance(receipts, list):
        raise ValueError("Acquisition publication requires request receipts.")
    matched = {}
    totals = Counter()
    for receipt in receipts:
        request = receipt.get("request") if isinstance(receipt, dict) else None
        number = request.get("number") if isinstance(request, dict) else None
        slot = plan.get(number) if type(number) is int else None
        if (
            slot is None
            or slot in matched
            or request.get("source") != slot.source
            or request.get("platforms") != list(slot.platforms)
            or request.get("region_crs84") != list(source.region_crs84)
            or (slot.days and request.get("dates_utc") != [slot.days[0], slot.days[-1]])
        ):
            raise ValueError("Acquisition receipts do not uniquely match the required plan.")
        state = receipt.get("disposition")
        if state not in _ATTEMPT_STATES:
            raise ValueError("Acquisition receipt has an unsupported disposition.")
        matched[slot] = receipt
        totals[state] += 1
    if len(matched) != len(slots) or not _recorded_counts(
        manifest.get("request_counts"),
        {
            "planned": len(slots),
            "attempted": totals["SUCCEEDED"] + totals["FAILED"],
            **{state.lower(): totals[state] for state in _ATTEMPT_STATES},
        },
    ):
        raise ValueError("Acquisition has missing receipts or inconsistent request accounting.")
    return matched


def _asset_pin(receipt: dict, origin: str, artifacts: Mapping[str, bytes]) -> dict:
    reference, response = receipt.get("asset"), receipt.get("response")
    if (
        receipt.get("structurally_valid") is not True
        or not isinstance(reference, dict)
        or reference.get("data_origin") != origin
        or not isinstance(response, dict)
        or type(response.get("status")) is not int
        or not 200 <= response["status"] < 300
        or response["status"] == 206
        or response.get("body_complete") is not True
    ):
        raise ValueError("A successful receipt requires a validated response and raw asset.")
    pin = {key: reference.get(key) for key in ("asset_id", "sha256", "size_bytes", "locator")}
    sha, size, ref = pin["sha256"], pin["size_bytes"], pin["locator"]
    if (
        not isinstance(sha, str)
        or not re.fullmatch(r"[0-9a-f]{64}", sha)
        or pin["asset_id"] != "asset:" + sha
        or type(size) is not int
        or size <= 0
        or type(response.get("admitted_bytes")) is not int
        or response["admitted_bytes"] != size
        or not isinstance(ref, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9:._-]*", ref)
    ):
        raise ValueError("Acquisition raw evidence has an invalid identity or reference.")
    verify_bytes(artifact_bytes(artifacts, ref), sha, size_bytes=size)
    return pin


def _complete_platforms(manifest: dict, receipts: Mapping[AcquisitionSlot, dict]) -> bool:
    expected = {(slot.number, platform): slot for slot in receipts for platform in slot.platforms}
    platforms = manifest.get("platforms")
    if not isinstance(platforms, list) or len(platforms) != len(expected):
        raise ValueError("Acquisition platform evidence does not match the required area slots.")
    complete = True
    for evidence in platforms:
        if not isinstance(evidence, dict):
            raise ValueError("Acquisition platform evidence must be an object.")
        key = (evidence["request_number"], evidence["platform"])
        slot = expected.pop(key, None)
        if slot is None or slot.source != evidence["source"]:
            raise ValueError(
                "Acquisition platform evidence does not match the required area slots."
            )
        dates = evidence.get("dates")
        if (
            not isinstance(dates, list)
            or not all(isinstance(day, dict) for day in dates)
            or tuple(day.get("date") for day in dates) != slot.days
        ):
            raise ValueError("Acquisition requires dated platform evidence.")
        receipt = receipts[slot]
        rows = receipt.get("rows")
        if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
            raise ValueError("Acquisition logical rows must be objects.")
        platform_state = (
            receipt.get("reason")
            if receipt["disposition"] != "SUCCEEDED"
            else _platform_state(rows, evidence["platform"])
        )
        if evidence["disposition"] != platform_state:
            raise ValueError("Acquisition platform status contradicts its receipt.")
        complete &= platform_state in _COMPLETE_PLATFORMS and all(
            day.get("coverage") == "UNVERIFIED_COVERAGE" for day in dates
        )
    return complete


def _platform_state(rows: list[dict], platform: str) -> str:
    if not rows:
        return "ZERO_RETURNED_ROWS"
    if any(row.get("platform") == platform for row in rows):
        return "PLATFORM_ROWS_RETURNED"
    if any(row.get("platform") is None for row in rows):
        return "PLATFORM_UNRESOLVED"
    return "EXPECTED_PLATFORM_NOT_RETURNED"


def acquisition_record(
    source: AcquisitionPublication,
    bundle: dict,
    artifacts: Mapping[str, bytes],
) -> dict:
    """Verify the handoff and produce a small immutable application receipt."""
    entry = {"ref": source.manifest["ref"], "sha256": source.manifest["sha256"]}
    content = artifact_bytes(artifacts, entry["ref"])
    verify_bytes(content, entry["sha256"])
    manifest = parse_json(content)
    if not isinstance(manifest, dict) or manifest.get("data_origin") != bundle["data_origin"]:
        raise ValueError("Acquisition origin differs from the dataset origin.")
    status = manifest.get("acquisition_scope")
    if status not in {"COMPLETE_RESPONSE_SET", "PARTIAL_ACQUISITION"}:
        raise ValueError("A failed or unsupported acquisition cannot publish a dataset.")
    receipts = _planned_receipts(source, manifest)
    area = [receipt for slot, receipt in receipts.items() if slot.platforms]
    has_success = any(r["disposition"] == "SUCCEEDED" for r in area)
    resolved = all(
        r["disposition"] == "SUCCEEDED"
        or (r["disposition"] == "UNATTEMPTED" and r.get("reason") in _RESOLVED_SKIPS)
        for r in area
    )
    execution = "COMPLETE_REQUEST_EXECUTION" if resolved else "INCOMPLETE_REQUEST_EXECUTION"
    complete = all(r["disposition"] == "SUCCEEDED" for r in receipts.values())
    complete_platforms = _complete_platforms(manifest, receipts)
    if (
        not has_success
        or manifest.get("request_execution") != execution
        or (status == "COMPLETE_RESPONSE_SET") != (complete and complete_platforms)
    ):
        raise ValueError("Acquisition request receipts contradict the asserted scope.")

    asset_records = {a["asset_id"]: a for a in bundle["raw_assets"]}
    evidence = {}
    rows = {}
    totals = Counter()
    for slot, receipt in receipts.items():
        partition = receipt.get("row_counts")
        records = receipt.get("rows")
        if receipt["disposition"] != "SUCCEEDED":
            if (
                partition is not None
                or records != []
                or receipt.get("asset") is not None
                or (receipt["disposition"] == "UNATTEMPTED" and receipt.get("response") is not None)
            ):
                raise ValueError("Unadmitted acquisition receipt contains logical rows.")
            continue
        reason = receipt.get("reason")
        parsed = receipt.get("parsed_rows")
        if type(parsed) is not int or parsed < 0:
            raise ValueError("A successful receipt requires a parsed row count.")
        pin = _asset_pin(receipt, bundle["data_origin"], artifacts)
        asset_id = pin["asset_id"]
        if asset_id in evidence and evidence[asset_id] != pin:
            raise ValueError("Acquisition raw evidence conflicts under an immutable identity.")
        evidence[asset_id] = pin
        if not slot.platforms:
            if partition is not None or records != [] or reason != "VALIDATED_AVAILABILITY":
                raise ValueError("Control receipt contradicts its planned role.")
            continue
        expected_reason = "VALIDATED_CSV_WITH_ROWS" if parsed else "VALIDATED_ZERO_RETURNED_ROWS"
        if not isinstance(records, list) or parsed != len(records) or reason != expected_reason:
            raise ValueError("A successful area receipt requires consistent logical rows.")
        counts = Counter()
        for ordinal, record in enumerate(records, 1):
            disposition = record["disposition"]
            platform = record.get("platform")
            if (
                disposition not in _DISPOSITIONS
                or (disposition == "ACCEPTED" and platform not in slot.platforms)
                or type(record["ordinal"]) is not int
                or record["ordinal"] != ordinal
                or record["locator"]["asset_id"] != asset_id
                or type(record["locator"]["logical_record_ordinal"]) is not int
                or record["locator"]["logical_record_ordinal"] != ordinal
            ):
                raise ValueError("Acquisition logical row accounting is inconsistent.")
            row = (asset_id, ordinal)
            partition_entry = (disposition, platform)
            if row in rows and rows[row] != partition_entry:
                raise ValueError("Acquisition row disposition conflicts across receipts.")
            rows[row] = partition_entry
            counts[disposition] += 1
        if not _recorded_counts(partition, _counts(counts)):
            raise ValueError("Acquisition receipt counts disagree with its row dispositions.")
        totals.update(counts)
    if not _recorded_counts(manifest.get("area_row_counts"), _counts(totals)):
        raise ValueError("Acquisition summary disagrees with admitted area receipts.")
    if any(
        asset_id not in evidence
        or any(asset[field] != value for field, value in evidence[asset_id].items())
        for asset_id, asset in asset_records.items()
    ):
        raise ValueError("Dataset raw assets are outside admitted acquisition evidence.")

    sources = {row["record_id"]: row for row in bundle["source_records"]}
    platforms = {product["descriptor_id"]: product["platform"] for product in bundle["products"]}
    members = set()
    for observation in bundle["observations"]:
        record = sources[observation["source_record_id"]]
        locator = record["locator"]
        if locator["kind"] != "CSV":
            raise ValueError("An acquisition publication requires logical CSV row references.")
        key = (record["asset_id"], locator["ordinal"])
        if rows.get(key) != ("ACCEPTED", platforms[observation["descriptor_id"]]):
            raise ValueError(
                "Published observations and exclusions do not reconcile accepted acquisition rows."
            )
        members.add(key)
    excluded = dict(source.exclusions)
    if any(
        type(ordinal) is not int or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,79}", reason)
        for (_, ordinal), reason in excluded.items()
    ):
        raise ValueError("Standardization exclusions require a logical ordinal and reason code.")
    accepted = {row for row, (disposition, _) in rows.items() if disposition == "ACCEPTED"}
    if members & excluded.keys() or members | excluded.keys() != accepted:
        raise ValueError(
            "Published observations and exclusions do not reconcile accepted acquisition rows."
        )
    return {
        "projection": ACQUISITION_PROJECTION,
        "region_crs84": list(source.region_crs84),
        "required_slots": [
            {
                "number": slot.number,
                "source": slot.source,
                "platforms": list(slot.platforms),
                "days": list(slot.days),
            }
            for slot in sorted(receipts, key=lambda slot: slot.number)
        ],
        "manifest": entry,
        "acquisition_scope": status,
        "row_counts": _counts(totals),
        "raw_evidence": [evidence[key] for key in sorted(evidence)],
        "standardization_exclusions": [
            {"asset_id": asset_id, "ordinal": ordinal, "reason": reason}
            for (asset_id, ordinal), reason in sorted(excluded.items())
        ],
    }
