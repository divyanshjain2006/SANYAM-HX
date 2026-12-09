# Task 010B application backend

Implementation is open for independent review. This is a local synthetic HTTP
service for API v1. The [OpenAPI contract](../../contracts/api/v1/openapi.json)
and [scientific schema](../../contracts/schemas/common_observation_0.1.0.schema.json)
remain the authorities. The [decision record](../decisions/0004-local-synthetic-backend.md)
describes storage, the owner-approved health amendment, and HTTP admission order.

## Run locally

Use CPython 3.12 on Intel macOS or Linux x86-64 and Node.js 24 for the frontend.
From the checkout root, create an isolated virtual environment if one is needed,
then install the hash-pinned application closure and start the service.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip --isolated install --index-url https://pypi.org/simple \
  --only-binary=:all: --require-hashes -r backend/requirements/application.lock
.venv/bin/python -B -m backend.app
```

The launcher binds to `127.0.0.1:8000` and selects the pinned Uvicorn 0.56.0
HTTP/1.1 protocol with h11 0.16.0 and WebSocket upgrades disabled. This launcher
is the supported startup path for exact request-target admission. In a second
terminal, use the existing frontend dependencies or provision them from the
existing npm lock as described in the [frontend setup](../../frontend/README.md).

```sh
VITE_API_BASE_URL=http://127.0.0.1:8000 \
  npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

Open the [local frontend](http://127.0.0.1:5173/) and select **LIVE_HTTP
(Backend API)**. The status panel identifies the synthetic deployment over HTTP.
For the read-only association fixture, enter
`run:00000000-0000-4000-8000-000000000004` in Processing Runs.
The same ID opens its evidence and export metadata.

## Application design

- The FastAPI adapter registers the 16 method and path pairs from local
  OpenAPI, validates external input, and renders JSON responses. Its schema
  registry contains the approved API and common observation files and denies
  resolution outside that inventory. FastAPI's generated schema routes are
  disabled. Strict JSON, timestamp and configuration identity logic comes
  from the scientific core.
- Application services resolve dataset scope, filter and page observations,
  materialize preset overrides, and check selection compatibility and
  capability. Full configurations go through the scientific validator and
  retain explicit null or omission semantics. Preset overrides replace
  allowlisted root members and use the same validator to compute a new ID.
- The read repository admits the approved scientific bundle and source
  artifacts, verifies the published dataset manifest and fixture references,
  and exposes detached snapshots. Startup also checks that each dataset
  observation has a run disposition, that association endpoints belong to the
  dataset, and that the summary and API result fixtures agree with the
  scientific bundle. Application reads and scientific validation work offline.
- Observation filters use inclusive CRS84 bounding boxes with antimeridian
  handling and half-open UTC time windows over reported representative
  timestamps. The dataset controls the selected-geometry index. Observation
  ordering is by parsed acquisition instant and ID, with unknown times last.
  Other collections use the approved stable ID, algorithm ID and version,
  or export format comparators. Observation filters never change a config ID.
- Cursors use a process-random HMAC key and bind the keyset comparator, route,
  authorized resource scope, filters, effective limit and fixture revision.
  The initial deadline is 15 minutes and is carried through continuation.
  A process restart invalidates cursors. Pixel geometry and timestamp
  precision are carried through as data from the reviewed fixture.
- The service admits a 64 KiB body, an 8 KiB request target, at most 200
  rows per page and at most 366 days per explicit observation time window.
  The fixture has six observations, so query work is bounded by the loaded
  revision. No service-rate or real-data throughput budget has been measured.

## HTTP operation coverage

| Method and path | State | Current behavior |
| --- | --- | --- |
| GET /health | Implemented | Process liveness. The owner-approved contract declares 400 for invalid requests and 413 for oversize intake, in addition to 200 and 503. |
| GET /api/v1/capabilities | Implemented | Synthetic HTTP profile and explicit disabled capabilities. |
| GET /api/v1/products | Implemented | Two synthetic descriptors, sorted and pageable. |
| GET /api/v1/datasets | Implemented | Immutable synthetic dataset revision. |
| GET /api/v1/datasets/{id} | Implemented | Source manifest, geometry index, and coverage warning. |
| GET /api/v1/observations | Implemented | Scoped filtering and keyset pagination. Native confidence returns `UNSUPPORTED_FILTER` because neither scheme is qualified. |
| GET /api/v1/observations/{id} | Implemented | Immutable observation, source record and selected geometry or null. |
| GET /api/v1/algorithms | Implemented | Approved metadata and parameter hints. Both methods report `NOT_IMPLEMENTED` for execution. |
| GET /api/v1/presets | Implemented | The two approved experimental configuration fixtures. |
| POST /api/v1/configurations/validate | Implemented | Schema, canonical ID, preset, product and geometry checks. An otherwise compatible baseline is `BLOCKED` at the execution gate. |
| POST /api/v1/runs | Capability-blocked | Validates again, including the required idempotency header. An otherwise compatible request yields 409 `CAPABILITY_UNAVAILABLE`. |
| GET /api/v1/runs/{id} | Synthetic-fixture-supported | Reads the approved completed fixture. |
| GET /api/v1/runs/{id}/associations | Synthetic-fixture-supported | Reads the six approved fixture edges, including four eligible edges with null probabilities. |
| GET /api/v1/runs/{id}/dispositions | Synthetic-fixture-supported | Reads the six approved dispositions, preserving unmatched and unevaluated cases. |
| GET /api/v1/runs/{id}/evidence | Synthetic-fixture-supported | Reads the approved input manifest metadata. |
| GET /api/v1/runs/{id}/exports | Synthetic-fixture-supported | Reads the approved unavailable export metadata. |

Capabilities use the contract's `SYNTHETIC_MOCK` environment value for the fixture
profile over a genuine HTTP service. Successful v1 payloads carry
`X-Sanyam-Data-Origin: SYNTHETIC`. The header also labels standalone association
and disposition pages whose approved scientific record schemas have no origin
field. Record-level origin, manifest checksums and null values are preserved
where their schemas define them. All run results are existing hand-authored
fixture artifacts. Run admission, lifecycle transitions, asynchronous workers,
artifact generation and data ingestion remain unimplemented. Review can
resolve an experimental configuration without enabling execution, and
rejected submissions create neither a run ID nor an idempotency binding.

## Local security boundaries

The service checks the loopback Host allowlist first and the 8 KiB request
target second, before CORS and routing. The protocol adapter records the byte
count from h11 before Uvicorn creates the ASGI path and query fields. The count
includes percent escapes and a query delimiter even when the query is empty.
It arrives as server-supplied ASGI metadata. Ordinary ASGI launchers that omit
the metadata receive 503 `TEMPORARY_LIMITATION` after Host validation.
This admission policy applies to requests that reach the application. Uvicorn
still handles framing and parser-level rejections before ASGI.
Early rejections have a generated
request ID and bypass CORS negotiation. For admitted requests the service
allows explicit port 5173 and 4173 loopback origins for development and
preview. CORS permits GET and POST,
with preflight handling for JSON and the idempotency header, and exposes
Location and Retry-After to allowed origins. Browser credentials are disabled.
Requests use one local synthetic access scope. Unknown resources and IDs
outside that scope are masked as absent. The cursor never grants access.
Error bodies contain generated request IDs and safe messages. Access URLs
and request bodies are excluded from normal server logs. Public authentication,
tenant isolation, production quotas and untrusted ingestion require separate
design and verification.

## Verification

Install `backend/requirements/development.lock` in the verification venv and
provision `validation/contracts` with its npm lock before executing
`bash backend/scripts/verify.sh`. The hosted gate runs
`bash backend/scripts/verify_offline.sh` on a clean committed Linux x86-64
snapshot. Provisioning stays outside its network-isolated execution.
See the [Task 010B evidence](../../evidence/test_reports/task-010b-application-backend.md)
for test, browser and repository-policy results.
