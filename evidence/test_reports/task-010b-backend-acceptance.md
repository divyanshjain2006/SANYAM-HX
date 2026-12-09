# Task 010B application backend acceptance

**Accepted, merged and post-merge verified.** [Post-merge evidence](#post-merge-verification)

On **2026-12-09**, the project owner accepted the independently reviewed
backend implementation within its documented local synthetic application scope.
At the time of initial acceptance, final integrated release acceptance still
required hosted verification and explicit merge approval.

## Accepted scope

The loopback FastAPI application implements all 16 API v1 operations, including
health, capabilities, dataset and observation discovery, configuration review,
and read-only fixture run, association, disposition, evidence and export
metadata. The catalog serves six approved synthetic observations with immutable
source and geometry provenance. Configuration review uses scientific-core
validation, and the core remains usable independently of the HTTP stack.
Compatible run submission returns `409 CAPABILITY_UNAVAILABLE`. The service
has no numerical execution, live acquisition, durable run admission or export
generation. The fixture results establish no real satellite processing or
scientific validation. [Application architecture](../../docs/architecture/application-backend.md)

## Independent review

| Finding | Accepted correction |
| --- | --- |
| P2-01 · Health contract | Task 010BF added only the two authorized health response references for 400 and 413. |
| P2-02 · JSON identifier validation | Task 010BF aligned terminal identifier validation in Python and Ajv, including line terminators and nested configurations. |
| P2-03 · HTTP intake | Task 010BF put Host and target checks before CORS and routing. Task 010BF2 preserved the exact wire length, including a bare trailing question mark. |
| P2-04 · Fixture consistency | Task 010BF rejects contradictory association, disposition and observation counts and membership at startup. |

Task 010BR3 independently resolved all four findings on the candidate committed
as `775f71c98d21dcd885b395a7e4a9c39bca7f1cd3`. It verified 398 Python tests, 72
frontend tests, 102 contract-checked HTTP responses across all 16 operations,
58 cross-language request vectors, 45 raw TCP boundary cases and eight fixture
mutation rejections. It also verified pipelining, concurrent connections,
missing-metadata rejection, scientific-core independence and browser LIVE_HTTP.
[Initial implementation](task-010b-application-backend.md) ·
[Task 010BF corrections](task-010bf-backend-corrections.md) ·
[Task 010BF2 boundary evidence](task-010bf2-wire-request-target.md)

## Supported startup and limits

Run from the checkout root in the provisioned environment:

```sh
.venv/bin/python -B -m backend.app
```

The launcher binds to `127.0.0.1:8000` and disables WebSocket upgrades. The
adapter uses Uvicorn 0.56.0 and h11 0.16.0 over HTTP/1.1. It uses Uvicorn's
per-connection `conn` and `app` integration points and the single active h11
request cycle to pass the original target byte length from the parser to ASGI.
Admission checks Host before the 8,192-byte target limit and both before CORS
and routing. If trusted metadata is absent, an allowed Host receives 503.
Uvicorn handles malformed HTTP framing before ASGI. The supported deployment
is loopback-only with an explicit origin allowlist. Public serving, real data
ingestion, numerical matching, and scientific exports remain outside this
acceptance. [Transport decision](../../docs/decisions/0004-local-synthetic-backend.md)

## Hosted implementation verification

These successful runs verified **implementation revision**
`775f71c98d21dcd885b395a7e4a9c39bca7f1cd3`. Each audited 278 committed paths
with zero violations. They ran on Linux amd64 as a non-root user with network
isolation, a read-only root and no host mounts. The foundation job used
`--network none` and `--pull never`.

| Workflow | Verified result | Verification image |
| --- | --- | --- |
| [Foundation run 48344359174, job 148447220648](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48344359174/job/148447220648) | 398 Python tests in 16.12 seconds. Scientific core 91%, application 94%, verification code 84%. | `sha256:b1bc0c509ab11b55c9c80ab6fe47bb9bd05bc0e61669c44ec2cc501326edac6a` |
| [Frontend run 48344358960, job 148447220723](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48344358960/job/148447220723) | 72 tests in eight files. Coverage 86.24% statements, 80.86% branches, 83.51% functions and 89.34% lines. Production build passed. | `sha256:2c82ee51f5d352892de0bb17295306e12c6dfb5fdcd8c152b9d6a2eeba63f45d` |

## Accepted research integration

Merge commit `6c4390aae7df59cd85754460222184cdb952c4fd` preserves the backend
implementation as its first parent and approved main
`9ea314d1a1e0b2a39ae9d6fb72a45f96a261da20` as its second. The merge added only
the six accepted Task 011A documents and preserved their bytes. Task 011A
merged through PR #5 and passed post-merge verification with 178 Python tests,
68 frontend tests and zero policy violations across 262 committed paths.
Separate owner authorization is required for NASA acquisition.
[Research acceptance](task-011a-firms-acceptance.md) ·
[Foundation post-merge job](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48341618131/job/148437325468) ·
[Frontend post-merge job](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48341618257/job/148437324976)

## Local integrated verification

The local integrated checkout passed both provisioned suites under macOS
network denial with the source trees read-only. `bash backend/scripts/verify.sh`
passed 398 Python tests with 94% application, 91% scientific-core and 84%
verification-code coverage. Ruff, formal OpenAPI validation and scientific
identity checks passed. `bash frontend/scripts/verify_frontend.sh --readonly`
passed 72 tests, ESLint and the production build. Coverage was 86.24%
statements, 80.86% branches, 83.51% functions and 89.34% lines. The scientific
core loaded all six approved observations and verified both configuration IDs
with HTTP imports blocked. The local Docker verifier exited because no daemon
was available.

At that stage, hosted integration and post-merge verification were still open.

## Post-merge verification

[PR #6](https://github.com/divyanshjain2006/SANYAM-HX/pull/6) merged Task 010B
into main at `1dbd400d108d2a466801cbd27a11e329873239ad`. Both job logs
confirmed this exact checkout SHA and successful Linux amd64 execution as
the non-root `verifier` user with Docker `network=none`, `pull=never` and a
read-only root. Each policy scan audited 285 committed paths with zero violations.

| Workflow | Actual results | Verification image |
| --- | --- | --- |
| [Foundation run 48347479690, job 148458480921](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48347479690/job/148458480921) | 398 Python tests in 16.42 seconds. Coverage was 94% application, 91% scientific core and 84% verification code. | `sha256:9c1d7234a34207c8c151d2c7e80a7ebe239ae8e94a916cdb84a04a31e7320210` |
| [Frontend run 48347479742, job 148458480888](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48347479742/job/148458480888) | 72 tests across eight files in 5.85 seconds. Coverage was 86.24% statements, 80.86% branches, 83.51% functions and 89.34% lines. Production build passed. | `sha256:8256c2b0d42a34d34e4b096e84fb57364880dd8914edc7ba1114144393209e84` |

## Task 010UX handoff

Task 010UX-A owns the reproducible Leaflet exception during rapid navigation
after map teardown. The reviewed flow recovered when returning to Explorer and
showed no stale map state. Heap and listener retention were not measured.

The usability review found misleading simulated-execution copy, submission
suggestions while execution is blocked, difficult fixture-run discovery,
dense technical tables, excessive visible scientific identifiers, unexplained
native confidence and CRS84 terminology, too many default filters, overflowing
content and insufficient map prominence.

The proposed redesign is a modern geospatial dashboard with a map-first Fire
Explorer, guided Research Studio, accessible dark and light themes, beginner
and researcher presentation modes, and expandable scientific provenance.
The frontend should distinguish HTTP connectivity from scientific data origin.
[Frontend handoff evidence](task-010bf-backend-corrections.md#task-010ux-handoff)
