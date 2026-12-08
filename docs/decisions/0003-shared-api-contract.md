# ADR-0003 — Shared scientific application API

**Status** Accepted for initial development.

## Question and proposal

How can the frontend, application services and scientific core develop independently while preserving scientific definitions? Use OpenAPI 3.1 with direct Draft 2020-12 references into the independently versioned scientific contract. Keep core semantic validators framework-free. Use scoped cursor reads over pinned snapshots and asynchronous attempts for accepted submissions.

## Alternatives and trade-offs

A framework-generated contract could couple the interface to one implementation. Copying DTO fields would simplify standalone tooling at the cost of divergence. Prefer checked aliases and generate bundles only where a tool requires one. Offset pagination is simple but gives weaker guarantees on mutable collections and can scan more rows. Synchronous execution simplifies the receipt but can block interactive requests. Reuse the current scientific statuses and include summary counts in the completed run view.

## Evidence and gates

API-001, RES-001, REP-001, ALG-003, SEC-001 and Task 006B inform this design. It assumes immutable dataset membership and authorized artifact references. Owner approval is needed for version compatibility, limits, idempotency, semantic checks and security boundaries. Pending ADR-0002 decisions retain their existing status. Task 008 must complete formal OpenAPI validation and offline tooling checks. Task 010 may implement mocks from approved exchanges. Native products and advanced methods retain separate scientific gates.

[Contract](../../contracts/api/v1/openapi.json) · [Architecture](../architecture/api-interface.md) · [Acceptance](../requirements/api-contract-acceptance.md)

## Owner acceptance — 2026-12-08

The owner approved OpenAPI 3.1.2 and the 16 P0 operations, scoped cursors, half-open query intervals, run lifecycle, idempotency, immutable completed runs, semantic boundaries and the current unmeasured development limits. Formal validation passed. Generated clients and real HTTP behavior require later integration verification. [Verification evidence](../../evidence/test_reports/task-008b-hosted-ci.md)
