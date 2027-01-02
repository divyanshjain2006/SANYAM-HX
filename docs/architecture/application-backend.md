# Local API v1 application backend

The [OpenAPI contract](../../contracts/api/v1/openapi.json) and
[scientific schema](../../contracts/schemas/common_observation_0.1.0.schema.json)
define the API and record formats. The original fixture profile and health
contract are recorded in the [Task 010B decision](../decisions/0004-local-synthetic-backend.md).
For opt-in computed runs, see the [local ALG-01 demo](alg01-local-demo.md).
The [managed API-03 profile](../../deployment/api03/README.md) has its own
operational qualification.

## Run locally

Use CPython 3.12 on Intel macOS or Linux x86-64 and Node.js 24 for the frontend.
From the checkout root, create an isolated virtual environment if one is needed,
then install the hash-pinned application closure and start the service.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip --isolated install --index-url https://pypi.org/simple \
  --only-binary=:all: --require-hashes -r backend/requirements/application.lock
.venv/bin/python -B backend/scripts/install_scientific_core.py
.venv/bin/python -I -B backend/scripts/install_scientific_core.py --check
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

- The FastAPI adapter registers the 20 method and path pairs from local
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

| Method and path | Operation ID | Behavior |
| --- | --- | --- |
| GET /health | `getHealth` | Process liveness with validated intake. |
| GET /api/v1/capabilities | `getCapabilities` | Deployment environment, feature status and limits. |
| GET /api/v1/products | `listProducts` | Scoped product descriptors with pagination. |
| GET /api/v1/datasets | `listDatasets` | Visible immutable dataset revisions. |
| GET /api/v1/datasets/{id} | `getDataset` | Dataset detail, source manifest and geometry index. |
| GET /api/v1/observations | `listObservations` | Dataset-scoped filters and keyset pagination. Unsupported native confidence schemes report `UNSUPPORTED_FILTER`. |
| GET /api/v1/observations/{id} | `getObservation` | Observation, source record and selected geometry or null. |
| GET /api/v1/algorithms | `listAlgorithms` | Method versions, maturity and profile-specific availability. |
| GET /api/v1/presets | `listPresets` | Approved preset catalog. |
| POST /api/v1/configurations/validate | `validateConfiguration` | Canonical configuration and dataset applicability review. |
| POST /api/v1/runs | `submitRun` | Scoped idempotent admission for a qualified, enabled method. The default profile gates fresh submission. |
| GET /api/v1/runs | `listRuns` | Bounded run discovery in the trusted HTTP profile when enabled. |
| GET /api/v1/runs/{id} | `getRun` | Fixture or durable lifecycle, configuration and provenance. |
| GET /api/v1/runs/{id}/associations | `listAssociations` | Published candidate edges, with readiness and scoped pagination. |
| GET /api/v1/runs/{id}/dispositions | `listDispositions` | Published observation dispositions, including unmatched and unevaluated cases. |
| GET /api/v1/runs/{id}/evidence | `listEvidence` | Evidence references, checksums and metadata. |
| GET /api/v1/runs/{id}/exports | `listExports` | Export format and availability metadata. |
| POST /api/v1/configurations/resolve | `resolveConfiguration` | Trusted, explicitly enabled ALG-01 preset resolution against a verified dataset revision. |
| POST /api/v1/experiments | `submitExperiment` | Managed synthetic fixed-grid admission with the original byte-exact receipt and Location on replay. Default off. |
| GET /api/v1/experiments/{id} | `getExperiment` | Managed synthetic group lifecycle and verified member references. Default off. |

The default profile serves approved fixtures. Its deployment reports
`SYNTHETIC_MOCK` even over loopback HTTP. The local ALG-01 demonstration
registers a separate qualified synthetic dataset and explicitly executes one
admitted attempt. Successful v1 payloads carry `X-Sanyam-Data-Origin: SYNTHETIC`.
Evidence and export endpoints supply metadata and references. See the
[API v1 inventory](../api/v1.md) for operation limits and the
[demo guide](alg01-local-demo.md) for receipt semantics and troubleshooting.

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
