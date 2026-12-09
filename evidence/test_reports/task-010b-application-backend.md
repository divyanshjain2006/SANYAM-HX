# Task 010B application backend implementation evidence

**2026-12-09 · Implemented locally. Independent review and hosted Linux
verification pending.** The scope is genuine HTTP over the approved synthetic
fixtures. The [application guide](../../docs/architecture/application-backend.md)
contains all 16 operation dispositions and startup instructions.

## Workspace and inputs

| Item | Verified value |
| --- | --- |
| Workspace | `/Users/salonij/Documents/GitHub/SANYAM-HX` |
| Branch | `feature/task-010b-application-backend` |
| Baseline and current HEAD | `a0354426f55c5e0964176fd4103edc5953df43b3`, the merge commit for PR #4 |
| Runtime | Intel macOS (Darwin 25.6.0, x86-64), CPython 3.12.16, pip 26.2.2, Node.js 24.20.0, npm 11.19.0, Git 2.50.1 |
| Venv | Repository `.venv` with system site packages disabled |
| Fixtures | Six immutable observations from two synthetic product descriptors, their source records and selected geometries, and one approved read-only run |
| Observation bundle SHA-256 | `adc800b8d0fbae02530c59410afcab8a74396b61ed00e0701a246dc696ff7a6f` |
| Artifact sidecar SHA-256 | `8f90c3bef4fd46029c8ebb7c2c07c9dd16793dbe290f0ed013737d82835ee0af` |
| API exchanges SHA-256 | `e5465cdadb67cf35a508eb70516fccf3ec2df30b6d4c4693daa281d00925f630` |

The initial checkout was clean. The two other worktrees were outside the
implementation. The Task 010 baseline was independently reconciled against
the GitHub Actions job logs. Both post-merge jobs checked out the exact
baseline and ran with Docker networking disabled. Foundation run
48264456031 passed 178 Python tests and frontend run 48264455974 passed
68 tests. [Task 010 post-merge evidence](task-010-frontend-acceptance.md)

## Implemented behavior and scientific scope

The runtime implements 10 discovery and review operations, five operations
that read approved synthetic run fixtures, and a capability gate for
submission. The core validates source and result integrity, UTC timestamps,
scientific schemas and canonical configuration IDs. Shared compatibility
predicates retain their existing behavior. The backend adds transport
boundaries and display filtering with explicit CRS84 and UTC semantics.

A compatible baseline review returns `BLOCKED` with its resolved config ID,
and submission returns 409 `CAPABILITY_UNAVAILABLE`. A bad submission hash
returns 422 `CONFIG_ID_MISMATCH`. Repeat rejection within one key creates no
attempt or receipt. The file-backed read repository is the sole persistence
mechanism. SQLite and SQLAlchemy Core were evaluated in
[ADR-0004](../../docs/decisions/0004-local-synthetic-backend.md).

The association defaults and the supplied distances, times, dispositions
and evidence are fixture content. Numerical Haversine, footprint or FRP
calculations, observation opportunity and live ingestion are outside this
verification. The approved synthetic thresholds and radius do not carry
scientific or operational validation.

## Checks performed

| Command or check | Actual result |
| --- | --- |
| `bash backend/scripts/verify.sh` under `sandbox-exec` with networking denied and the repository mapped read-only by policy | 274 Python tests passed in 26.12 s, including the 178 baseline tests and 96 new tests. Application coverage 94%, scientific core 91%, verification code 84%, with branch measurement enabled. Ruff lint and format, formal OpenAPI, 26 approved synthetic exchanges, 8 rejecting mutations, and Python/JavaScript identity checks passed. |
| `bash frontend/scripts/verify_frontend.sh --readonly` under the same macOS policy | 68 tests passed across 8 files. Statements 86.24%, branches 80.86%, functions 83.51%, lines 89.34%. ESLint and Vite production build passed. Vite reported its existing large-chunk warning. |
| `bash backend/scripts/verify_offline.sh` | Exited 3 because Docker was unavailable here. The hosted Linux archive now includes `backend/app` and provisions the composed lock during the build. The Linux execution gates remain in place. |
| `.venv/bin/python -B backend/scripts/verify_environment.py` | Confirmed the Intel CPU, Python, pip, Node.js, npm, Git, isolated venv and verification versions. Exited 1 because this local host is macOS and that checker targets Codespaces Linux x86-64. |
| Fresh native lock installs | Application, development and scientific-core locks installed from the Intel macOS wheelhouse using `--no-index --only-binary=:all: --require-hashes`. All three passed `pip check`. A fresh application runtime registered 16 routes. A fresh scientific-only runtime verified the bundle with no FastAPI or Uvicorn installed. |
| Linux wheel hash checks | `pip download --no-index --only-binary=:all: --require-hashes` with CPython 3.12 and the documented Linux x86-64 tags succeeded against all three staged wheel sets. Linux runtime execution remains pending. |
| Policy and Git | HEAD and index each passed the repository policy scan over 256 paths. All 28 candidate paths passed the same path, size and credential-marker checks. `git diff --check` and shell syntax checks passed. Index and HEAD stayed at the baseline. |

The native isolation policy for both suites was:

```scheme
(version 1)
(allow default)
(deny network*)
(deny file-write* (subpath "/Users/salonij/Documents/GitHub/SANYAM-HX"))
```

Backend coverage was written to `/private/tmp/sanyamhx-010b-isolated.coverage`.
The frontend script used its own scratch directory for cache, build and
coverage. Wheels were provisioned separately from both suites.

## Browser integration

The ChatGPT in-app browser used the unchanged Vite app at
`http://127.0.0.1:5173` against Uvicorn at `http://127.0.0.1:8000`. The browser
resource inventory recorded the following loopback API requests, and the
rendered views showed their results.

| Flow | Observed evidence |
| --- | --- |
| Switch to LIVE_HTTP | The browser requested `/health`, `/api/v1/capabilities`, `/api/v1/datasets` and `/api/v1/products`. The view showed API liveness, the synthetic deployment label, and both numerical methods as unavailable. |
| Baseline Explorer | The browser requested dataset detail, dataset-scoped listing and observation detail. Six records loaded. A request with `instrument=MODIS` loaded three, including separate valid-zero and missing FRP values. Observation detail showed source provenance and minute precision. |
| Research Studio | The browser requested algorithms and presets and posted to `/api/v1/configurations/validate`. The UI displayed `BLOCKED` with `CAPABILITY_UNAVAILABLE`. Run submission was exercised by the HTTP integration tests. |
| Processing Runs | Loading `run:00000000-0000-4000-8000-000000000004` made genuine HTTP requests for the run, associations and dispositions. The view showed synthetic origin, completed fixture status, six edges and six dispositions. |
| Evidence and exports | The browser requested evidence and export metadata. It displayed the illustrative input manifest, CSV `NOT_GENERATED` and GeoPackage `NOT_IMPLEMENTED`. |

### Findings for Task 010UX

1. The synthetic HTTP banner says “Simulated fixtures and execution” even when
   capability discovery disables execution. The capability panel accurately
   describes this deployment.
2. The Live HTTP overview and empty run view suggest submitting a run.
   A fixture-only session needs the known fixture ID to open the read-only run.
3. During rapid navigation from the loaded Explorer to Research Studio, the
   console recorded a Leaflet `_leaflet_pos` error from
   `_onZoomTransitionEnd`. The UI still reached Research Studio and displayed
   the HTTP review result.

## Exact file inventory

**Created (18)**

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

**Modified (10)**

- `PLANS.md`
- `backend/requirements/README.md`
- `backend/requirements/development.in`
- `backend/requirements/development.lock`
- `backend/scientific_core/configuration.py`
- `backend/scientific_core/graph.py`
- `backend/scripts/lock_development.py`
- `backend/scripts/verify.sh`
- `backend/scripts/verify_offline.sh`
- `evidence/test_reports/task-010-frontend-acceptance.md`

## Proposed independent review scope

Review the documented liveness status gap and OpenAPI response behavior,
dataset/run scoping and signed cursor boundaries, scientific fixture/identity
invariants, and strict request parsing and safe errors. Independently rebuild
and run the clean-commit Linux verification image and reproduce the local
browser flows. Future run acceptance needs its own persisted transaction,
replay, restart and publication review. Scientific method and product
qualification gates remain open.
