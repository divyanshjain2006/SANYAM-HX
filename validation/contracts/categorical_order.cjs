// Independent verification of the identity v1 categorical array ordering.
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const vectors = require('./categorical_order_vectors.json');
const canonicalize = require('canonicalize');

function compareCodePoints(left, right) {
  const a = Array.from(left, symbol => symbol.codePointAt(0));
  const b = Array.from(right, symbol => symbol.codePointAt(0));
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    if (a[i] !== b[i]) return a[i] - b[i];
  }
  return a.length - b.length;
}

function serialize(values, reverseFilters, compare = compareCodePoints) {
  if (values.some(value => !value.isWellFormed())) throw new Error('invalid-unicode');
  if (new Set(values).size !== values.length) throw new Error('duplicate-category');
  const filters = [
    vectors.numeric_filter,
    { ...vectors.categorical_filter, value: [...values].sort(compare) },
  ];
  if (reverseFilters) filters.reverse();
  filters.sort((a, b) => Buffer.compare(Buffer.from(canonicalize(a)), Buffer.from(canonicalize(b))));
  return canonicalize(['config', '1', { ...vectors.base, native_confidence_filters: filters }]);
}

for (const test of vectors.cases) {
  if (test.expected_failure) {
    assert.throws(() => serialize(test.values, test.reverse_filters), {
      message: test.expected_failure,
    });
  } else {
    const canonical = serialize(test.values, test.reverse_filters);
    assert.equal(canonical, test.canonical, test.name);
    assert.equal(crypto.createHash('sha256').update(canonical).digest('hex'), test.sha256, test.name);
  }
}

const divergent = vectors.cases.find(test => test.name === 'supplementary-and-private-use');
const compareCodeUnits = (a, b) => a === b ? 0 : (a < b ? -1 : 1);
assert.notEqual(serialize(divergent.values, false, compareCodeUnits), divergent.canonical);
console.log(`JavaScript passed ${vectors.cases.length} identity v1 categorical-order vectors`);
