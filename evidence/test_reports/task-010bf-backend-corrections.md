# Task 010BF backend correction evidence

**2026-12-09 · Local correction verified. Independent acceptance and hosted
Linux verification pending.** Task 010B remains open.
[Task 010B implementation evidence](task-010b-application-backend.md)

## Workspace and scope

The workspace was `/Users/salonij/Documents/GitHub/SANYAM-HX` on
`feature/task-010b-application-backend`. HEAD equaled the approved starting
revision `a0354426f55c5e0964176fd4103edc5953df43b3`, and the real index
contained no staged changes. The 18 created and 10 modified paths from
Task 010B were present. Before editing, independent probes reproduced all
four review findings. The original temporary probe files were unavailable,
so the probes were reconstructed from the Task 010BR report.

The environment was Intel macOS with an isolated repository `.venv`,
CPython 3.12.16, Node.js 24.20.0 and npm 11.19.0. Dependencies added by
Task 010BF were zero. The numerical methods and run admission remain
unavailable. The checks establish software behavior on approved synthetic
fixtures. Scientific validation remains open.

## Findings and regression coverage

| Finding | Before correction | Correction and verification |
| --- | --- | --- |
| P2-01 · Health responses | Health produced 400 or 413, although OpenAPI declared 200 and 503. The strict JavaScript client treated the errors as undeclared. | Added only the owner-authorized references to Problem400 and Problem413. The original liveness regression now validates declared Problems, and nine boundary cases check status, media type, request IDs and dispatch ordering. Two frontend regressions check the strict client. The unchanged client also accepted both statuses over genuine loopback HTTP. |
| P2-02 · JSON Schema patterns | Python's dollar anchor accepted the position before a final LF. The backend returned 404 for the malformed dataset ID and a 200 incompatibility review for the malformed configuration ID. Ajv rejected both bodies structurally. | The app validator gives reviewed whole-value patterns a strict end-of-input anchor and preserves search semantics for unanchored and prefix patterns. Nested IDs now return 422 before dispatch in both review and submission. Tests cover LF, CR, CRLF, Unicode line and paragraph separators, embedded LF, bad prefix and suffix, nested descriptors, valid IDs, and valid unknown datasets. |
| P2-03 · HTTP intake | A preflight over 8 KiB returned 200, an unmatched GET over 8 KiB returned 404, and an approved-origin preflight could bypass the Host policy. | One outer HTTP intake checks the loopback Host before the raw target length. CORS and routing run after admission, followed by matched-route parameter and body checks. Exact-size, oversized, valid and invalid preflight, Host and precedence probes passed. Early rejection produces a safe JSON Problem with a generated request ID. Admitted responses still expose Location and Retry-After through the existing CORS policy. |
| P2-04 · Fixture integrity | Changing the association summary from six to seven let the app start and publish a count inconsistent with its six edges. | Startup now checks every summary count and membership of observations, association endpoints and dispositions. It compares the result fixture lists with the admitted scientific bundle and uses the core's verified artifact map. Eight temporary fixture mutations were rejected. The approved snapshot still returns six observations and source records, six associations with four eligible, and six dispositions with one unmatched and one not evaluated. |

The pattern inventory in OpenAPI v1 and the referenced common observation
schema was reviewed. The Location header's leading-only pattern retains prefix
matching. The validator uses ASCII digit classes for the approved patterns,
including the explicit UTC shapes. The existing UTC format checker, scientific
schema, configuration identity recipe, and approved fixture files remain
authoritative. The validation change is confined to the HTTP adapter.

## Health wire boundaries

| Case | Uvicorn loopback response |
| --- | --- |
| Clean `GET /health` | 200 with `{"status":"ok"}` |
| Unknown tracking query, repeated query, malformed percent escape, or invalid UTF-8 query | 400 `INVALID_REQUEST` |
| Unexpected GET body of one byte or 65,536 bytes | 400 `INVALID_REQUEST` |
| GET body of 65,537 bytes | 413 `REQUEST_TOO_LARGE` |
| Unknown-query target exactly 8,192 bytes | 400 `INVALID_REQUEST` |
| Target of 8,193 bytes | 413 `REQUEST_TOO_LARGE` |

A separate Draft 2020-12 validator checked operation status declarations
and response bodies against the amended OpenAPI documents. Responses used
`application/json`. The error payloads carried unique generated UUIDv4
request IDs. The root remains an unmatched request and returned 404.

The two added response references are
`#/components/responses/Problem400` and `#/components/responses/Problem413`.
They describe previously observed rejection behavior. Updated strict
clients classify both as typed Problems. Clients shipping the earlier
response inventory will continue to flag those statuses until they load
the amended contract. [Owner disposition and precedence](../../docs/decisions/0004-local-synthetic-backend.md)

## All 16 operations

| Operation | Corrected candidate result |
| --- | --- |
| `getHealth` | Clean liveness and declared malformed/oversize responses verified. |
| `getCapabilities` | Synthetic profile and disabled execution verified. |
| `listProducts` | Two fixture descriptors served. |
| `listDatasets` | Approved synthetic revision discovered. |
| `getDataset` | Immutable dataset manifest and coverage warning served. |
| `listObservations` | Six approved rows, scoped filters and keyset continuation verified. |
| `getObservation` | Dataset membership, full source record, and selected geometry or null verified. |
| `listAlgorithms` | Both method descriptions served with execution unavailable. |
| `listPresets` | Two approved presets served. |
| `validateConfiguration` | Valid baseline resolves to `BLOCKED`. Invalid nested IDs return 422. |
| `submitRun` | Valid request returns 409 `CAPABILITY_UNAVAILABLE` without a receipt. Invalid nested IDs return 422. |
| `getRun` | Approved read-only completed synthetic fixture and consistent summary served. |
| `listAssociations` | Six approved edges, four eligible, with null probabilities. |
| `listDispositions` | Six approved dispositions scoped to the requested run. |
| `listEvidence` | Approved illustrative input manifest metadata served. |
| `listExports` | CSV `NOT_GENERATED` and GeoPackage `NOT_IMPLEMENTED` metadata served. |

Independent checks on the corrected listener validated 102 documented HTTP
responses across all 16 operations, including filter boundaries, tampered or
mis-scoped cursors and masked dataset and run access. A separate ASGI probe
verified cursor expiry and comparator and snapshot binding, along with safe
repository failure handling. The original 7/6 mutation was independently
repeated and failed startup.

The unchanged frontend JavaScript client accepted the amended health Problem
statuses over HTTP. Its Ajv validator agreed with actual Python responses on
40 review and submission vectors. The in-app browser loaded live synthetic
capabilities, six observations, three after selecting MODIS, and the source
inspector. It posted a configuration review and displayed the execution
gate. The read-only run showed six associations and six dispositions, and
the evidence view showed the illustrative manifest and unavailable exports.
The resource inventory recorded those loopback FastAPI requests.

## Executed checks

| Command or check | Actual result |
| --- | --- |
| `bash backend/scripts/verify.sh` | 348 tests passed in 30.86 s, retaining the 274 prior checks and adding 74. Coverage with branch measurement was 94% application, 91% scientific core and 84% verification code. Ruff, local formal OpenAPI validation, 26 fixture exchanges, 8 rejecting mutations, and Python and JavaScript identity checks passed. |
| `bash frontend/scripts/verify_frontend.sh --readonly` | 72 tests passed in 8 files. The 68 previous tests plus four regression cases passed. Coverage measured 86.24% statements, 80.86% branches, 83.51% functions and 89.34% lines. ESLint and the production build passed. The build retained its large-chunk warning. |
| Scientific-core independence | Under the network-denied policy, an import guard blocked the application, HTTP libraries and SQLite. The core still verified six observations, six fixture edges, and both approved configuration IDs. |
| `bash backend/scripts/verify_offline.sh` | Exited 3 because Docker was unavailable. The committed-snapshot Linux run remains pending. |
| Candidate and Git audit | All 32 candidate paths passed repository path, size, credential-marker and whitespace checks. The OpenAPI document differed from the approved baseline only by the two authorized health responses. The actual index hash, HEAD and other worktree status inventories matched the pre-edit checks. |

Both main suites ran under a macOS policy denying network access and
filesystem writes to the three source worktrees. Verification writes went to
temporary directories. The existing hosted archive and read-only execution
controls remain in effect.

## Exact candidate inventory

The corrected candidate contains **19 created and 13 modified paths**.
Task 010BF added this evidence file and added three tracked paths to the
existing candidate diff. The latter are the OpenAPI source, API prose, and
frontend contract tests. All other Task 010BF edits are within original
Task 010B candidate paths.

### Created (19)

- `backend/app/__main__.py`
- `backend/app/api/application.py`
- `backend/app/api/http.py`
- `backend/app/config/__init__.py`
- `backend/app/repositories/__init__.py`
- `backend/app/repositories/fixtures.py`
- `backend/app/schemas/contract.py`
- `backend/app/services/catalog.py`
- `backend/app/services/configuration.py`
- `backend/app/services/errors.py`
- `backend/app/services/pagination.py`
- `backend/requirements/application.in`
- `backend/requirements/application.lock`
- `backend/tests/integration/test_application_http.py`
- `backend/tests/unit/test_application_services.py`
- `docs/architecture/application-backend.md`
- `docs/decisions/0004-local-synthetic-backend.md`
- `evidence/test_reports/task-010b-application-backend.md`
- `evidence/test_reports/task-010bf-backend-corrections.md`

### Modified (13)

- `PLANS.md`
- `backend/requirements/README.md`
- `backend/requirements/development.in`
- `backend/requirements/development.lock`
- `backend/scientific_core/configuration.py`
- `backend/scientific_core/graph.py`
- `backend/scripts/lock_development.py`
- `backend/scripts/verify.sh`
- `backend/scripts/verify_offline.sh`
- `contracts/api/v1/openapi.json`
- `docs/api/v1.md`
- `evidence/test_reports/task-010-frontend-acceptance.md`
- `frontend/tests/contractCompatibility.test.js`

## Task 010UX handoff

**Task 010UX-A · Leaflet lifecycle defect.** In Task 010BR, five rapid
Explorer-to-Research-Studio navigation cycles reproduced five Leaflet
`_leaflet_pos` exceptions after map teardown. Navigation recovered and no
stale map state was observed. Heap and event-listener retention remain
unmeasured. Task 010UX-A must resolve the lifecycle defect and verify
rapid navigation and remount behavior.

**Usability.** Address misleading simulated-execution copy and submission
suggestions when execution is blocked. Improve fixture-run discovery and the
presentation of long identifiers, hashes, dense technical tables, and
overflowing content. Explain CRS84, native confidence and dispositions in
context. Reduce visible filter complexity and give the map more prominence.

**Proposed direction.** A modern geospatial scientific dashboard with
responsive navigation, a map-first Explorer, and a guided Research Studio.
Provide a simple Explorer mode and an advanced Researcher mode, expandable
scientific provenance, clear distinctions between synthetic data and backend
connectivity, and accessible light and dark themes. This direction is a
proposal for the later task.

## Independent acceptance procedure

Review the exact OpenAPI diff, run the focused regressions and independent
loopback cases, and repeat the temporary inconsistent-fixture startup probe.
Inspect local Host precedence, 8 KiB request-target enforcement and strict
client behavior. If the corrected candidate passes review, obtain explicit
authorization for a controlled commit and run both hosted verification
workflows on its exact clean revision. Leave Task 010B open until independent
acceptance and hosted Linux verification pass.
