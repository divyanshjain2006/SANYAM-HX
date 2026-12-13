# BE-01 durable backend verification

**Candidate for independent backend milestone acceptance.** Branch
`feature/backend-persistence-execution` starts at the accepted merge
`1dbd400d108d2a466801cbd27a11e329873239ad`. The later accepted remote main
`a17fd148ec7e8ffa982ce6e0b3e98d49acc36ab6` was verified through the existing
remote-tracking ref. It was not merged or rebased into the candidate. This
milestone preserves the approved 16 API v1 operations and fixture semantics.

## Implemented scope

- Durable SQLite schema, atomic migration and rollback, owner-only file
  permissions, deterministic registration with immutable scientific identity
  and provenance, method-specific qualification, and scope-filtered reads.
- Frozen configuration and input recipe, durable idempotent admission, saved
  202 receipt, lifecycle events, bounded PLANNED batches, recovery via explicit
  worker entry point, operator abort, and atomic association, disposition and
  evidence publication with sanitized failures. Export metadata remains
  explicitly unavailable. Interrupted RUNNING attempts require operator
  reconciliation. A terminal attempt cannot be re-executed or changed.
- The standard loopback CLI can serve an optional private SQLite database.
  Fixture reads and the unchanged frontend remain compatible. A registered
  synthetic dataset is discoverable through the existing v1 operations.
  The default launcher has no approved numerical adapter and continues to
  reject new submissions with `409 CAPABILITY_UNAVAILABLE`. Test adapters
  replay labeled fixture outcomes solely to exercise the execution boundary.
- The Track A and Track B handoffs identify required admitted inputs,
  qualification evidence, method version, source and dependency fingerprints,
  and result graph responsibilities. The UX-02 gaps are evaluated in the
  consolidated interface proposal. No public operations were added.
  [Architecture decision](../../docs/decisions/0005-be01-durable-execution.md) ·
  [Contract extension proposal](../../docs/architecture/be01-contract-extension-proposal.md)

## Focused evidence

The test suite exercises concurrent duplicate admission, persistence across
reopen, idempotency conflicts and replay after method withdrawal, adapter
availability, dataset and observation discovery, and safe disabled and
unsupported cases. It checks foreign keys and immutable rows, transaction
and migration rollback, conflicting observation identity, worker environment
mismatch, cancellation versus a late publisher, deterministic re-execution
of a fixture adapter and partial or failed publication. A forced artifact
write failure after result insertion leaves no final rows, artifacts, summary
or COMPLETED event. The fixture run and its scientific assets remain intact.

Two actual loopback starts using the private temporary database reopened a
registered dataset, returned six explicitly synthetic observations and kept
run admission blocked with an empty queue. SQLite query plans used the
`run_state` covering index for bounded pending batches and primary-key
indexes for run-scoped results and dataset observation membership. This is
fixture-scale evidence. The catalog and result projection still materialize
scoped rows, and large-data resource use has not been benchmarked.

The scientific core verified the six approved observations and both
configuration IDs with application, HTTP and database imports blocked.
No external data was acquired and no numerical scientific result was
produced. PostgreSQL runtime behavior and hosted verification remain
unverified. The database is for local trusted operators. Public execution,
coverage, historical aggregates, downloadable artifacts and sensitivity
groups require the scientific and contract gates in the proposal.

## Cross-track integration gates

**Track A dataset publication.** The candidate uses the Track A architecture
and receipt-accounting handoff as a read-only reference. With labeled
synthetic fixtures, it checked idempotent publication and replay, membership
cardinality after reopen, atomic rollback on a forced publication insert
error, matching raw evidence references, explicit partial evidence and
qualification refusal, failure of a refused acquisition, and rejection of
an excluded input presented as an observation. A complete response can be
registered before any qualification. Only a separate, bound method decision
enables admission. The next gate is independently accepted Track A
acquisition evidence, an agreed versioned cross-track projection, admitted
standardization output and explicit sample/method qualification.

**Track B scientific execution.** The ALG-01 handoff and mathematical model
were read from the separate algorithm worktree. Its experiment report SHA-256
was `27feaf39fcc0188b93c3ac34ad40856b8de94a4b531cbd07fe4d4da5a0c5f543`.
A synthetic detached-result double exercised the callback bridge, original
record order, canonical provenance artifact and atomic output publication.
The application maintains separate dataset revision, algorithm input
fingerprint, effective configuration, run attempt and result record
identities. Track B's pending `alg-01-v1` code and measurements were not
used to run tests or numerical experiments here. The activation gate is
independent ALG-01 acceptance and merge, then adapter binding, catalogue
registration, fixture conformance and reproducibility verification against
that accepted revision. Nonempty QC selections and grouped sensitivity
execution remain separately gated.

## Final local verification

| Command | Verified result |
| --- | --- |
| `.venv/bin/python -B -m pytest -q backend/tests/integration/test_be01_execution.py` | 19 focused tests passed. |
| `bash backend/scripts/verify.sh` | 417 tests passed, including all 398 baseline tests. Coverage was 92% application, 91% scientific core and 84% verification code. Ruff lint and formatting, formal OpenAPI, 21 Python and 21 JavaScript identity vectors, and seven categorical-order vectors passed. |
| `bash frontend/scripts/verify_frontend.sh --readonly` | 72 tests passed. ESLint and the production build passed with the existing Vite size advisory. Coverage was 86.24% statements, 80.86% branches, 83.51% functions and 89.34% lines. |
| `bash backend/scripts/verify_offline.sh` | Blocked locally at exit 3 because a Docker daemon was unavailable. |

Both consolidated suites ran with OS network access denied and read-only
source controls. Application coverage was 94% at the accepted 010B baseline
and is 92% across the expanded application. All baseline tests remain
intact. The candidate contains nine added and four modified paths. Policy
and whitespace checks passed for all 13 paths, and the 175 protected tracked
paths matched the accepted baseline byte for byte. The actual index
remains empty. No candidate commit or hosted run was created.
