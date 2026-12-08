# ADR-0002 — Common scientific observation schema

**Status** ACCEPTED for initial development.

## Decision and rationale

Use a versioned JSON Schema with a companion scientific semantics specification. Source assets, observations and native retrievals retain immutable IDs and provenance. Processing runs, QC, geometry derivations and edge results reference them. Keep a conservative asset-local identity where no reliable cross-download key exists. Record possible equivalence separately.

## Alternatives and trade-offs

An application-first Pydantic schema couples science to API validation and dependencies. Direct database rows couple scientific reproducibility to persistence. Dataclasses and typed dictionaries support later Python implementation but neither supplies an interoperable authority or full runtime validation. Making observation identity solely provider-based could reduce storage where a verified stable key exists. The evidence is presently uneven, so the draft accepts duplicated source-backed representations and records linkage. Closed JSON objects expose spelling and applicability errors early. Strict schema versioning and explicit migrations are needed for extension.

## Supporting evidence and assumptions

DAT-001, DAT-002, QC-001, ALG-001–003, ARCH-001, REP-001 and RES-001 provide the primary requirements. SKH §§6.4–6.6 and HX §§14–20 motivate immutability, exact provenance, graph evidence and native semantics. Product mappings, stable provider keys, granule joins, radius conventions and accuracy remain limited to the evidence described in the schema docs. The synthetic examples establish design consistency only.

## Review gates and limitations

Approve the immutable projection policy, canonical IDs and deduplication scope, null semantics, UTC representative and threshold conventions, CRS/tier policy, and the source-of-truth boundary before Task 007 adopts these records. Future validation should execute an offline Draft 2020-12 validator and independent cross-record checks with approved dependencies. Validate mappings from authoritative sources before real adapters, and validate geometry and scientific results separately. Task 006 grants no storage, transport, product or algorithm approval.

[Schema and policies](../architecture/common-observation-schema.md) · [Task 006 checklist](../requirements/observation-schema-acceptance.md)

## Task 006B verification addendum

The [execution record](../../evidence/test_reports/task-006b.md) documents a Draft 2020-12 meta-schema pass, format-aware fixture checks, scientific graph checks and independent Python/JavaScript identity vectors. The evidence is local and synthetic. The unresolved example evidence reference was supplied without changing the exchange schema or identity recipe. Product qualification, broader interoperability testing and project-owner disposition are still required.

## Owner acceptance — 2026-12-08

The owner approved v0.1.0, immutable source observations, source-aware identities and canonical serialization in the tested domain, uncertain-duplicate preservation and counting safeguards, UTC/source precision, native confidence and measurement preservation, missing values, and CRS84 geometry quality and provenance. Scientific product qualification and numerical validation remain separate. [Verification evidence](../../evidence/test_reports/task-008b-hosted-ci.md)
