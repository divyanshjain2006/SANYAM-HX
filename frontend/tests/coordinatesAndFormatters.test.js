import { describe, expect, it } from 'vitest';
import {
  bboxToLeafletRectangles,
  crs84PolygonToLeafletRings,
  crs84ToLatLng,
  hasAntimeridianSeam,
  isValidCrs84Point,
  parseBboxInput,
  pointInBbox,
} from '@/maps/coordinates.js';
import {
  formatAcquisitionTime,
  formatFrpMeasurement,
  formatMissingReason,
  formatNativeConfidence,
} from '@/utils/formatters.js';

describe('CRS84 coordinate conversion and antimeridian helpers', () => {
  it('converts CRS84 [lon, lat] to Leaflet [lat, lon] and rejects invalid coordinates', () => {
    expect(crs84ToLatLng([120.5, -33.8])).toEqual([-33.8, 120.5]);
    expect(crs84ToLatLng([0, 0])).toEqual([0, 0]);
    expect(() => crs84ToLatLng([181, 0])).toThrow(/Invalid CRS84/);
    expect(() => crs84ToLatLng([0, -95])).toThrow(/Invalid CRS84/);
    expect(isValidCrs84Point(null)).toBe(false);
    expect(isValidCrs84Point([NaN, 0])).toBe(false);
  });

  it('converts GeoJSON polygon rings and detects antimeridian splits', () => {
    const rings = crs84PolygonToLeafletRings([
      [
        [-0.0001, -0.0001],
        [0.0001, -0.0001],
        [0.0001, 0.0001],
        [-0.0001, 0.0001],
        [-0.0001, -0.0001],
      ],
    ]);
    expect(rings[0][0]).toEqual([-0.0001, -0.0001]);
    expect(rings[0][1]).toEqual([-0.0001, 0.0001]);

    expect(
      hasAntimeridianSeam({
        type: 'MultiPolygon',
        coordinates: [
          [[[179.9, 0], [180, 0], [180, 0.1], [179.9, 0.1], [179.9, 0]]],
          [[[-180, 0], [-179.9, 0], [-179.9, 0.1], [-180, 0.1], [-180, 0]]],
        ],
      })
    ).toBe(true);
  });

  it('parses and splits antimeridian-wrapping bounding boxes (west > east)', () => {
    const parsed = parseBboxInput('179,-1,-179,1');
    expect(parsed.error).toBeNull();
    expect(parsed.bbox).toEqual([179, -1, -179, 1]);
    expect(parsed.wrapsAntimeridian).toBe(true);

    const rects = bboxToLeafletRectangles(parsed.bbox);
    expect(rects).toHaveLength(2);
    expect(rects[0]).toEqual([[-1, 179], [1, 180]]);
    expect(rects[1]).toEqual([[-1, -180], [1, -179]]);

    expect(pointInBbox([179.5, 0], parsed.bbox)).toBe(true);
    expect(pointInBbox([-179.5, 0], parsed.bbox)).toBe(true);
    expect(pointInBbox([0, 0], parsed.bbox)).toBe(false);

    expect(parseBboxInput('10,20,10,30').error).toMatch(/Zero-width/);
    expect(parseBboxInput('10,30,20,10').error).toMatch(/south < north/);
  });
});

describe('Scientific semantic formatters', () => {
  it('distinguishes valid zero FRP from missing FRP', () => {
    const zeroFrp = formatFrpMeasurement([
      {
        measurement_id: 'measurement:1',
        source_key: 'frp',
        quantity: 'FRP',
        raw_value: '0',
        value: 0,
        unit: 'MW',
        validity: 'VALID',
        missing_reasons: {},
      },
    ]);
    expect(zeroFrp.state).toBe('VALID_ZERO');
    expect(zeroFrp.value).toBe(0);
    expect(zeroFrp.display).toBe('0 MW (valid zero)');

    const missingFrp = formatFrpMeasurement([
      {
        measurement_id: 'measurement:2',
        source_key: 'frp',
        quantity: 'FRP',
        raw_value: '',
        value: null,
        unit: 'MW',
        validity: 'MISSING',
        missing_reasons: { '/value': 'NOT_PROVIDED' },
      },
    ]);
    expect(missingFrp.state).toBe('MISSING');
    expect(missingFrp.value).toBeNull();
    expect(missingFrp.display).toContain('Missing');
    expect(missingFrp.display).toContain('NOT_PROVIDED');
  });

  it('preserves numeric vs categorical native confidence without probability claims', () => {
    const modis = formatNativeConfidence({
      encoding: 'NUMERIC',
      raw_value: '25',
      scheme: 'fixture-modis',
      numeric_value: 25,
    });
    expect(modis.display).toBe('25 (numeric)');
    expect(modis.note).toMatch(/not a calibrated fire probability/i);

    const viirs = formatNativeConfidence({
      encoding: 'CATEGORICAL',
      raw_value: 'n',
      scheme: 'fixture-viirs',
    });
    expect(viirs.display).toBe('"n" (categorical)');
    expect(viirs.numericValue).toBeNull();
  });

  it('preserves acquisition timestamp precision, interval basis, and missing reasons', () => {
    const acq = formatAcquisitionTime({
      utc: '2000-01-01T00:00:00Z',
      precision: 'MINUTE',
      provenance: 'fixture minute labels anchored at minute start',
      native_date: '2000-01-01',
      native_time: '0000',
      interval: {
        start_utc: '2000-01-01T00:00:00Z',
        end_utc: '2000-01-01T00:01:00Z',
        basis: 'TIMESTAMP_PRECISION',
      },
    });
    expect(acq.precision).toBe('MINUTE');
    expect(acq.precisionNote).toMatch(/Minute-level anchor/);
    expect(acq.intervalDisplay).toContain('TIMESTAMP_PRECISION');
    expect(formatMissingReason('NOT_EVALUATED')).toBe('Not evaluated');
  });
});
