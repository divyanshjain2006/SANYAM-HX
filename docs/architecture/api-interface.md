# Scientific core and application interface

**Proposed.** Use the in-process modular monolith. React speaks the versioned HTTP interface. FastAPI adapters parse and authorize transport, call application services and render responses. Application services resolve versioned inputs, orchestrate attempts and publication, and call shared scientific-core functions. The core accepts versioned data or local readers and returns structured results independently of HTTP, React, authentication, a running database and network access. CLI and notebook adapters use the same core.

## Semantic validation ownership

| Boundary | Required checks and responsible layer |
|---|---|
| HTTP request and query | The adapter checks strict JSON, size, media type, schema, UTC format, cursor, filter names and bounds. Services authorize resource access and resolve canonical versions and IDs. Review and submission both call the same core config validator. |
| Source ingestion | Core decoding checks instrument/platform, exact collection, build and mode, checksums and source locators. Preserve raw evidence, timestamp precision, confidence scheme, null reasons, retrieval lineage and identities. Quarantine contradictions without deleting raw bytes. |
| Scientific processing | The core checks parameter applicability, descriptor pairing, geometry quality and provenance, time precision, confidence and QA, evidence and supported uncertainty. Preserve separate candidates, dispositions and warnings. Services check execution availability and access. |
| Staging and publication | Services check result structure and call core graph/identity checks for endpoint polarity, run/config IDs, evidence refs, retrieval lineage, immutability and counts. Persistence adapters enforce uniqueness and append-only source and terminal results. |
| Export | Services check access, version, completed publication and checksums. Export adapters preserve units, CRS, synthetic labels, timestamp precision and exclusions. Shared scientific checks preserve evidence and null semantics. |

A structural pass does not establish scientific eligibility. Reuse the same core checks at lifecycle boundaries. Task 006B supplies acceptance examples for later implementation. Frontend validation is for early feedback.

## Authority and references

- The [common observation schema](../../contracts/schemas/common_observation_0.1.0.schema.json) owns scientific record structure. The [common observation specification](common-observation-schema.md) owns semantic invariants and identity. Domain models consume this contract. Task 007 leaves it unchanged.
- The [OpenAPI source](../../contracts/api/v1/openapi.json) owns the HTTP interface and transport schemas, with Draft 2020-12 as its schema dialect. Aliases refer to the scientific file and its JSON Pointers. Internal references preserve their original document base. The OpenAPI draft version and URL major are separate from each other, the scientific schema, method versions and identity recipes. Breaking wire or behavioral revisions after publication need a new API major. Review additions for strict clients using closed schemas or exhaustive enums.
- Docs and frontend tooling should retain the original relative tree when serving static contract assets. If a tool needs a generated bundle, resolve each reference from its source document and preserve target meaning when rewriting. Do not copy fields by hand. Algorithm hint schema URIs resolve against the versioned OpenAPI asset and only within the approved contract inventory.
- Backend tooling, offline tests and CI register the checked-in contract documents by local URI, without network fallback. Assert the UTC date-time format. Validate source and any derived bundle, check scientific and API fixtures, and pin generator and verifier versions in Task 008. Generated clients and bundles are disposable outputs.

## Task 010 mock integration

Use the [synthetic exchanges](../../contracts/examples/synthetic_api_v1.json) as fixtures at the configured HTTP boundary. They reuse Task 006 observation, config and run IDs. Fixture operation IDs, methods, paths, query values, headers and bodies identify exchanges. For stateful reads use named scenarios, for example an admitted attempt returns PLANNED, then COMPLETED. Repeat paging filters and follow provided cursors. Exercise warnings, empty results, rejected configs, disabled capabilities and pending results. Use one client interface for mock and live HTTP. Label synthetic mode visibly, keep it opt-in for development and tests, and fail explicitly on unmatched mock requests. Client code consumes metadata and authority-provided scientific results.

## Security and deployment

Local development uses loopback or private forwarding and an explicit development-origin allowlist. Public deployment requires approved authentication and authorization design. Scope datasets, observations, runs, experiment ownership when defined, evidence and exports to authorized access. A cursor or artifact ID confers no access. Default to deny and mask inaccessible IDs as absent. Explicitly allow CORS origins, methods and headers. Never use wildcard origins with credentials. Expose Location and retry headers to allowed clients where needed.

Reject duplicate JSON keys, nonfinite values, oversized bodies and incompatible queries. Bound work and rate-limit by approved policies. Log request IDs, safe error codes and transitions. Keep credentials in managed secrets, out of requests, metadata and diagnostics. Never expose stack traces, private AOIs or internal filesystem paths in public problems. Publish hashed records only once they are safe for the authorized scope. Redacting an already hashed payload changes its provenance, so use a separate documented projection if public redaction becomes necessary.

[API routes and behavior](../api/v1.md)
