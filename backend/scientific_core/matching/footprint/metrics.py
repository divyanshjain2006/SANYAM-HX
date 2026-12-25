"""Exact planar certification for synthetic straight-edged supports."""

from dataclasses import dataclass
from fractions import Fraction
from itertools import chain, combinations, pairwise, product
from typing import Any, Literal

from .resources import Meter, add_exact, at_most_exact, divide_exact, multiply_exact

GRID_PER_METRE = 1_000_000
MAX_COORDINATE = 1_000_000 * GRID_PER_METRE
# Bounded lattice differences have at most 41 bits. Orientation determinants
# are below 2**83. Event x coordinates have denominators below 2**83.
# A slab midpoint uses two such denominators and a factor two; a height
# adds one <=41-bit grid slope denominator. Cross-products of two heights
# and endpoint distance expressions fit in this conservative envelope.
# Shoelace sums also fit, including the platform list-length bound.
# Accumulated overlay widths and areas use the dynamic rational guards.
_GRID_INTERMEDIATE_BITS = 1024

type Point = tuple[int, int]
type ExactPoint = tuple[Fraction, Fraction] | Point
type Segment = tuple[Point, Point]
type Contact = Literal["POSITIVE_AREA", "EDGE_TOUCH", "POINT_TOUCH", "DISJOINT"]


class InvalidSupport(ValueError):
    """The supplied support fails the exact planar geometry policy."""


class IndeterminateGeometry(ArithmeticError):
    """A required exact metric could not be certified."""


@dataclass(frozen=True, slots=True)
class QualifiedFootprint:
    """Closed-set boundary and exact area in squared grid units."""

    segments: tuple[Segment, ...]
    area: Fraction


@dataclass(frozen=True, slots=True)
class FootprintPairMetrics:
    """Certified areas in m² and squared closed-set separation in m²."""

    modis_area_m2: Fraction
    viirs_area_m2: Fraction
    intersection_area_m2: Fraction
    union_area_m2: Fraction
    separation_squared_m2: Fraction
    contact: Contact

    @property
    def iou(self) -> Fraction:
        return self.intersection_area_m2 / self.union_area_m2

    @property
    def modis_overlap(self) -> Fraction:
        return self.intersection_area_m2 / self.modis_area_m2

    @property
    def viirs_overlap(self) -> Fraction:
        return self.intersection_area_m2 / self.viirs_area_m2

    @property
    def smaller_footprint_overlap(self) -> Fraction:
        return self.intersection_area_m2 / min(self.modis_area_m2, self.viirs_area_m2)


def _subtract(a: Point, b: Point) -> Point:
    return a[0] - b[0], a[1] - b[1]


def _cross(a: Point, b: Point) -> int:
    return a[0] * b[1] - a[1] * b[0]


def _segment_intersection(left: Segment, right: Segment) -> tuple[ExactPoint, ...]:
    """Two returned points identify a shared segment."""
    a, b = left
    c, d = right
    u, v, w = _subtract(b, a), _subtract(d, c), _subtract(c, a)
    divisor = _cross(u, v)
    if divisor:
        t = Fraction(_cross(w, v), divisor)
        s = Fraction(_cross(w, u), divisor)
        if 0 <= t <= 1 and 0 <= s <= 1:
            return ((a[0] + t * u[0], a[1] + t * u[1]),)
        return ()
    if _cross(w, u):
        return ()
    start = max(min(a, b), min(c, d))
    end = min(max(a, b), max(c, d))
    if start > end:
        return ()
    return (start,) if start == end else (start, end)


def _spans(
    segments: tuple[Segment, ...], x: Fraction, meter: Meter | None
) -> list[tuple[Fraction, Fraction]]:
    heights = []
    for (x0, y0), (x1, y1) in segments:
        if min(x0, x1) < x < max(x0, x1):
            heights.append(y0 + (x - x0) * Fraction(y1 - y0, x1 - x0))
    if meter is not None:
        meter.work(len(heights) * len(heights).bit_length())
    heights.sort()
    if len(heights) % 2:
        raise IndeterminateGeometry("Closed boundaries produced an odd crossing count.")
    return list(zip(heights[::2], heights[1::2], strict=True))


def _overlay(
    left: tuple[Segment, ...], right: tuple[Segment, ...], meter: Meter | None
) -> tuple[Fraction, int]:
    """Integrate piecewise-linear intersection width and find boundary contact dimension."""
    if meter is not None:
        meter.peak("arithmetic_bits", _GRID_INTERMEDIATE_BITS)
        meter.work(len(left) * len(right) + len(left) + len(right))
        meter.scratch((len(left) + len(right)) * 256)
    x_breaks = {Fraction(point[0]) for edge in chain(left, right) for point in edge}
    dimension = -1
    for a, b in product(left, right):
        points = _segment_intersection(a, b)
        if points and meter is not None:
            meter.scratch((len(x_breaks) + len(points)) * 256)
        x_breaks.update(Fraction(point[0]) for point in points)
        dimension = max(dimension, len(points) - 1)
    area = Fraction(0)
    if meter is not None:
        meter.work(len(x_breaks) * len(x_breaks).bit_length())
    for low, high in pairwise(sorted(x_breaks)):
        if meter is not None:
            # Allow for scanning and sorting active crossings. Grid-derived
            # event, midpoint and boundary-height expressions fit 1024 bits.
            meter.work(len(left) + len(right))
        x = (low + high) / 2
        a_spans, b_spans = _spans(left, x, meter), _spans(right, x, meter)
        if meter is not None:
            meter.work(len(a_spans) * len(b_spans))
        width = Fraction(0)
        for (bottom_a, top_a), (bottom_b, top_b) in product(a_spans, b_spans):
            common = min(top_a, top_b) - max(bottom_a, bottom_b)
            if common > 0:
                width = add_exact(width, common, meter)
        if width:
            slab = high - low
            area = add_exact(area, multiply_exact(width, slab, meter), meter)
    return area, dimension


def _ring(raw: Any, meter: Meter | None) -> QualifiedFootprint:
    if (
        not isinstance(raw, list)
        or len(raw) < 4
        or any(
            not isinstance(point, list)
            or len(point) != 2
            or any(
                type(value) is not int or not -MAX_COORDINATE <= value <= MAX_COORDINATE
                for value in point
            )
            for point in raw
        )
        or raw[0] != raw[-1]
    ):
        raise InvalidSupport("Expected an explicitly closed ring on the bounded integer grid.")
    size = len(raw) - 1
    if meter is not None:
        meter.charge("segments", size)
        meter.work(size * (size - 1) // 2 + size)
    vertices = tuple(map(tuple, raw))
    if len(set(vertices[:-1])) != len(vertices) - 1:
        raise InvalidSupport("Each ring vertex must be unique apart from the closure point.")
    segments = tuple(pairwise(vertices))
    for (i, a), (j, b) in combinations(enumerate(segments), 2):
        shared = _segment_intersection(a, b)
        adjacent = j == i + 1 or (i == 0 and j == len(segments) - 1)
        if len(shared) != int(adjacent):
            raise InvalidSupport("Ring segments cross, touch themselves or overlap.")
    area = Fraction(abs(sum(_cross(a, b) for a, b in segments)), 2)
    if not area:
        raise InvalidSupport("A ring must enclose positive area.")
    return QualifiedFootprint(segments, area)


def _validate_ring_contacts(rings: list[QualifiedFootprint], meter: Meter | None) -> None:
    # Cycles in the ring/contact-point incidence graph disconnect polygon
    # interior. A point shared by three or more rings is a single node.
    contacts: dict[ExactPoint, set[int]] = {}
    links = 0
    for (i, left), (j, right) in combinations(enumerate(rings), 2):
        if meter is not None:
            meter.work(len(left.segments) * len(right.segments))
        for a, b in product(left.segments, right.segments):
            points = _segment_intersection(a, b)
            if len(points) == 2:
                raise InvalidSupport("Polygon rings may touch at points only.")
            if points:
                incident = contacts.setdefault(points[0], set())
                links += int(i not in incident) + int(j not in incident)
                if meter is not None:
                    meter.scratch(len(contacts) * 256 + links * 64)
                incident.update((i, j))
    parents = list(range(len(rings)))

    def root(i: int) -> int:
        while parents[i] != i:
            if meter is not None:
                meter.work(1)
            i = parents[i]
        return i

    for incident in contacts.values():
        roots = {root(i) for i in incident}
        if len(roots) != len(incident):
            raise InvalidSupport("Ring contacts disconnect polygon interior.")
        first = min(roots)
        for component in roots:
            parents[component] = first


def _polygon(raw: Any, meter: Meter | None) -> QualifiedFootprint:
    if not isinstance(raw, list) or not raw:
        raise InvalidSupport("A Polygon needs an exterior ring.")
    rings = [_ring(ring, meter) for ring in raw]
    shell, *holes = rings
    for hole in holes:
        inside, _ = _overlay(shell.segments, hole.segments, meter)
        if inside != hole.area:
            raise InvalidSupport("A hole extends outside its exterior ring.")
    for a, b in combinations(holes, 2):
        overlap, _ = _overlay(a.segments, b.segments, meter)
        if overlap:
            raise InvalidSupport("Hole interiors overlap.")
    _validate_ring_contacts(rings, meter)
    area = shell.area - sum(hole.area for hole in holes)
    if area <= 0:
        raise InvalidSupport("A polygon must have positive support area.")
    return QualifiedFootprint(tuple(edge for ring in rings for edge in ring.segments), area)


def qualify(geometry: Any, *, meter: Meter | None = None) -> QualifiedFootprint:
    """Validate Polygon or MultiPolygon coordinates expressed as integer micrometres."""
    if not isinstance(geometry, dict) or set(geometry) != {"type", "coordinates"}:
        raise InvalidSupport("Expected a planar Polygon or MultiPolygon object.")
    if meter is not None:
        meter.peak("arithmetic_bits", _GRID_INTERMEDIATE_BITS)
    coords = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        return _polygon(coords, meter)
    if geometry["type"] != "MultiPolygon" or not isinstance(coords, list) or not coords:
        raise InvalidSupport("Expected a nonempty planar Polygon or MultiPolygon.")
    parts = tuple(_polygon(part, meter) for part in coords)
    for a, b in combinations(parts, 2):
        overlap, dimension = _overlay(a.segments, b.segments, meter)
        if overlap or dimension == 1:
            raise InvalidSupport("Multipart components overlap or share an edge.")
    return QualifiedFootprint(
        tuple(edge for part in parts for edge in part.segments), sum(part.area for part in parts)
    )


def _point_segment_squared(point: Point, segment: Segment) -> Fraction:
    a, b = segment
    dx, dy = _subtract(b, a)
    px, py = _subtract(point, a)
    projection = Fraction(px * dx + py * dy, dx * dx + dy * dy)
    t = min(1, max(0, projection))
    return Fraction((px - t * dx) ** 2 + (py - t * dy) ** 2)


def measure_pair(
    modis: QualifiedFootprint, viirs: QualifiedFootprint, *, meter: Meter | None = None
) -> FootprintPairMetrics:
    """Certify overlap sign and contact in exact arithmetic before wire conversion."""
    area, dimension = _overlay(modis.segments, viirs.segments, meter)
    # Source areas are grid shoelace totals under the fixed-width geometry
    # reservation. The accumulated overlap can contain growing denominators.
    if area.numerator < 0 or not at_most_exact(area, min(modis.area, viirs.area), meter):
        raise IndeterminateGeometry("Intersection area is outside certified bounds.")
    distance_squared = Fraction(0)
    if area:
        contact: Contact = "POSITIVE_AREA"
    elif dimension == 1:
        contact = "EDGE_TOUCH"
    elif dimension == 0:
        contact = "POINT_TOUCH"
    else:
        contact = "DISJOINT"
        if meter is not None:
            meter.work(4 * len(modis.segments) * len(viirs.segments))
        distance_squared = min(
            min(
                *(_point_segment_squared(p, b) for p in a),
                *(_point_segment_squared(p, a) for p in b),
            )
            for a, b in product(modis.segments, viirs.segments)
        )
        if distance_squared.numerator <= 0:
            raise IndeterminateGeometry(
                "Disjoint boundaries lack a positive separation certificate."
            )
    scale = Fraction(GRID_PER_METRE**2)
    combined = add_exact(modis.area, viirs.area, meter)
    union = add_exact(combined, -area, meter)
    return FootprintPairMetrics(
        divide_exact(modis.area, scale, meter),
        divide_exact(viirs.area, scale, meter),
        divide_exact(area, scale, meter),
        divide_exact(union, scale, meter),
        divide_exact(distance_squared, scale, meter),
        contact,
    )
