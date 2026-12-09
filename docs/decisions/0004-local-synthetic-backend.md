# ADR-0004 · Local synthetic application backend

**Status** · Proposed, implemented for Task 010B review.

## Question

How should the modular monolith expose approved synthetic records over HTTP
while preserving scientific-core independence, immutable provenance and the
run admission contract?

## Proposed approach

Use FastAPI and Uvicorn for the loopback HTTP boundary. Resolve the authoritative
contract locally and reuse the scientific core for strict parsing, UTC
interpretation, bundle integrity, configuration identity, product pairing
and footprint eligibility checks. Read the checked-in, content-verified
synthetic fixture through a repository interface. Present the approved
completed fixture as an existing read-only run. Keep numerical execution
disabled for both methods.

## Alternatives and trade-offs

- **File-backed immutable fixture repository** is sufficient for bounded
  fixture discovery and evidence reads. It adds no write paths or schema
  migrations. It has finite deployment scope and no query or concurrency
  claims beyond these fixtures.
- **Standard-library SQLite** is a candidate when the application first
  owns mutable admissions or imports. A transaction can bind a caller
  and route key to its request digest and original receipt alongside the
  attempt record. Explicit SQL and portable service contracts keep the
  boundary small. SQLite write concurrency and migrations need evidence.
- **SQLAlchemy Core** could help share query and migration infrastructure
  between SQLite and PostgreSQL when both are needed. The current task has
  no mutable state or dialect portability work to justify the dependency.

No transactions are needed to reject a submission. A later admission
implementation needs one commit boundary for the plan, digest, scoped
idempotency key and original receipt, plus atomic terminal publication.
Review replay authorization, concurrency, restart and tombstone behavior
before returning 202. A future PostgreSQL adapter may implement the same
read boundary and a separately reviewed transactional write boundary.

## Owner-approved health response amendment

During independent review, malformed and oversized health requests returned
400 and 413 before liveness dispatch. The original health operation only
listed 200 and 503, so strict clients reported a contract violation even
when the response matched the shared Problem schema. Task 010BF was
authorized to add references to the existing Problem400 and Problem413
responses under `getHealth` only. Clean liveness, 503, the API version and
the size limits retain their existing behavior. Strict clients must load
the amended OpenAPI document to recognize both error statuses. Tracking
parameters are subject to the same rejection as other unknown parameters.

## HTTP admission order

The outer HTTP intake validates the single, approved loopback Host header
first, then applies the 8 KiB ceiling to the original request-target byte
count. Uvicorn's ASGI conversion drops a bare `?`. The supported launcher
selects a narrow h11 protocol adapter through Uvicorn's protocol-class option.
The adapter reads `h11.Request.target` at the existing parser boundary and
supplies the count to the intake as an ASGI extension. The locked versions
and raw HTTP/1.1 regression tests cover this integration. This happens
before Starlette can handle CORS preflight or route the
request. Intake rejections carry a sanitized Problem and a generated request
ID. After admission, the existing CORS allowlist controls preflight and
cross-origin response visibility. Matched routes validate parameters and
the existing 64 KiB body ceiling before dispatch. This ordering makes an
invalid Host take precedence over an oversized target, and an oversized
target take precedence over an unmatched route or a preflight response.

## Evidence and limits

The scientific bundle and Task 007 API exchanges are the source of fixture
identities and values. Method maturity and observational limitations remain
as recorded in the [scientific decision register](scientific_decision_register.md).
The fixture defaults of 2,000 m, 1,800 s and 6,371,000 m are metadata carried
through existing configuration validation. The task does not establish
operational thresholds, numerical correctness, product qualification or
physical fire accuracy. The [application evidence](../../evidence/test_reports/task-010b-application-backend.md)
records local tests and the independent review scope.
