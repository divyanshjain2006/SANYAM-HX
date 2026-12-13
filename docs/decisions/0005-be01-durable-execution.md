# ADR-0005 · BE-01 local durable experiment orchestration

**Status** · Proposed for independent milestone review.

## Decision

Extend the existing FastAPI application and read repository with an opt-in,
standard-library SQLite store. ADR-0004 identifies SQLite for initial durable
admission. The accepted baseline has no SQLAlchemy dependency, existing
physical database schema or executable numerical method. The store keeps
parameterized SQL and transaction management behind the application boundary.
PostgreSQL would require an adapter, migrations and concurrency tests against
that engine. SQLAlchemy can be reconsidered when a second engine is required.

The forward-only migration lives in the already archived application tree.
It uses a SQLite application identifier and schema version, applies DDL in a
single transaction, and refuses unrelated or newer databases. New database
files use owner-only permissions. Keep the database in a private operator
directory outside the source tree. No database contents belong in Git.

## State and integrity

- Registration takes an admitted scientific bundle and a contract-valid
  dataset detail. It resolves only supplied opaque artifact references,
  verifies manifest and source bytes, and binds exact graph membership and
  artifact digests in an immutable revision receipt. Native scientific record
  IDs come from the accepted core. The normalized observation identity and
  membership tables have foreign keys and immutable rows. Product metadata,
  source records, ingestion runs, acquisition references and QC remain in the
  admitted graph. Dataset qualification is an append-only decision per
  dataset revision and method version, linked to evidence in that revision.
- Run admission uses the same configuration and dataset rules as API review.
  An installed method and qualification are both needed for a new attempt.
  Admission serializes the local database write and puts PLANNED status,
  the original receipt, scoped idempotency binding, and initial evidence and
  export metadata in one transaction. Equivalent canonical configurations
  share a digest for the same request. Different labels, configurations or
  datasets conflict under an existing key. The original receipt can replay
  after completion or adapter withdrawal. Attempts and bindings have no
  deletion path, so a key cannot start another run through record removal.
- The worker claims PLANNED with a compare-and-set change to RUNNING. It
  verifies pinned revision and method metadata and provides descriptor-scoped
  observation IDs in deterministic order. The adapter owns scientific
  eligibility, calculation and scientific reasons. Every observation in
  the admitted dataset requires a disposition, including observations that
  the adapter did not evaluate. The accepted scientific core validates the
  result graph. The completion transaction reloads the pinned attempt and
  dataset and derives the indexed rows, canonical scientific result,
  individual artifact bytes, checksums, evidence and summary from that one
  result. It commits them with the COMPLETED state. A failed publication
  rolls back before a sanitized FAILED state is written. A concurrent abort
  prevents late publication. Cancellation affects persistence and leaves
  in-flight adapter computation to finish if the adapter cannot stop.
- A restarted worker can enumerate bounded PLANNED batches and claim them.
  RUNNING records from interrupted work require the operator to confirm the
  prior worker is gone and explicitly abort, then submit a new attempt with
  a fresh key. Automatic re-execution, leases and multi-tenant credentials
  are outside this local milestone.

### Operator reconciliation

1. Confirm the original worker process is gone and check the attempt by ID
   through the run detail operation or the local store. An interrupted
   transaction leaves the previously committed state and data visible.
2. For an interrupted RUNNING attempt, use the trusted local worker's
   `Execution.abort(run_id)`. Recheck the resulting terminal status and
   retain the original attempt as evidence. If another actor already
   finalized it, read the winning state.
3. Submit a separately reviewed attempt with a fresh idempotency key when
   execution should be repeated. The previous key replays its original
   admission receipt. The default launcher has no worker or scheduler.

## Runtime and handoff

The accepted loopback launcher remains `.venv/bin/python -B -m backend.app`.
Add `--database /absolute/private/study.sqlite3` for durable reads and migrations.
The default composition includes no numerical adapter. A trusted composition
can use `create_app(store=store, methods=[...])` and an `Execution` worker with
the same registered methods and store. No background scheduler starts from
the default launcher. A replay always returns the persisted PLANNED
acceptance snapshot. GET by run ID reads current state.

Track A should supply the admitted observation graph, an API dataset detail
with an immutable revision ID, a content-verified manifest and the exact
credential-free artifact bytes referenced by the graph. Register qualification
only after the Track A evidence and intended method have been reviewed.
Real records and qualification can be registered separately from synthetic
records. The loopback HTTP deployment exposes only synthetic records, and
does not ingest or serve real observations.

Track B should supply one reviewed adapter per known method/version and the
exact source revision and dependency fingerprint. It receives a
`ScientificBundle`, validated configuration record, attempt ID and sorted
selected observation IDs. It returns core-shaped association candidates and
observation dispositions. Threshold studies and comparisons can use separate
attempts with distinct validated configurations and pinned inputs. Opportunity,
FRP, aggregation and uncertainty outputs need their own accepted scientific
records and publication rules. This milestone contains no new mathematics.

## Public contract follow-up

The approved 16 operations remain authoritative. The companion proposal
assesses the UX-02 integration gaps and records proposed interfaces for
integration-owner review. [Contract extension proposal](../architecture/be01-contract-extension-proposal.md)

## Limits

This design targets bounded, trusted local studies. API pages retain the
accepted cap of 200 items. The catalogue projection and schema validation
materialize scoped rows and bundle artifacts in memory. Pending batches and
run-scoped SQL reads use indexes, but large scientific result sets need
database keyset pagination and bounded or external artifact storage before
production. No server-scale throughput, PostgreSQL runtime equivalence or
external export delivery is established.

## Acquisition publication gate

Track A retains ownership of request execution, immutable raw evidence and
the acquisition manifest. The application accepts a trusted local
`AcquisitionPublication` reference to the Track A handoff with a SHA-256,
the required slots from the separately trusted acquisition plan, and any
subsequent standardization exclusions keyed by asset and logical row.
It uses the 011B1 control and area roles, request and response metadata,
per-platform/day scope, and logical row partition. Each required slot
must have one matching receipt. Success requires an admitted response
and verified raw bytes, including header-only area results and assets
absent from the standardized graph. The application reconciles request
totals, platform and day evidence, accepted/excluded/quarantined rows,
and admitted observation membership before accepting complete or partial
scope. It retains the original manifest and checksummed control and area
bytes. Track A remains responsible for authorized request execution,
validated CSV parsing, and a credential-free handoff.

Dataset creation, membership, evidence references and the immutable
publication receipt commit together. Identical replay returns the same
revision reference and does not add members. A refused or failed acquisition
cannot publish. A structurally valid partial handoff can preserve usable
observations and exclusions, and shows an explicit partial-evidence warning.
It cannot receive a method qualification. Full response scope is also
insufficient for qualification. An explicit trusted decision artifact must
name the same dataset revision ID, acquisition manifest digest, data origin
and exact algorithm/version. Qualification is never inferred from the status
of a scientific run. Existing synthetic fixtures can use the standalone
registration path. Genuine input requires acquisition provenance, and the
loopback API currently keeps it out of the synthetic discovery scope.

Acquisition receipts written before the versioned `be01-acquisition-v1`
projection remain readable. Their qualifications are ineligible for new
execution. Revalidate the original evidence under the new projection and
register a new immutable revision ID before qualifying again. The known-run
view and prior idempotency receipts retain their historical state.

Before accepting genuine Track A publications, independently verify the
acquisition mechanism and agree a versioned shared manifest handoff for
stable scoped references, provenance and exclusion vocabulary. Independently
review standardization and sample qualification evidence. Treat counts of
returned, quarantined or excluded rows as receipt accounting. Scientific
coverage remains independently unknown until qualified opportunity evidence
exists.

## ALG-01 adapter gate

The internal `ScientificCoreAdapter` accepts an injected callable with the
reviewed-shape `bundle, config, run_id, qc_exclusion_ids` interface. It passes
the entire immutable dataset so Track B can give one disposition for every
input, including rows outside eligibility. It preserves the detached
association and disposition identities, and publishes Track B's canonical
input-record fingerprint and encoding, source asset hashes, configuration
and attempt provenance as a checksummed artifact in the output manifest.
The application's dataset revision fingerprint and the method's record
fingerprint use different preimages. The worker composition supplies a
trusted verifier for the method's declared input encoding and fingerprint.
The verifier receives the admitted immutable graph and effective
configuration. The publisher checks the full unique set of observation
source assets, exact attempt and origin, and canonical effective
configuration. A detached method with no verifier is unavailable for
discovery and admission. An explicit synthetic fixture adapter can still
exercise the lifecycle without claiming method provenance.

The canonical whole-result artifact uses RFC 8785 bytes over provenance,
edges ordered by MODIS and VIIRS observation IDs, and dispositions ordered
by observation ID. Its SHA-256 is included in the output manifest, along
with the separate record and provenance artifact hashes. HTTP result pages
retain their own v1 ID order. The attempt's run view links this manifest to
the pinned configuration, method, input and dataset revision.

The Track B candidate reports `HAVERSINE_BASELINE` at `alg-01-v1`, inclusive
spatial and UTC time gates, a spherical radius supplied in the configuration,
and a 16-point distance-major sensitivity grid. No scientific code is
imported from the review worktree. After independent acceptance and merge,
register the exact accepted version in the backend method catalogue, inject
the accepted callable, and verify byte-for-byte provenance and result replay
against that merged revision. Check the versioned eligibility policy,
near-threshold behavior, qualified input scope and runtime dependency
fingerprint in that integration. This bridge supplies an empty explicit QC
exclusion selection. A nonempty policy needs a pinned input artifact and
eligible QC scope approval before use. Sensitivity groups need their own
public contract and orchestration. A future group should persist each
effective configuration and distinct attempt ID before execution, preserve
the approved method ordering, and report partial or failed members without
claiming the group completed.


## Cursor snapshots

Catalog and run evidence pages capture their original ordered view until the
configured cursor TTL or bounded snapshot retention expires. The local process
retains up to 32 snapshots. Cursor authentication binds the operation,
query scope, page size, comparator, snapshot identifier and last key. A valid
cursor with an evicted or expired snapshot returns 410. A malformed, tampered
or incompatible cursor returns 400. Signing keys remain process scoped, so
restarting the launcher invalidates cursors issued by the previous process.
