# INT-01 synthetic execution binding

**Status** Owner approved the two interfaces. The revised implementation awaits independent acceptance.

## Decision

Use an explicit `SyntheticVerification` composition to register and qualify local
synthetic revisions and expose the accepted `alg-01-v1` baseline through the v1
application and its existing execution worker. The normal application factory
and launcher do not install the numerical binding. The algorithm remains an
experimental spherical centroid and reported-time comparator. Its kernel and
the shared scientific and API schemas remain unchanged.

## Attempt evidence and transactions

Admission writes a content-addressed input pin through the existing immutable
run-artifact table in the same transaction as its run, lifecycle event and
idempotency receipt. The pin identifies the normalized dataset revision and
its accepted method fingerprint and encoding. It also records an explicit
canonical QC selection. This can be empty. Selected IDs must belong to admitted
FAIL QC records. The trusted local composition sets this selection and HTTP
requests cannot supply it. Selection participates in idempotent replay.
An existing attempt uses its own stored selection across process restart.

The revision receipt covers scientific graph membership and every immutable
locator and byte digest. Reconstruction loads the exact normalized bundle and
verifies the attempt's manifest, revision, qualification and input pin. The
input pin remains separate from scientific bundle artifacts consumed by the
engine. The worker validates the identity-v1 effective configuration, verifies
the pinned method input and invokes the accepted scientific engine with the
complete admitted observation universe. The digest represents the method's
input projection. The broader revision still covers exact source evidence.

Completion reloads these inputs inside the BE-01 transaction and independently
checks the pinned fingerprint using the same accepted core preparation logic.
The canonical result comes from the validated detached method envelope. The
store commits published records, output facts, result hashes and terminal state
together. An interrupted worker leaves a RUNNING attempt with its input pin
and no partial result. Use the existing explicit abort and fresh-attempt
reconciliation. Historical BE-01 attempts without a scientific input pin keep
their legacy path. No schema migration is needed.

## Interface and bounds

The trusted adapter calls the supported accessor from the same scientific-core
namespace that supplies its bundle and configuration types.

```python
def prepare_input_fingerprint(
    bundle: ScientificBundle,
    config: Record,
    *,
    qc_exclusion_ids: Iterable[str] = (),
) -> tuple[str, str]: ...
```

`backend.scientific_core.matching.baseline.prepare_input_fingerprint` returns
the encoding identifier and SHA-256, in that order, from the accepted
`_prepare` implementation. The registry binds this accessor and
`run_baseline` for the exact method version. Verification repeats preparation
inside the completion transaction. Pair search runs outside the transaction.
Reconstruction and verification costs require review before larger studies.

Use a private disposable SQLite path and a local trusted process that
constructs `backend.app.services.int01.SyntheticVerification`. Supply only
approved synthetic bundles. Use its `application()` for loopback ASGI and its
`worker.execute(run_id)` to explicitly run an admitted attempt. The existing
launcher remains unchanged. Eligibility uses the existing capability,
method discovery and dataset/configuration admissibility responses. This
scope uses local synthetic inputs. Genuine-data execution requires its
own approval and binding.

## Execution origin and identity

New trusted run recipes use the owner-approved
`$.run.execution_parameters.execution_origin_v1` scalar. The admitted
`alg-01-v1` registry binds `ALG01_COMPUTED`. The synthetic fixture
publication profile uses `FIXTURE_SIMULATION`. Admission derives this value
server-side. Public requests cannot set it. Data origin is a separate field.

An origin in a PLANNED, RUNNING, FAILED or ABORTED RunView describes the bound
execution mode. The computed label requires COMPLETED, the exact accepted
method and verified publication profile, and matching scientific result,
method provenance and output manifest references from the completed run.
Missing values are unknown. Unknown and contradictory marked durable recipes
fail closed at read and publication. Existing static fixtures and stored
unmarked recipes retain their existing representation on read and replay.

| Identity or artifact | Marker participation |
| --- | --- |
| Run recipe identity-v1 | Included through the existing hash of execution parameters. |
| Admission request digest and acceptance receipt | Outside both. Replay returns the original attempt and preserved recipe. |
| Configuration, dataset revision, input pin and method fingerprint | Outside their accepted canonical payloads. |
| Attempt ID, association and disposition IDs | Outside allocation and existing identity payloads. |
| Canonical scientific result and provenance | Outside both envelopes and their SHA-256 values. |
| Output manifest and evidence references | No extra scientific artifact. These continue to bind the committed result hashes. |
| Serialized RunView bytes | Included in marked records. |

## Acceptance

Verify frozen scientific fixture endpoints, complete dispositions, all
sixteen sensitivity settings and exact canonical result hashes. Repeat the
SQL rollback, process interruption, pinned QC, idempotency, fresh-process
reconstruction and source-integrity probes. Replay the frontend's existing
verification plan after the local deployment and execution-origin semantics
receive separate approval.

## Completed scientific readback

Public RunView, evidence, association, disposition and export metadata reads
verify completed ALG-01 publications from a single SQLite read transaction.
The store resolves each run-scoped output and checks SHA-256 against its stored
bytes. It checks the canonical result against the admitted recipe and input pin,
then derives the expected artifact manifest, projections and summary using the
completion validator. The same read snapshot supplies the verified rows.
Evidence cursors retain their pagination snapshot and recheck current publication
integrity on each request.

Missing or inconsistent evidence yields the existing v1 HTTP 500
`INTERNAL_ERROR` response. Historical lifecycle and execution origin remain
stored. Readback checks the persisted publication and input pin without running
the association algorithm. Static fixtures and simulated output follow their
existing read paths.

Readback compares decoded scientific metadata and projections using their
RFC 8785 bytes. Object member order and equivalent JSON number encodings
retain their identity. Booleans, numbers, strings, null and an absent field
remain distinct. Stored projection rows are ordered by record identity for
comparison. Array members within records retain their contract order.
