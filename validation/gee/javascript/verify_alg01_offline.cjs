// Exercise the real Code Editor script in Node against the subset of EE APIs it uses.
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync, writeFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');

const hash = (bytes) => createHash('sha256').update(bytes).digest('hex');
const unwrap = (value) => value instanceof NumberValue || value instanceof StringValue
  ? value.value : value;

class NumberValue {
  constructor(value) { this.value = unwrap(value); }
  add(right) { return new NumberValue(this.value + unwrap(right)); }
  subtract(right) { return new NumberValue(this.value - unwrap(right)); }
  multiply(right) { return new NumberValue(this.value * unwrap(right)); }
  divide(right) { return new NumberValue(this.value / unwrap(right)); }
  pow(right) { return new NumberValue(this.value ** unwrap(right)); }
  eq(right) { return this.value === unwrap(right); }
  abs() { return new NumberValue(Math.abs(this.value)); }
  sqrt() { return new NumberValue(Math.sqrt(this.value)); }
  sin() { return new NumberValue(Math.sin(this.value)); }
  cos() { return new NumberValue(Math.cos(this.value)); }

  // Earth Engine Number.atan2 has receiver x and argument y.
  atan2(y) { return new NumberValue(Math.atan2(unwrap(y), this.value)); }
}

class StringValue {
  constructor(value) { this.value = value; }
  cat(right) { return new StringValue(this.value + unwrap(right)); }
}

class Feature {
  constructor(properties) {
    this.properties = Object.fromEntries(
      Object.entries(properties).map(([key, value]) => [key, unwrap(value)])
    );
  }
  get(key) { return this.properties[key]; }
  getNumber(key) { return new NumberValue(this.get(key)); }
  getString(key) { return new StringValue(this.get(key)); }
}

class Collection {
  constructor(rows) { this.rows = Array.from(rows); }
  filter(predicate) { return new Collection(this.rows.filter(predicate)); }
  map(transform) { return new Collection(this.rows.map(transform)); }
  merge(other) { return new Collection(this.rows.concat(other.rows)); }
  sort(key) {
    const value = (row) => row.get(key);
    return new Collection([...this.rows].sort((a, b) => (value(a) > value(b)) - (value(a) < value(b))));
  }
}

const ee = {
  Number: (value) => new NumberValue(value),
  Feature: (object, properties) => properties ? new Feature(properties) : object,
  FeatureCollection: (rows) => rows instanceof Collection ? rows : new Collection(rows),
  Algorithms: { If: (condition, yes, no) => condition ? yes : no },
  Filter: {
    eq: (key, value) => (row) => row.get(key) === value,
    lte: (key, value) => (row) => row.get(key) <= value,
    inList: (key, values) => (row) => values.includes(row.get(key)),
    notNull: (keys) => (row) => keys.every((key) => row.get(key) != null),
    maxDifference: ({ difference, leftField, rightField }) =>
      (left, right) => Math.abs(left.get(leftField) - right.get(rightField)) <= difference
  },
  Join: {
    inner: (leftKey, rightKey) => ({
      apply: (left, right, predicate) => new Collection(left.rows.flatMap(
        (a) => right.rows.filter((b) => predicate(a, b)).map(
          (b) => new Feature({ [leftKey]: a, [rightKey]: b })
        )
      ))
    })
  }
};

function analyticalCases(context) {
  assert.equal(ee.Number(1).atan2(0).value, 0);
  assert.equal(ee.Number(0).atan2(1).value, Math.PI / 2);
  assert.equal(ee.Number(-1).atan2(0).value, Math.PI);
  const rad = Math.PI / 180;
  // Degree differences are analytically known on the equator, meridian and date line.
  const cases = [
    ['coincident', [30, 25], [30, 25], 0, 0],
    ['small angle', [0, 0], [0.000001, 0], 0.000001 * rad, 1e-20],
    ['opposite hemispheres', [30, -60], [30, 60], 120 * rad, 2e-15],
    ['antipodal', [0, 0], [180, 0], Math.PI, 2e-15],
    ['near antipodal', [0, 0], [179.999999, 0], 179.999999 * rad, 2e-15],
    ['antimeridian', [179.99, 0], [-179.99, 0], 0.02 * rad, 2e-15]
  ];
  const feature = ([longitude, latitude]) => new Feature({ longitude, latitude });
  return cases.map(([name, left, right, expected, tolerance]) => {
    const actual = context.centralAngle(feature(left), feature(right)).value;
    assert.ok(Math.abs(actual - expected) <= tolerance, name);
    return { name, left, right, expected_rad: expected, actual_rad: actual, absolute_tolerance_rad: tolerance };
  });
}

function compareGrid(context, observations, inventory) {
  const actual = context.syntheticSensitivityGrid(observations).rows;
  assert.equal(inventory.length, 16);
  const grid = inventory.map((run) => {
    const config = run.provenance.configuration;
    const distance = config.parameters.max_centroid_distance_m;
    const time = config.max_acquisition_delta_s;
    const rows = actual.filter((edge) =>
      edge.get('distance_limit_m') === distance && edge.get('time_limit_s') === time);
    const pairs = rows.map((edge) => edge.get('pair_key')).sort();
    const expected = run.candidate_associations.map(
      (edge) => edge.modis_observation_id + '|' + edge.viirs_observation_id
    ).sort();
    assert.deepEqual(pairs, expected, `full endpoint equality at ${distance} m / ${time} s`);
    return { distance_m: distance, time_s: time, edge_count: pairs.length, pair_list_sha256: hash(JSON.stringify(pairs)) };
  });
  assert.equal(actual.length, grid.reduce((sum, row) => sum + row.edge_count, 0));
  return grid;
}

const [, , sourceDirectory, reportFile] = process.argv;
assert.ok(sourceDirectory && reportFile, 'Usage: node verify_alg01_offline.cjs SOURCE_DIRECTORY REPORT');
const script = readFileSync(join(__dirname, 'verify_alg01.js'));
const points = readFileSync(join(sourceDirectory, 'positioned-observations.geojson'));
const inventory = readFileSync(join(sourceDirectory, 'candidate-inventory.json'));
const observations = new Collection(JSON.parse(points).features.map((row) => new Feature(row.properties)));
const context = vm.createContext({ ee });
vm.runInContext(script.toString('utf8'), context);
const report = {
  scope: 'SYNTHETIC local Earth Engine API emulation',
  hosted_execution: false,
  comparator_sha256: hash(script),
  observation_geojson_sha256: hash(points),
  expected_inventory_sha256: hash(inventory),
  analytical_cases: analyticalCases(context),
  grid: compareGrid(context, observations, JSON.parse(inventory))
};
writeFileSync(reportFile, JSON.stringify(report, null, 2) + '\n');
process.stdout.write('Passed 6 analytical angle cases and all 16 complete endpoint-set comparisons.\n');
