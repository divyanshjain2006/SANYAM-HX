# BE-01 and UX-02 contract extension proposal

**Proposed for integration-owner review.** This proposal applies no changes to
OpenAPI, the scientific schema or the frontend. It is based on the UX-02
integration requirements and the accepted v1 operations at the BE-01 baseline
`1dbd400d108d2a466801cbd27a11e329873239ad`. Accepted main
`a17fd148ec7e8ffa982ce6e0b3e98d49acc36ab6` was inspected through the existing
remote-tracking ref. BE-01 remains based on the earlier approved revision.

## Interfaces and scientific gates

| UX-02 need | BE-01 support and proposed public interface |
| --- | --- |
| General run catalog and recent activity | Attempts, event timestamps and run detail persist. Add `GET /api/v1/runs` alongside the existing POST. Accept optional dataset, status and submitted UTC bounds plus limit/cursor. Return `items` with run ID, dataset revision, origin, method/version and lifecycle timestamps, and `next_cursor`. Order by creation UTC descending then run ID. Define recent activity as newly submitted attempts in a stated UTC window, with all counts scoped to authorized records. |
| Dataset qualification and discovery | Existing dataset discovery remains. BE-01 records immutable qualification evidence by dataset and exact method version. Propose `GET /api/v1/datasets/{id}/qualifications` with versioned purpose/method, qualification state, descriptor IDs, schema revision and evidence references. Track A owns qualified provenance and approved sample scope. Track B owns method-specific eligibility. New real data must be separately enabled for a defined deployment and resource scope. |
| Historical scientific aggregates | No approved historical aggregates or production inputs are available. Propose read-only `GET /api/v1/aggregates` over a published aggregate revision, with an explicit dataset revision, UTC interval, approved region or grid ID, sensor and metric version. Return versioned bins with support and coverage references, values or explicit unavailability, units, uncertainty and input lineage. Publish detection counts only under their approved counting rules. FRP requires product-specific comparability and an approved temporal operator. A historical FRP query must preserve missing values and valid zeros and keep FRP distinct from FRE. |
| Observation coverage and missing data | Dataset warnings and observation provenance remain usable. Propose a separate `GET /api/v1/coverage` with dataset revision, UTC interval, region/grid, sensor and product. Return windowed support records with evidence references and the scientific states FIRE_DETECTED, VALID_NON_DETECTION, CLOUD_OBSCURED, OUTSIDE_SWATH, INVALID_OBSERVATION and UNKNOWN, where approved. Expose unavailable evidence separately from zero-valued measurements. Detection-only inputs cannot establish valid non-detection or coverage. Track A supplies qualified coverage and swath provenance. Track B owns the opportunity operator, spatial support, uncertainty rules and validation. |
| Sensitivity and comparison | Each approved configuration can become a separate durable attempt. Propose `POST /api/v1/experiments` for a scoped immutable dataset, base configuration and bounded, approved parameter grid. Validate every point with the existing core before atomically creating the experiment and its child attempt references. Return 202 and a Location; propose paged GET by experiment ID for child states and versioned summary metrics. Comparisons need declared dataset comparability, paired analysis definitions, explicit partial-page/completion state and Track B approval of metrics. A comparison of detached table totals cannot substitute for scientific paired analysis. |
| Executable scientific methods | The existing method and configuration endpoints can report execution availability when a known, installed method has a qualified dataset, while scientific maturity stays independent. An optional dataset-scoped method eligibility view can report exact method/version, required geometry, qualification decision, expected resource profile and stable reason codes. The actual run must recheck the selected dataset, method and configuration. Track B supplies the reviewed adapter and reproducibility fingerprints. Track A supplies the admitted qualified input revision. |
| Export downloads | BE-01 stores evidence and export availability metadata and retains publication artifacts internally. Propose authenticated opaque artifact IDs and a scoped `GET /api/v1/runs/{id}/artifacts/{artifact_id}` only for authorized published artifacts. Bind the identifier to attempt, dataset, format and byte digest. Return the approved media type, digest, size and a sanitized attachment filename. If later approved, a separate bounded generation request can produce artifacts and update the metadata. Never translate an artifact ref into a client-controlled filesystem path or URL. |

## Compatibility, errors and resource bounds

- Add optional capabilities and operations so existing clients can continue
  using the 16 operations and treating absent capabilities as unavailable.
  Keep the existing 202 receipt, idempotency behavior, dataset origin and
  run detail stable. Any new scientific record requires an approved versioned
  schema and explicit compatibility policy.
- Use approved Problem semantics where applicable. Return 400 for malformed
  request syntax or cursors, 404 for absent and inaccessible resources, 409
  for conflicting idempotency, disabled capabilities or unpublished results,
  410 for expired cursors, 422 for incompatible scientific choices or invalid
  scope bounds, and 503 for temporary service limits. Return a typed absence
  reason inside otherwise valid aggregate and coverage data. Use optional
  `Retry-After` only when there is a known retry condition.
- Bind every cursor to caller scope, filters, page size, comparator version
  and an immutable query snapshot or explicit snapshot cutoff. Approve caps
  for page size, UTC span, spatial area, bin count, experiment grid count,
  concurrent attempts, processing time, artifact size and retention.
  Use bounded streaming for reviewed downloadable media. Retain exact
  checksums across source, published output and download. Apply authorization
  before metadata lookup or idempotent replay and continue to mask inaccessible
  resources. Keep credentials and protected storage locations outside all
  response and error metadata.
- A public run catalog would add compound indexes for authorized scope,
  dataset, status and creation order. Experiment groups and versioned result
  schemas require separately reviewed tables and migrations. Coverage and
  aggregate APIs require Track A sample qualification and Track B methods,
  units, zero/missing semantics and validation. Contract examples, pagination
  and authorization tests, offline migration and rollback tests, and frontend
  conformance are required before enabling the new capabilities.

## Publication and algorithm integration decisions pending

BE-01 projects checksummed acquisition receipts and row dispositions
internally. Agree a versioned Track A application handoff before exposing
publication or qualification through HTTP. It needs an immutable dataset
revision reference, acquisition manifest and raw checksums, distinct
standardization exclusions, explicit partial/refused scope, and separate
scientific qualification evidence. An operator-facing publication operation
would require its own authenticated scope, idempotency key, size limits and
atomic signed receipt semantics. Frontend discovery can present partial
status and qualification without exposing raw artifact locators. Keep
upstream acquisition authority and public dataset authorization separate.

Once ALG-01 passes independent review and merges, the proposed eligibility
view can advertise the accepted version under its exact dataset and
scientific scope. Before exposing nonempty QC selections or experiment
groups, review a versioned QC evidence reference, the effective per-member
configuration and fingerprint, ordering, bounds, and incomplete group
semantics. Returned IDs, time/space thresholds, units and provenance must
remain exact. A completed run or grid member establishes publication
integrity for its admitted inputs. Scientific validity claims require
separate evidence.
