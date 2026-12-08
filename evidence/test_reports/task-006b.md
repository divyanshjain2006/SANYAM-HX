# Task 006B — Local scientific contract verification

**Result:** the 0.1.0 schema passed its Draft 2020-12 meta-schema check. The complete synthetic observation bundle passed structural and graph checks. The support sidecar is a fixture byte manifest rather than an ObservationBundle instance. Its source and output artifacts were checked by reference and digest, and its replay probe was executed. No scientific processing, real product qualification or Codespaces run was performed.

| Check | Actual evidence |
|---|---|
| Schema | Python jsonschema validated the meta-schema, resolved the 38 local reference occurrences and passed 10 positive and 23 negative structural cases, including the complete bundle. |
| Time formats | An explicitly registered date-time checker uses the schema's UTC-only, Gregorian, 0–6 fractional digit profile and Python calendar validation. Invalid dates, hour 24, non-UTC offsets and malformed strings fail. This format checker is narrower than general RFC 3339 and deliberately excludes leap-second tokens under the draft. |
| Identity vectors | Eight positive and seven rejection vectors passed in each language. Both checked the same persisted inputs, expected canonical UTF-8 bytes, SHA-256 and prefixed identity. Hand-specified expected canonical strings include nested key sorting, preserved array order, UTF-16 key ordering, normalization differences, empty string, null, numeric spelling and negative zero. Invalid cases include duplicate decoded keys, unsafe integer token, non-finite values and lone surrogate. |
| Scientific and provenance checks | Six source observations, six pair edges including four eligible edges, six dispositions and four run attempts form the synthetic graph. Checksum, fixture output, native token, confidence, zero/missing FRP, measurement occurrence, evidence reference, configuration and ID checks passed. Thirteen intentionally corrupted graph variants were rejected. |
| Identity scenarios | Replaying identical bytes and the same locator reproduced the expected observation. Overlapping query and reversed-file examples retained equal row content under distinct assets. Changing the collection changed product/observation identity. Reordering configuration properties preserved its hash. Changing a threshold changed config identity. A different run changed edge identity. Appending revised geometry and QC evidence preserved observation bytes and IDs. |
| Time and geometry semantics | 1,799 / 1,800 / 1,801 s across UTC midnight produced eligible / eligible / outside the reported-time gate in the conceptual check. Missing acquisition time was preserved. The geometry quality branches and CRS84 coordinate bounds were exercised. Numerical geometry acceptance cases are specified in the checklist. |

## Exact local commands

Run from the repository root. The paths below identify this execution environment. For a future authorized isolated environment, use its Python/Node paths and installed validation-only dependencies.

```sh
export PYTHONPATH=/Applications/QGIS.app/Contents/Resources/python3.11/site-packages
export SANYAM_CANONICALIZE=/Users/salonij/Documents/GitHub/OrbitForge/server/node_modules/canonicalize
CHECK_PYTHON=/private/tmp/sanyam-006b.eVnhz9/venv/bin/python
"$CHECK_PYTHON" -B validation/contracts/conformance.py
"$CHECK_PYTHON" -B validation/contracts/identity_vectors.py
node validation/contracts/identity_vectors.cjs
"$CHECK_PYTHON" -B validation/contracts/scientific_invariants.py
python3 -m ruff check --isolated --no-cache validation/contracts/*.py
git diff --check
```

Local host was macOS x86-64. CPython 3.12.16 in a temporary venv used the existing QGIS distribution of jsonschema 4.26.0, jsonschema-specifications 2025.9.1, referencing 0.37.0, rpds-py 2026.6.3 and attrs 26.1.0. The QGIS directory name contains python3.11, but its rpds binary is compiled for CPython 3.12. The host Python 3.14 could not import that extension. Node v24.20.0 used canonicalize 2.1.0 from an existing local installation. Ruff 0.17.6 was already installed. Owner approval covered installing only rfc8785 0.1.4 in the temporary venv. The tests themselves operate on local assets.

After separate approval for a clean Codespaces test environment, the proposed install commands are `python -m pip install 'jsonschema==4.26.0' 'rfc8785==0.1.4'` inside the isolated venv and `npm install --prefix /tmp/sanyam-contract-tools --no-save --package-lock=false canonicalize@2.1.0`. Set SANYAM_CANONICALIZE to that installation and omit the Mac PYTHONPATH. These are development-only direct versions, not a resolved transitive lock. No application dependency or package manifest was changed. [Draft 2020-12](https://json-schema.org/draft/2020-12) · [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html) · [Python RFC 8785 package](https://pypi.org/project/rfc8785/0.1.4/)

## Defect disposition and limits

The uncertain equivalence assessment referenced a fixture evidence note that had no target. Supplying the note in the sidecar fixes reference integrity. This is an additive fixture correction. The schema, synthetic source CSV bytes and bundle retain their prior identities. The full sidecar file checksum changes. The earlier temporary checker used fixture-limited sorted-key Python serialization and a partial schema evaluator. Persistent tests now use two JCS libraries and the formal validator. No production canonicalizer was introduced.

Several shapes pass structural validation while violating scientific policy. Structural validation itself rejects non-null P0 probabilities. The reusable semantic checks reject standardized point longitude +180, MODIS with a VIIRS-only platform, unknown references, missing null reasons, reversed acquisition intervals, non-minute-aligned minute anchors, and an unmatched disposition for a point-ineligible input. The structural validator cannot establish identity, completeness of a search, upstream retrieval independence, or polygon validity. Search completeness in the example is a fixture assertion. A real adjudicated equivalence or shared FRP retrieval requires external evidence.

No schema version migration or identifier rehash is required for these changes. Before Task 007 adopts the draft, obtain owner approval of projection immutability, temporal precision, semantic-validation obligations, identity and counting rules. Deployment-scale replay, full official conformance suites, topology/geodesic calculations, general calibration, real provider QA/field mapping and product qualification remain outside this evidence. Scientific validity cannot be inferred from this suite.
