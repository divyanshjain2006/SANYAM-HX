"""Exact offline geographic association for the approved synthetic ALG-03 profile."""

from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Any

PROFILE = json.loads(Path(__file__).with_name("profile.json").read_bytes())
D = 10**9
HALF = 180 * D
TURN = 2 * HALF
POLE = 90 * D
NO_POSITIVE = "CERTIFIED_NO_POSITIVE_AREA"
POSITIVE = "CERTIFIED_POSITIVE"
UNRESOLVED = "UNRESOLVED"
ID = re.compile(r"[a-z][a-z0-9-]{0,15}")
HARD = PROFILE["hard_limits"]
PRICE = PROFILE["prices"]
CODE_SHA = sha256(Path(__file__).read_bytes()).hexdigest()
type Box = tuple[int, int, int, int]
type SupportBounds = tuple[Box | None, Box | None]
type AreaBounds = tuple[Fraction, Fraction]
type Attempt = tuple[bytes, dict[str, Any]]


@dataclass(frozen=True, slots=True)
class Observation:
    """One synthetic support in nanodegrees and one representative time in microseconds."""

    id: str
    sensor: str
    t_us: int
    box: Box | None
    error: tuple[int, int] | None = (0, 0)
    index: bool = True


@dataclass(frozen=True, slots=True)
class Budget:
    """Per-phase limits for reserves, independent of scientific identity."""

    pairs: int = HARD["pairs"]
    work: int = HARD["work"]
    arithmetic_bits: int = HARD["arithmetic_bits"]
    evidence_bytes: int = HARD["evidence_bytes"]


class Incomplete(Exception):
    """A budget gate refused the attempt before any complete evidence was returned."""

    def __init__(
        self, phase: str, counter: str, required: int, limit: int, usage: dict[str, int]
    ) -> None:
        self.diagnosis = {
            "status": "INCOMPLETE_BUDGET",
            "phase": phase,
            "counter": counter,
            "required": required,
            "allowed": limit,
            "usage": dict(usage),
        }
        super().__init__(self.diagnosis)


class Meter:
    def __init__(self, budget: Budget, phase: str) -> None:
        if type(budget) is not Budget:
            raise ValueError("Expected a geographic budget")
        self.limits = asdict(budget)
        for key, value in self.limits.items():
            if type(value) is not int or not 0 <= value <= HARD[key]:
                raise ValueError(f"Invalid execution limit {key}")
        self.phase = phase
        self.usage = dict.fromkeys(self.limits, 0)

    def reserve(self, counter: str, amount: int) -> None:
        required = self.usage[counter] + amount if counter == "work" else amount
        if required > self.limits[counter]:
            raise Incomplete(self.phase, counter, required, self.limits[counter], self.usage)
        self.usage[counter] = max(self.usage[counter], required)

    def charge(self, operation: str, count: int = 1) -> None:
        self.reserve("work", PRICE[operation] * count)


def canonical(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "ascii"
    )


def normalize(box: Box) -> Box:
    west, south, east, north = box
    width = east - west
    west = -HALF if width == TURN else (west + HALF) % TURN - HALF
    return west, south, west + width, north


def domain(box: Box, chart: str) -> bool:
    west, south, east, north = box
    left, bottom, right, top = (part * D for part in PROFILE["charts"][chart]["extent_deg"])
    if not (bottom <= south < north <= top and 0 < east - west <= TURN):
        return False
    return right - left == TURN or any(
        left <= west + shift and east + shift <= right for shift in (-TURN, 0, TURN)
    )


def envelopes(row: Observation, chart: str) -> SupportBounds:
    if row.box is None or row.error is None:
        return None, None
    w, s, e, n = row.box
    x, y = row.error
    outer = normalize((w - x, s - y, e + x, n + y))
    if not domain(outer, chart):
        return None, None
    inner = normalize((w + x, s + y, e - x, n - y)) if w + x < e - x and s + y < n - y else None
    return inner, outer


def intersections(a: Box | None, b: Box | None) -> tuple[list[Box], bool]:
    if a is None or b is None:
        return [], False
    w, s, e, n = a
    x, y, z, t = b
    low, high = max(s, y), min(n, t)
    if low > high:
        return [], False
    # Quotient topology identifies every longitude at each pole.
    touching = (n == t == POLE) or (s == y == -POLE)
    parts = []
    for shift in (-TURN, 0, TURN):
        left, right = max(w, x + shift), min(e, z + shift)
        if left < right and low < high:
            parts.append((left, low, right, high))
        elif left <= right:
            touching = True
    return parts, touching


def area_interval(parts: list[Box]) -> AreaBounds:
    # On each hemisphere, u = 90 degrees - abs(latitude) in ticks.
    # u/90 <= cos(phi) <= pi*u/180. Integrate u exactly.
    integral = 0
    for w, s, e, n in parts:
        split = ((s, 0), (0, n)) if s < 0 < n else ((s, n),)
        for lo, hi in split:
            integral += (e - w) * (hi - lo) * (2 * POLE - abs(lo) - abs(hi))
    a2 = PROFILE["ellipsoid"]["semi_major_m"] ** 2
    lower = Fraction(integral * a2 * 99 * 9, 2 * POLE * (180 * D) ** 2 * 100)
    upper = Fraction(integral * a2 * 100 * 22**3, 4 * POLE * (180 * D) ** 2 * 99 * 7**3)
    return lower, upper


def proof(
    a: SupportBounds, b: SupportBounds, cap: int | None
) -> tuple[str, str, AreaBounds | None]:
    ai, ao = a
    bi, bo = b
    if ao is None or bo is None:
        return UNRESOLVED, "UNKNOWN_ENVELOPE", None
    inner, _ = intersections(ai, bi)
    outer, touching = intersections(ao, bo)
    lower = area_interval(inner)[0]
    upper = area_interval(outer)[1]
    if upper == 0:
        if not touching:
            return NO_POSITIVE, "DISJOINT", (lower, upper)
        topology = "TOUCH" if ai == ao and bi == bo else "CONTACT_UNCERTIFIED"
        return NO_POSITIVE, topology, (lower, upper)
    if lower == 0:
        return UNRESOLVED, "INTERVAL_CONTAINS_ZERO", (lower, upper)
    if cap is not None and upper - lower > cap:
        return UNRESOLVED, "AREA_ACCURACY_UNMET", (lower, upper)
    return POSITIVE, "POSITIVE", (lower, upper)


def admissible(rows: tuple[Observation, ...], chart: str, width: int | None) -> list[Observation]:
    if (
        type(chart) is not str
        or chart not in PROFILE["charts"]
        or not (width is None or type(width) is int and 0 < width <= 10**12)
    ):
        raise ValueError("Invalid chart or area interval width")
    ids = set()
    ordered = []
    for row in rows:
        if (
            type(row) is not Observation
            or type(row.id) is not str
            or len(row.id) > 16
            or not ID.fullmatch(row.id)
            or row.id in ids
            or type(row.sensor) is not str
            or row.sensor not in ("MODIS", "VIIRS")
            or type(row.t_us) is not int
            or not -(10**15) <= row.t_us <= 10**15
            or type(row.index) is not bool
        ):
            raise ValueError("Invalid endpoint")
        ids.add(row.id)
        box = row.box
        if box is not None:
            if (
                type(box) is not tuple
                or len(box) != 4
                or any(type(v) is not int or not -2 * TURN <= v <= 2 * TURN for v in box)
            ):
                raise ValueError("Invalid tick coordinates")
            box = normalize(box)
            if not domain(box, chart):
                raise ValueError("Support outside declared domain")
        if row.error is not None and (
            type(row.error) is not tuple
            or len(row.error) != 2
            or any(type(x) is not int or not 0 <= x <= D for x in row.error)
        ):
            raise ValueError("Invalid error radii")
        ordered.append(Observation(row.id, row.sensor, row.t_us, box, row.error, row.index))
    return sorted(ordered, key=lambda row: row.id)


def execute(
    rows: list[Observation] | tuple[Observation, ...],
    chart: str,
    area_width: int | None,
    budget: Budget,
    phase: str,
) -> Attempt:
    meter = Meter(budget, phase)
    meter.charge("pass")
    meter.reserve("arithmetic_bits", HARD["arithmetic_bits"])
    observation_limit = HARD["observations"]
    if type(rows) is list:
        # Copy at most one reference beyond the cap so growth is detected before validation.
        rows = tuple(rows[: observation_limit + 1])
    if type(rows) is not tuple or len(rows) > observation_limit:
        raise ValueError("Observation profile exceeded")
    meter.charge("observation", len(rows))
    authority = admissible(rows, chart, area_width)
    modis = [r for r in authority if r.sensor == "MODIS"]
    viirs = [r for r in authority if r.sensor == "VIIRS"]
    total = len(modis) * len(viirs)
    meter.reserve("pairs", total)
    bounds = PROFILE["evidence_reservation"]
    meter.reserve(
        "evidence_bytes",
        bounds["base_bytes"]
        + total * bounds["pair_bytes"]
        + len(authority) * bounds["endpoint_bytes"],
    )
    # Reserve one logical work unit per 64 bytes for output and readback.
    meter.reserve("work", (meter.usage["evidence_bytes"] + 63) // 64)
    recipe = sha256(
        canonical(
            {
                "profile": PROFILE,
                "reference_sha256": CODE_SHA,
                "chart": chart,
                "area_interval_max_width_m2": area_width,
                "endpoints": [asdict(r) for r in authority],
            }
        )
    ).hexdigest()
    support = {row.id: envelopes(row, chart) for row in authority}
    ledger = []
    states = dict.fromkeys((row.id for row in authority), "CERTIFIED_ZERO_EDGE")
    for m in modis:
        for v in viirs:
            meter.charge("pair")
            key = (m.id, v.id)
            delta = abs(m.t_us - v.t_us)
            entry = {
                "pair": key,
                "delta_us": delta,
                "route": "TIME_GATED",
                "outcome": "NOT_EVALUATED_TIME",
                "reason": "OUTSIDE_TIME_WINDOW",
            }
            if delta <= PROFILE["time_gate_us"]:
                a, b = support[m.id], support[v.id]
                route = "FALLBACK"
                if m.index and v.index and a[1] is not None and b[1] is not None:
                    meter.charge("outer_check")
                    outer, contact = intersections(a[1], b[1])
                    route = "CANDIDATE" if outer or contact else "CERTIFIED_PRUNE"
                if route == "CERTIFIED_PRUNE":
                    outcome, why, area = NO_POSITIVE, "DISJOINT", (Fraction(0), Fraction(0))
                else:
                    meter.charge("proof")
                    outcome, why, area = proof(a, b, area_width)
                entry.update(route=route, outcome=outcome, reason=why)
                if area is not None:
                    entry["area_m2"] = [str(value) for value in area]
                for endpoint in key:
                    if outcome == POSITIVE:
                        states[endpoint] = "HAS_POSITIVE_EDGE"
                    elif outcome == UNRESOLVED and states[endpoint] != "HAS_POSITIVE_EDGE":
                        states[endpoint] = "UNRESOLVED"
            ledger.append(entry)
    meter.charge("endpoint", len(states))
    for row in authority:
        if support[row.id][1] is None and states[row.id] != "HAS_POSITIVE_EDGE":
            states[row.id] = "UNRESOLVED"
        elif not (viirs if row.sensor == "MODIS" else modis):
            states[row.id] = "NO_OPPOSITE_ENDPOINTS"
    artifact = canonical({"recipe": recipe, "ledger": ledger, "dispositions": states})
    if len(artifact) > meter.usage["evidence_bytes"]:
        raise RuntimeError("Geographic artifact exceeds the proved reservation")
    execution = {"recipe": recipe, "budget": asdict(budget), "phase": phase}
    return artifact, {
        **execution,
        "execution_id": sha256(canonical(execution)).hexdigest(),
        "usage": meter.usage,
    }


def evaluate(
    rows: list[Observation] | tuple[Observation, ...],
    chart: str,
    budget: Budget = Budget(),
    *,
    area_width: int | None = None,
) -> Attempt:
    """Build canonical candidate bytes and execution provenance from trusted inputs."""
    return execute(rows, chart, area_width, budget, "evaluation")


def verify(
    rows: list[Observation] | tuple[Observation, ...],
    chart: str,
    submitted: bytes,
    budget: Budget = Budget(),
    *,
    area_width: int | None = None,
) -> Attempt:
    """Replay the complete authority and release evidence only on exact byte agreement."""
    if type(submitted) is not bytes:
        raise ValueError("Evidence must be bytes")
    # Reject large malformed submissions without decoding or hashing them.
    meter = Meter(budget, "publication")
    meter.reserve("evidence_bytes", len(submitted))
    artifact, provenance = execute(rows, chart, area_width, budget, "publication")
    if submitted != artifact:
        raise ValueError("Evidence does not match replay of the complete authority")
    return artifact, provenance
