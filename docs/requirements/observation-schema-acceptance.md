# Task 006 schema review and acceptance

**Status** v0.1.0 accepted by the owner for initial development on 2026-12-08. Task 006B verification is recorded locally and in the [hosted result](../../evidence/test_reports/task-008b-hosted-ci.md). This is a companion to the existing [38-requirement matrix](requirements_traceability.csv). It adds coverage links without changing requirement IDs, priorities, statuses or the Task 005 source documents.

| Requirement | Draft coverage | Acceptance evidence still needed |
|---|---|---|
| DAT-001 | Observation, RawAsset, SourceRecordReference, NativeMeasurement and identity policy | Verify asset replay/idempotence and independent source keys. Test CSV record ordinals, embedded newlines, native extra axes and contradictory inputs. |
| DAT-002 | ProductDescriptor and [preliminary mappings](../architecture/observation-source-mappings.md) | Qualify actual feed headers, product variants, collection/build/mode and QA per platform. |
| QC-001 | QCResult, NativeConfidence, raw QA and missing reasons | Verify native confidence schemes and rule-cardinality across runs. A low-confidence source survives filtering. |
| ALG-001, RES-001 | AssociationConfig and the Haversine preset | Reject incompatible controls. Validate exact inclusive time and distance boundaries and timestamp precision; approve the radius before use. |
| ALG-002, GEO-001, UNC-001 | Footprint branch, GeometryRecord and CandidateAssociation metrics | Verify analytical containment, touch, CRS/area, antimeridian splitting, covariance limitations and indexed candidate recall. |
| ALG-003, UNC-002 | Bipartite edges, separate dispositions, null P0 probabilities | Validate duplicate-edge scope, edge/disposition consistency, abstention, all neighbour cardinalities and probability rejection in P0. |
| REP-001, VAL-001, NFR-001, NFR-002 | Versioned recipe and attempt IDs, timestamps, digests and evidence references | Check run replay, immutable publication, calibration of reference methods, interrupted attempt and distinct retries. |
| ARCH-001, API-001, NFR-004 | Platform-neutral record graph with no runtime dependencies | Later check independent local Python calls; Task 007 defines transport and version/error policy. |
| SEC-001, SAFE-001 | Sanitized references and synthetic labelling; distinct observation, time and confidence evidence | Redact credentials and unstable locators. Test audience rendering for missing coverage and approximate geometry. |
| OBS-001, FRP-001–003, AGG-001–003, SCI-001 | Explicit extension boundaries and lineage hooks | Later scientific contracts and independent validation. P0 schema neither models these outputs nor establishes their accuracy. |

## Review checklist and future tests

- Compare source and derived models. A reprocessing run must not mutate observations, change their IDs silently, or discard unmatched/low-confidence records.
- Use a standards-compliant Draft 2020-12 validator offline to check schema and examples. Exercise missing keys, out-of-range coordinates/fractions, unknown fields, wrong algorithm parameters and non-null P0 probability. A separate semantic validator must check keys/identity, source origin, joins, timestamps and missing reason consistency.
- Compare RFC 8785 golden bytes across languages, including non-ASCII keys, escaped strings, negative zero and limiting integer/float values. JavaScript/Python schema use requires a package choice and reproducibility plan later.
- Test collection changes, repeated file retrieval paths, overlapping CSV pulls with duplicate visible attributes, multiple records in a pixel reference, shared FRP retrieval support and contradictory identity evidence.
- Verify CRS source truth, ring topology, winding, dateline and pole cases independently with documented tolerance. Test invalid/missing fallback. No reader should derive a native footprint from scan/track dimensions alone.
- Keep product mapping qualification distinct from fixture review. No NASA source file or external documentation is used by the synthetic examples.
- Require owner approval of the schema and scientific policies recorded in [ADR-0002](../decisions/0002-common-observation-schema.md) before Task 007 builds transport or persistence-facing contracts. Task 005 requirements and existing decisions retain their review status.

## Synthetic fixture coverage

The [bundle](../../contracts/examples/synthetic_observation_bundle.json) contains six invented records and two experimental configs. The [supporting artifacts](../../contracts/examples/synthetic_observation_artifacts.json) store fixture UTF-8 bytes for resolving content hashes and an exact repeated-ingestion identity probe. They are synthetic and bear no NASA verification. Four eligible edges form a many-to-many graph, with separate rejected, insufficient and unmatched/not-evaluated cases. MODIS and VIIRS examples preserve different confidence schemes, minute timestamps, absence of QA, zero vs missing FRP, identical reported position/time on distinct source rows, point and approximate geometry, and run/evidence provenance.

## Offline checks executed

Parsed each of the three JSON documents using the Python standard library.
An ad hoc Python checker resolved all local schema references, checked the
field dictionary, inspected both fixture files and exercised 11 negative
shape cases. It cross-checked all six observations and six edges against
source tokens, identifiers, units, timestamps and four run manifests. It also
checked the repeated-ingestion identity probe and the local documentation
links. The existing requirements matrix still contains 38 unique IDs across
21 categories. The first fixture check exposed a schema inconsistency: an
empty source token was prohibited despite the documented native-field policy.
The raw lexical field now accepts an empty string and its decoded numeric
value remains nullable. The corrected checks passed. The ad hoc checker does
not establish Draft 2020-12 validator conformance, full RFC 8785 test-vector
coverage, product authenticity or scientific accuracy.

## Task 006B analytical acceptance cases

Coordinates in the first four cases are Cartesian metres in one common local reference frame. They define reference expectations for future geometry tests. Task 006B validated geometry record shapes and sample ring closure only.

| Case | Input | Reference expectation |
|---|---|---|
| Containment | A = [0,4] × [0,4], B = [1,2] × [1,2] | Intersection 1 m², union 16 m², IoU 1/16, directional overlaps 1/16 and 1. Closed-set separation 0 m, boundary distance 1 m. |
| Partial overlap | Two 2 m squares offset 1 m horizontally | Intersection 2 m², union 6 m², IoU 1/3, directional overlaps 1/2, separation 0 m. |
| Boundary contact | Two 2 m squares sharing one side | Zero intersection area and zero separation. Positive-area and touch-inclusive gates give different outcomes. |
| Disjoint polygons | A = [0,2] × [0,2], B = [3,5] × [0,2] | Zero overlap, 1 m separation. A configured inclusive 1 m bound admits the pair. |
| Off nadir | Elongated supported footprint intersects a smaller footprint whose centroid lies outside the baseline gate | Geometry-first candidate search retains the overlap; record support quality, actual dimensions and orientation provenance. |
| Antimeridian | Narrow footprint spanning 179.9° E to 179.9° W | Represent split pieces at ±180°. Compare small local geodesic area against an independent reference. An almost-world-spanning polygon fails. |
| Invalid | Unclosed ring, self-intersection, zero-area ring or corrupted source values | Preserve source evidence. Use INVALID with null geometry or a separately documented repair with new identity. Withhold area-based metrics. |
| Missing | No usable coordinates or footprint support | MISSING with null geometry and reason, or POINT_ONLY if a verified centre exists. A missing footprint never creates zero overlap. |

The [Task 006B execution record](../../evidence/test_reports/task-006b.md) supersedes the earlier limitation concerning formal meta-schema and cross-language checks for this draft. The requirements matrix and the Task 006 owner gate are unchanged.
