# Common scientific observation schema

**Task 006 · proposed draft 0.1.0.** The [JSON Schema](../../contracts/schemas/common_observation_0.1.0.schema.json) is the authoritative field dictionary. Every declared field has a description, type or reference, and an explicit required or optional position. Units are part of the field name or supplied by the native source. This document supplies semantic checks that a structural schema cannot enforce. The domain model has no dependency on API routing, Python validation libraries, databases or a frontend.

## Records and relationships

| Model | Ownership and cardinality |
|---|---|
| RawAsset | Immutable bytes identified by SHA-256. One asset may support many records. Storage locations and later receipts can be recorded separately without changing byte identity. |
| ProductDescriptor | Immutable revision of capabilities for a source product version. Many observations may reference the same descriptor and a product version may have several descriptor revisions. |
| SourceRecordReference | Exactly one asset, exact source locator and member, optionally with original token evidence. Several descriptors can offer representations of one byte source; changing the real product version cannot be treated as an edit to an existing observation. |
| Observation | Exactly one source record, one product descriptor and one ingestion run. Includes immutable native values, provenance and lossless standardization where supported. Geometry and scientific outputs can be added from the derived side. |
| NativeMeasurement and NativeConfidence | Zero or more source measurement occurrences, typically one native confidence object. Native retrieval support can be shared by multiple measurement occurrences. |
| GeometryRecord | Zero or more support representations per observation. Approximate and reconstructed geometries carry the derivation run. An optional native pointer can only reference native corners belonging to that observation. No mutable “best footprint” field. |
| QCResult | Zero or more rule evaluations per observation and run. A warning or failure governs declared downstream eligibility. It never erases native evidence. |
| AssociationConfig and ProcessingRun | Many runs may use the same versioned config and scientific recipe. Each attempt has its own ID and status history. QC, geometry and association runs can refer to prior immutable outputs through manifests. |
| CandidateAssociation | Exactly one MODIS endpoint, one VIIRS endpoint, one association run and its configuration. Arbitrary degree at each endpoint. Two observations with several possible links remain several links. |
| AssociationDisposition | Exactly one observation in a named association attempt. Distinguishes a complete eligible search with zero accepted edges from a rejected pair or missing inputs. |
| IdentityAssessment | Cross-source equivalence evidence between two distinct observations. It neither deletes records nor adds a scientific association edge. |

Raw asset, locator, descriptor and observation values are immutable once published. Unchanged re-ingestion returns existing source-backed identities. An alternative normalization of existing bytes needs a separately versioned immutable projection in processing evidence; it must never silently patch an observation. In this draft, conflicting payloads for an existing published observation ID are quarantined pending a projection-revision contract. New verified metadata can be linked externally. Derived rows are based on specific observations, exact method/config versions and a specific run. JSON Schema checks record shape; relationship cardinality, uniqueness, compatibility, identity recomputation, referential integrity and immutability are validator obligations outside JSON Schema.

## Identity and deduplication

Version 1 uses lowercase SHA-256 hex. For hash-derived IDs other than assets, compute SHA-256 over UTF-8 RFC 8785 canonical JSON of the array `[prefix, "1", ...arguments]` and prepend `prefix:`. Do not normalize or case-fold source strings. Reject duplicate JSON keys, non-finite numbers and invalid Unicode. Keep integer indices within the interoperable safe range. Preserve original numeric tokens as strings or byte references where canonical JSON's numeric range or precision is insufficient. Arrays preserve order unless normalized below. Hash the fully materialized configuration with no implicit defaults. Canonical bytes exclude presentation state.

| Prefix | Hash arguments in order |
|---|---|
| asset | Exception to JSON: hash exact source bytes as stored, before decoding/decompression. A decompressed byte stream is a different asset linked by lineage. An exact byte match establishes content identity only. Store origin as part of the provenance context. |
| product | data_origin, source_namespace, instrument, platform, product_code, processing_level, collection, processing_version, processing_mode. Retain null/UNKNOWN as specified. |
| descriptor | Complete descriptor object without descriptor_id. |
| record | asset_id, locator object, member_key. Native pixel locator includes the actual granule, array path and indices. CSV locator uses a documented logical ordinal and dialect. |
| obs | product_version_id, record_id. Never hash position, display time, FRP or native confidence as a deduplication key. |
| measurement | observation_id, source_key. Shared retrieval lineage is recorded separately. |
| geometry | Complete geometry object without geometry_id. |
| qc | run_id, observation_id, rule_id, rule_version, purpose or null. |
| config | Complete config object without config_id. Sort set-valued descriptor IDs and allowed geometry qualities lexicographically. Sort confidence filters by canonical object bytes and sort each categorical set lexicographically. Reject duplicate or conflicting filters for a descriptor and scheme. |
| recipe | One object containing schema_version, data_origin, purpose, config_id, manifest, inputs, algorithm_versions, source_commit, dependency_versions, and random_seeds and execution_parameters if present. Inputs represent the actual evaluation order. Artifact digests and tool versions contribute to identity. |
| edge | run_id, config_id, modis_observation_id, viirs_observation_id. |
| disposition | run_id, observation_id. |

Sort categorical value sets lexicographically by the numeric Unicode code
point of each successive scalar value. If one string is a prefix of another,
put the shorter string first. Reject duplicate values and invalid Unicode
before hashing. Preserve distinct encodings and apply no Unicode
normalization, locale-sensitive collation, case folding or accent removal.
This comparator governs categorical array elements only. Sort confidence
filter objects by their RFC 8785 canonical bytes, and retain RFC 8785
object-property ordering.

Processing attempts use UUIDv4 prefixed by `run:`. Failed attempts and retries get separate IDs. An identical recipe can be replayed by a second attempt without overwriting either run. Missing commit or environment evidence means the recipe cannot establish bitwise replay; retain the limitation. Output digests refer to explicit bytes, not a reserialized object unless the serialization is specified.

Exact asset bytes, same locator and same product interpretation give one stable observation ID even when file paths or retrieval times differ. Overlapping FIRMS requests may yield different files, row order or windows without stable provider IDs. Retain both source-backed observations. A native granule + array + pixel locator may support a separately documented equivalence assessment if the version, stream and coordinates of the array address are independently verified. Ordering `IdentityAssessment` endpoints lexicographically makes the pair unambiguous. Require source evidence before marking equivalence. Standard, NRT, RT and URT are distinct; no fallback or cross-collection merge. When a provider key is ambiguous or a locator collides with conflicting data, quarantine and record the conflict. Preserve raw bytes either way.

## UTC and precision

Acquisition time refers to observation support. Publication is the provider's release, retrieval is receipt of bytes, availability is earliest documented availability of that observation, and ingestion is local publication of its immutable projection. None is substituted for acquisition, and missing availability cannot be inferred from retrieval. Preserve original date/time tokens, timezone convention, parsing rule and any time-support interval. P0 representatives use UTC `Z` with Gregorian calendar validation. Missing, unsupported leap-second tokens, ambiguous time zones or parse failures retain original tokens and reasons.

For minute labels such as `00:00`, use `00:00:00Z` with `precision=MINUTE`; seconds are a serialization anchor. A minute quantization interval is half-open when the source justifies that convention. It is not an exposure-duration estimate. A physical acquisition interval or granule support has a distinct basis. Require start < end and a compatible representative where present. Do not silently treat a granule start as exact pixel acquisition. Reported-time baseline compares minute-or-finer supported representatives inclusively. Unknown, day-only, unresolved granule/pixel time or incompatible accuracy policy abstains. Interval-aware thresholding is a separately versioned method. A comparison near a gate is sensitive to anchor choice and native quantization; report this, rather than claiming second-level precision.

## Missing values and source evidence

Required keys can be nullable. Keep a small `missing_reasons` map keyed by JSON Pointer relative to the containing record, e.g. `/acquisition/utc` or `/value` on a measurement. A required null needs a reason. An optional omitted key carries no assertion by default; include a reason when known or scientifically important, such as an unavailable footprint metric in a geometry comparison. Point a reason to the unavailable field itself, not to every child of an unavailable object. For required enums with a sentinel, document the reason where absence drives eligibility. Missing maps cannot contradict populated values. `UNKNOWN` means evidence is inconclusive, `NOT_PROVIDED` means the source did not supply a value, `NOT_APPLICABLE` means the concept does not apply, `INVALID` means the source or parsed value cannot be used, `NOT_EVALUATED` means the check did not run, `UNSUPPORTED_PRODUCT` means the product has no supported capability for this field, and `PROCESSING_FAILURE` means an attempted derivation failed.

An empty string in `raw_value` can preserve a real empty token. A decoded null stands for unavailable data. Zero FRP, zero coordinate and zero overlap can all be legitimate. An empty measurement array asserts only that no measurements were decoded into that collection. Native FRP keeps source value, native unit, scaling evidence and support; no artificial conversion or zero-fill. Native BT is band-specific. An unevaluated retrieval can retain its exact raw token without a decoded numeric value. A categorical confidence stays categorical. A decoded numeric confidence value keeps the native scheme and needs field documentation before filtering. QA flags and bit fields keep string tokens with source documentation so large integer bit fields do not round through JSON.

## Geometry and units

Store original coordinate tokens and CRS evidence separately. Exchange points and polygon vertices use `OGC:CRS84`, longitude then latitude in degrees. Standardize point longitude into [-180,180) and validate latitude in [-90,90]. Geometry transformation methods and versions go in provenance. A point represents reported sensor position and is neither a flame coordinate nor an area. Preserve coordinate precision separately from positional uncertainty. Unknown uncertainty remains unavailable. Dimensions expressed in metres require verified source unit conversion.

GeoJSON geometry uses closed rings, simple valid shells and holes, consistent winding (counterclockwise exterior, clockwise holes), and finite coordinates. Footprints crossing the date line should use split MultiPolygon parts with appropriate ±180° seam vertices; do not apply point normalization blindly to strip seam vertices out of a split footprint. Validate topology after normalization and use a domain-appropriate geometry for polar cases. Null geometry with explicit MISSING or INVALID preserves unavailable support. Centre-only, approximate unoriented, approximate oriented, swath-reconstructed and native-corner support are distinct. Approximate rectangles cannot be promoted to exact swath measurements from scan/track alone. Coverage or burned area conclusions remain separate.

Physical area uses square metres under a declared equal-area or geodesic convention. Centroid and minimum polygon-set distances use metres and a declared distance method. Intersection/union and both directional overlap denominators use the same measurement basis. Empty/degenerate denominators produce null; valid zero overlap is zero. Minimum polygon separation is zero for intersecting or touching polygons, including containment. A valid exchange polygon is not proof of native geometric accuracy.

## Scientific processing

The Haversine baseline has explicit 2,000 m and 1,800 s defaults for the experimental preset, inclusive gates and a named spherical radius. The synthetic example uses 6,371,000 m as an explicit provisional convention (SKH §7.2.3). The draft requires scope approval for that convention. Method/version and timestamps travel with the evidence. A declared QC rule can restrict eligibility, preserving low-confidence observations and explicit reasons. Null distance with missing geometry is not a rejection for distance.

The footprint method has a geometry-first search. Use positive-area intersection or a declared separation bound, with an envelope/index complete for the chosen geometry domain and bound. A fixed centroid cutoff is outside this parameter branch. Overlap thresholds screen an eligible geometry pair with three distinguishable denominators. AND-combine supplied overlap conditions. A separation branch with zero minimum overlap can represent touch or nearby disjoint support. Require compatible footprints and CRS evidence. The optional uncertainty policy reports uncertainty or makes evidenced positional uncertainty a prerequisite. Do not infer an uncertainty distribution or calibrated probability. Product filters target immutable descriptors. Native confidence rules apply only to named schemes and validated encodings. Unknown confidence abstains under a required filter. Display selection does not change a scientific config hash.

Keep every eligible pair. Persist meaningful rejected or insufficient pairs with reasons, without requiring an exhaustive rejected cross-product. UNMATCHED requires a completed, evaluable search. NOT_EVALUATED distinguishes unsupported inputs or incomplete search. Caution around time/geometry/FRP eligibility can yield ambiguous evidence. Do not use candidate edges or their connected components to establish fire identity. Published run outputs must identify which search universe, methods and artifacts were evaluated. Use coherent timestamps and keep unpublished partial outputs apart.

## Extension boundaries

| Later model | Required boundary |
|---|---|
| ObservationOpportunity | Separate sensor/overpass and AOI or cell support, with masks, coverage and QA references. Distinguish FIRE_DETECTED, VALID_NON_DETECTION, CLOUD_OBSCURED, OUTSIDE_SWATH, INVALID_OBSERVATION and UNKNOWN. Detection-only records cannot establish swath coverage or valid non-detection. |
| MeasurementResult | Derived FRP comparison/operator record referencing measurement occurrences, shared support, specific operator/version and time/geometry applicability. FRE is a separate time integral with MJ and sampling assumptions. |
| GridCell and AggregationResult | Explicit grid definition, CRS, resolution, indexing, sensor/overpass/time grouping, input IDs and conservation residual. Never derive physical fire counts from raw hotspot counts. |
| IndependentEvidence | Versioned source/asset, reference scope and independence limitations. Match QA, time and spatial support before comparison. |
| EventCandidate | Separate hypothesis with evidence and uncertainty. Depends on explicitly approved event inference and validation. |
| Calibrated probability | P0 permits only null. A later explicit revision must carry hypothesis definition, calibration and model versions, independent calibration/test provenance, validity domain and abstention. Native confidence remains separate. |

## Versioning and modeling

Use draft 2020-12 JSON Schema as the machine-readable authority under contracts/. It supports explicit unions, examples and language-independent tooling. Python stdlib dataclasses may later hold immutable scientific models and invariants but do not perform validation automatically. Typed dictionaries are useful for type-checked intermediate dictionaries but do not validate at runtime. Pydantic can later validate application payloads if approved, with explicit adapters rather than a separately authored authority. Persistence adapters own indexing and migration; transport contracts in Task 007 own paging, wire protocols and errors. No format or transport choice implies a database schema.

Version exact P0 drafts as 0.x. Bump the schema version for changed exchange structure and use explicit migrations so strict consumers can elect to support both. Identity recipes are independently versioned. Changes to preimages, units, precision or byte semantics require a new recipe and explicit lineage; no silent rehash or reinterpretation. Record validation/evidence revisions separately from algorithm, decoder, product and dependency versions. A scientific method is proposed or experimental until validation supports its stated domain.

## Verification and counting policy for draft 0.1.0

Structural validation and scientific admission are separate checks. A standard validator with the UTC date-time format enabled can validate object shape and calendar dates. A schema-valid pair or observation can still be scientifically ineligible. For example, the shared two-coordinate shape permits longitude +180 for a GeoJSON seam vertex. An observation's standardized point requires longitude strictly below +180. The companion verifier enforces that existing rule. It also checks platform/instrument pairings, source records, typed endpoints, minute anchors and ordered intervals. Native granule dates and quantization rules need collection-specific evidence. The presence of a minute label alone cannot supply an acquisition interval.

For later aggregation, declare the unit counted and the eligible input population in the manifest. Within that scope count distinct observation IDs for source-backed observation counts. Count edges only for an edge statistic. Where multiple records share a verified retrieval support key, attribute a native measurement once per sensor, acquisition support and retrieval lineage. For verified equivalent observations retain each source record and record the chosen representative and evidence in derived outputs. Keep uncertain cross-file equivalences as unresolved groups, report their size and sensitivity to duplicates, and withhold a unique physical or fused FRP total where support cannot be resolved. Repeated queries and graph degree must never silently inflate a measurement total.

Draft and identity versions remain 0.1.0 and 1 respectively. Task 006B supplies a previously unresolved synthetic evidence note in the fixture sidecar. Existing source bytes, record projections, contract fields and IDs require no migration. The stricter checks exercise existing scientific semantics. Their inputs must use strict JSON and finite numbers. Verification rejects unsafe integer-form tokens before a parser can round them. The vectors exercise a subset of interoperable RFC 8785 inputs; they do not establish a policy for preserving arbitrary-precision decimals. Use lexical tokens for source quantities requiring lossless precision. For categorical sets in configurations, apply the identity version 1 comparator in [Identity and deduplication](#identity-and-deduplication).
