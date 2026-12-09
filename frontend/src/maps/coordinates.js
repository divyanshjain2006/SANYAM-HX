/**
 * OGC:CRS84 ([longitude, latitude]) <-> Leaflet ([latitude, longitude]) helpers.
 * Never invents coordinates for null positions and explicitly tracks antimeridian wraps.
 */

const STRICT_NUMERIC_TOKEN = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/;

export function isValidCrs84Point(coords) {
  if (!Array.isArray(coords) || coords.length !== 2) return false;
  const [lon, lat] = coords;
  return (
    typeof lon === 'number' &&
    typeof lat === 'number' &&
    Number.isFinite(lon) &&
    Number.isFinite(lat) &&
    lon >= -180 &&
    lon <= 180 &&
    lat >= -90 &&
    lat <= 90
  );
}

/**
 * Convert CRS84 [longitude, latitude] to Leaflet [latitude, longitude].
 */
export function crs84ToLatLng(coords) {
  if (!isValidCrs84Point(coords)) {
    throw new Error(`Invalid CRS84 coordinate pair: ${JSON.stringify(coords)}`);
  }
  const [lon, lat] = coords;
  return [lat, lon];
}

export function crs84RingToLatLngs(ring) {
  if (!Array.isArray(ring)) {
    throw new Error('GeoJSON ring must be an array of coordinates.');
  }
  return ring.map(crs84ToLatLng);
}

export function crs84PolygonToLeafletRings(polygonCoords) {
  if (!Array.isArray(polygonCoords)) {
    throw new Error('GeoJSON Polygon coordinates must be an array of rings.');
  }
  return polygonCoords.map(crs84RingToLatLngs);
}

function isSeamLongitude(lon) {
  return typeof lon === 'number' && Number.isFinite(lon) && Math.abs(Math.abs(lon) - 180) < 1e-9;
}

function ringCrossesOrTouchesSeam(ring) {
  if (!Array.isArray(ring) || ring.length === 0) return false;
  let prevLon = null;
  for (const pt of ring) {
    if (!Array.isArray(pt) || typeof pt[0] !== 'number' || !Number.isFinite(pt[0])) continue;
    const lon = pt[0];
    if (isSeamLongitude(lon)) return true;
    if (prevLon !== null && Math.abs(lon - prevLon) > 180) return true;
    prevLon = lon;
  }
  return false;
}

/**
 * Check numerically if a GeoJSON Polygon or MultiPolygon touches ±180° seam vertices
 * or spans > 180° longitude between adjacent vertices.
 */
export function hasAntimeridianSeam(geoJson) {
  if (!geoJson || typeof geoJson !== 'object') return false;
  if (geoJson.type === 'Polygon' && Array.isArray(geoJson.coordinates)) {
    return geoJson.coordinates.some(ringCrossesOrTouchesSeam);
  }
  if (geoJson.type === 'MultiPolygon' && Array.isArray(geoJson.coordinates)) {
    return geoJson.coordinates.some(
      (poly) => Array.isArray(poly) && poly.some(ringCrossesOrTouchesSeam)
    );
  }
  return false;
}

/**
 * Return true when drawing a naive planar straight segment between posA and posB
 * would wrap across the entire map (|Δlon| > 180°).
 */
export function segmentCrossesAntimeridian(posA, posB) {
  if (!isValidCrs84Point(posA) || !isValidCrs84Point(posB)) return false;
  return Math.abs(posA[0] - posB[0]) > 180;
}

/**
 * Parse and validate a CRS84 bounding box string "west,south,east,north"
 * following docs/api/v1.md rules (west > east wraps the antimeridian).
 * Rejects blank/whitespace-only components before numeric conversion.
 */
export function parseBboxInput(raw) {
  const trimmed = (raw ?? '').trim();
  if (!trimmed) return { bbox: null, error: null, wrapsAntimeridian: false };

  const parts = trimmed.split(',').map((p) => p.trim());
  if (parts.length !== 4) {
    return {
      bbox: null,
      error: 'Bounding box must have 4 comma-separated numbers: west,south,east,north.',
      wrapsAntimeridian: false,
    };
  }

  for (const part of parts) {
    if (part === '' || !STRICT_NUMERIC_TOKEN.test(part)) {
      return {
        bbox: null,
        error: 'Bounding box components must be explicit finite numbers (no blank or non-numeric entries).',
        wrapsAntimeridian: false,
      };
    }
  }

  const nums = parts.map((p) => {
    const n = Number(p);
    return Object.is(n, -0) ? 0 : n;
  });

  if (nums.some((n) => !Number.isFinite(n))) {
    return {
      bbox: null,
      error: 'Bounding box coordinates must be finite numbers.',
      wrapsAntimeridian: false,
    };
  }

  const [west, south, east, north] = nums;
  if (west < -180 || west >= 180) {
    return {
      bbox: null,
      error: 'West longitude must be in [-180, 180).',
      wrapsAntimeridian: false,
    };
  }
  if (east <= -180 || east > 180) {
    return {
      bbox: null,
      error: 'East longitude must be in (-180, 180].',
      wrapsAntimeridian: false,
    };
  }
  if (south < -90 || north > 90 || south >= north) {
    return {
      bbox: null,
      error: 'Latitude bounds must satisfy -90 <= south < north <= 90.',
      wrapsAntimeridian: false,
    };
  }
  if (west === east) {
    return {
      bbox: null,
      error: 'Zero-width bounding box (west == east) is invalid.',
      wrapsAntimeridian: false,
    };
  }

  return {
    bbox: [west, south, east, north],
    error: null,
    wrapsAntimeridian: west > east,
  };
}

/**
 * Split an antimeridian-wrapping bbox [west, south, east, north] (west > east)
 * into two Leaflet LatLngBounds-compatible rectangles: [west..180] and [-180..east].
 */
export function bboxToLeafletRectangles(bbox) {
  if (!Array.isArray(bbox) || bbox.length !== 4) return [];
  const [west, south, east, north] = bbox;
  if (west > east) {
    return [
      [
        [south, west],
        [north, 180],
      ],
      [
        [south, -180],
        [north, east],
      ],
    ];
  }
  return [
    [
      [south, west],
      [north, east],
    ],
  ];
}

export function pointInBbox(position, bbox) {
  if (!isValidCrs84Point(position) || !Array.isArray(bbox) || bbox.length !== 4) return false;
  const [lon, lat] = position;
  const [west, south, east, north] = bbox;
  if (lat < south || lat > north) return false;
  if (west <= east) {
    return lon >= west && lon <= east;
  }
  return (lon >= west && lon <= 180) || (lon >= -180 && lon <= east);
}
