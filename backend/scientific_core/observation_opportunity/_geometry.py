"""Exact planar opportunity geometry for the registered synthetic profile."""

from collections import Counter
from fractions import Fraction
from itertools import product

CLASSES = {
    "FIRE": "FIRE_DETECTED",
    "CLEAR": "VALID_NON_DETECTION",
    "CLOUD": "CLOUD_OBSCURED",
    "UNQUALIFIED": "UNQUALIFIED",
    "INVALID": "INVALID_OBSERVATION",
    "DELETED": "INVALID_OBSERVATION",
    "MISSING": "MISSING_OBSERVATION",
    "UNKNOWN": "UNKNOWN",
}
QUALIFIED = ("FIRE_DETECTED", "VALID_NON_DETECTION")


def support(box):
    if box is None:
        return "SUPPORT_UNKNOWN"
    if (
        type(box) not in (list, tuple)
        or len(box) != 4
        or any(type(x) is not int or abs(x) > 524288 for x in box)
        or box[0] >= box[2]
        or box[1] >= box[3]
    ):
        return "SUPPORT_INVALID"
    return "SUPPORTED"


def valid_interval(interval):
    return (
        type(interval) in (list, tuple)
        and len(interval) == 2
        and all(type(x) is int and 0 <= x <= 2**50 for x in interval)
        and interval[0] <= interval[1]
    )


def timing(interval, window):
    if interval is None:
        return "UNKNOWN"
    if not valid_interval(interval):
        return "INVALID"
    lower, upper = interval
    start, end = window
    if lower > upper:
        return "INVALID"
    if upper < start or lower >= end:
        return "OUT"
    return "IN" if lower >= start and upper < end else "UNRESOLVED"


def contains(box, x, y):
    return box[0] <= x < box[2] and box[1] <= y < box[3]


def intersection(a, b):
    box = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return box if box[0] < box[2] and box[1] < box[3] else None


def atoms(target, boxes):
    clipped = [target, *(piece for b in boxes if (piece := intersection(b, target)))]
    xs = sorted({r[i] for r in clipped for i in (0, 2)})
    ys = sorted({r[i] for r in clipped for i in (1, 3)})
    for (y0, y1), (x0, x1) in product(zip(ys, ys[1:], strict=False), zip(xs, xs[1:], strict=False)):
        yield x0, y0, (x1 - x0) * (y1 - y0)


def prepare_authority(authority):
    occurrences, identities, envelope = authority.rows, authority.identities, authority.envelope
    window = authority.window
    local, unmapped, notes = [], [], []
    details = {}
    for locator, code, box, interval in identities:
        spatial, disposition = support(box), timing(interval, window)
        details[locator] = {"class": code, "support": spatial, "time": disposition}
        if disposition == "OUT":
            continue
        if code == "DETECTION_ONLY":
            if disposition == "IN":
                notes.append(locator)
            continue
        if spatial != "SUPPORTED":
            unmapped.append(locator)
            continue
        label = CLASSES[code] if disposition == "IN" else "UNKNOWN"
        local.append((box, label, code, disposition))
    return occurrences, identities, envelope, local, unmapped, notes, details


def area_ledger(authority):
    occurrences, identities, envelope, local, unmapped, notes, details = prepare_authority(
        authority
    )
    target = authority.target
    areas, reasons = Counter(), Counter()
    atom_ledger = []
    labels = [record[0] for record in local]
    for x, y, area in atoms(target, labels + list(envelope or ())):
        hits = {(label, raw, time) for box, label, raw, time in local if contains(box, x, y)}
        classes = {label for label, _, _ in hits}
        if "FIRE_DETECTED" in classes:
            label = "FIRE_DETECTED"
        elif "VALID_NON_DETECTION" in classes:
            label = "VALID_NON_DETECTION"
        elif len(classes) == 1:
            label = next(iter(classes))
        elif classes:
            label = "UNKNOWN"
            reasons["CONFLICTING_NONQUALIFIED_CLASSES"] += area
        else:
            outside = envelope is not None and not any(contains(r, x, y) for r in envelope)
            label = "OUTSIDE_SWATH" if outside else "UNKNOWN"
        areas[label] += area
        atom_ledger.append([x, y, area, label])
    d = (target[2] - target[0]) * (target[3] - target[1])
    q = sum(areas[label] for label in QUALIFIED)
    unknown = areas["UNKNOWN"] + areas["MISSING_OBSERVATION"]
    exact = q + areas["OUTSIDE_SWATH"] == d or (authority.complete and not unknown and not unmapped)
    assert sum(areas.values()) == d
    primary_occurrence = {}
    occurrences_ledger = []
    for occurrence, locator, _, box, _ in occurrences:
        representative = primary_occurrence.setdefault(locator, occurrence)
        clip = intersection(box, target) if support(box) == "SUPPORTED" else None
        overlap = (
            None
            if support(box) != "SUPPORTED"
            else (0 if clip is None else (clip[2] - clip[0]) * (clip[3] - clip[1]))
        )
        occurrences_ledger.append(
            {
                "occurrence": occurrence,
                "locator": locator,
                "representative": representative,
                "disposition": details[locator],
                "support_overlap_m2": overlap,
            }
        )
    return {
        "occurrences": occurrences_ledger,
        "areas": {k: v for k, v in areas.items() if v},
        "denominator_m2": d,
        "qualified_m2": q,
        "fractions": {k: str(Fraction(v, d)) for k, v in areas.items() if v},
        "atoms": atom_ledger,
        "coverage": str(Fraction(q, d)),
        "upper": str(Fraction(q if exact else d - areas["OUTSIDE_SWATH"], d)),
        "exact": exact,
        "counts": [len(occurrences), len(identities)],
        "annotations": notes,
        "unmapped": unmapped,
        "reasons": dict(reasons),
        "sources": details,
    }
