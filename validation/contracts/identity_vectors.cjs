// Verification only. The published JCS implementation handles all canonicalization.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const assert = require('node:assert/strict');
const canonicalize = require(process.env.SANYAM_CANONICALIZE || 'canonicalize');

function parseInput(text) {
  const value = JSON.parse(text, (key, item, context) => {
    if (!key.isWellFormed() || (typeof item === 'string' && !item.isWellFormed()))
      throw new Error('unpaired surrogate');
    if (typeof item === 'number' && (!Number.isFinite(item) ||
        (/^-?\d+$/.test(context.source) && !Number.isSafeInteger(item))))
      throw new Error('non-interoperable number');
    return item;
  });
  // JSON.parse has checked the grammar but collapses duplicate names. Walk
  // string tokens and object delimiters while the original spelling is available.
  const scopes = [];
  for (const token of text.matchAll(/"(?:\\.|[^"\\])*"\s*:?|[{}]/gu)) {
    if (token[0] === '{') scopes.push(new Set());
    else if (token[0] === '}') scopes.pop();
    else if (token[0].endsWith(':')) {
      const key = JSON.parse(token[0].slice(0, -1));
      if (scopes.at(-1).has(key)) throw new Error('duplicate property');
      scopes.at(-1).add(key);
    }
  }
  return value;
}
const vectors = JSON.parse(fs.readFileSync(path.join(__dirname, 'identity_vectors.json'), 'utf8'));
for (const test of vectors) {
  const serialize = () => canonicalize(parseInput(test.input_json));
  if (test.expected_failure) {
    assert.throws(serialize, undefined, test.name);
  } else {
    const encoded = serialize();
    assert.equal(encoded, test.canonical, test.name);
    const digest = crypto.createHash('sha256').update(encoded, 'utf8').digest('hex');
    assert.equal(digest, test.sha256);
    assert.equal('test:' + digest, test.identity);
  }
}
console.log('JavaScript passed ' + vectors.length + ' identity vectors');
