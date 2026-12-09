# Task 010BF2 exact HTTP request-target verification

Task 010BF2 implements the focused correction to the remaining Task 010BR2
HTTP intake finding (P2-03). Task 010B remains open for independent Task 010BR3
acceptance and the committed hosted Linux x86-64 verification run.

## Root cause and supported startup

Uvicorn 0.56.0 partitions the h11 `Request.target` bytes at `?` while building
the ASGI scope. Both a path-only target and the same target followed by a bare
`?` then have identical `raw_path` and empty `query_string` values. Rebuilding
the target length from those fields undercounted the latter by one byte.

The supported command remains `.venv/bin/python -B -m backend.app`, bound to
`127.0.0.1:8000`. It selects an HTTP/1.1 protocol adapter via Uvicorn's
protocol-class option and disables WebSocket upgrades. The adapter reads the
size of `h11.Request.target` before the split and passes that integer via a
server-supplied ASGI extension. It reuses the pinned protocol's parser and
dispatch and relies on two integration attributes (`conn` and `app`) and its
single active h11 request cycle per connection. A pipeline regression checks
that successive requests on one connection receive their own byte counts.
The existing application locks already pin the h11 0.16.0 and Uvicorn 0.56.0
versions. The input now names both pins explicitly.

HTTP intake still validates Host first, then target length, before CORS and
routing. Missing trusted metadata yields 503 `TEMPORARY_LIMITATION` after Host
validation. The adapter handles requests Uvicorn parses and dispatches into
ASGI. Parser-level framing errors retain Uvicorn's own handling. The 64 KiB
application body limit and synthetic scope are unchanged.

## Before and after over loopback

Actual HTTP/1.1 request lines were sent as literal bytes to the original and
corrected launchers. For the original defect, each target used an 8,192-byte
path followed by a bare `?` (8,193 bytes total).

| Request | Before | After |
| --- | --- | --- |
| Registered dataset detail GET | 400 `INVALID_REQUEST` | 413 `REQUEST_TOO_LARGE` |
| Unmatched GET | 404 `NOT_FOUND` | 413 `REQUEST_TOO_LARGE` |
| Allowed-origin OPTIONS preflight | 200 | 413 `REQUEST_TOO_LARGE` |

The corrected loopback listener passed all 45 boundary cases. The requested
path-only, bare-question, nonempty-query, percent-encoded path and
percent-encoded query forms were each tested at 8,191, 8,192 and 8,193 bytes
on each request type. The 30 in-range cases reached the expected route
validation (400), unmatched route response (404) or preflight (200). The 15
oversized cases returned 413 `REQUEST_TOO_LARGE` with a sanitized JSON Problem,
matching body status, generated UUIDv4 request ID and no CORS grant. Three
additional oversized requests with an unapproved Host returned the established
400 `INVALID_REQUEST` before the size check. The corrected listener also
passed the previous health and body-size probes and a 102-response contract
replay across all 16 operations.

The offline suite adds 50 raw-socket tests using anonymous connected sockets.
They feed the same byte matrix through the actual Uvicorn h11 protocol without
opening a listener in the network-isolated suite. They cover caller-supplied
length and request-ID headers, unapproved Hosts, stock-protocol rejection
without trusted metadata, and reuse of a single pipelined connection.

## Verification results

| Check | Result |
| --- | --- |
| `bash backend/scripts/verify.sh` | 398 tests passed, including the previous 348. Application coverage 94%, scientific core 91%, verification code 84%. Ruff lint and format, formal OpenAPI validation, Python and JavaScript identity vectors, categorical ordering and package consistency passed. |
| `bash frontend/scripts/verify_frontend.sh --readonly` | 72 tests passed. Coverage 86.24% statements, 80.86% branches, 83.51% functions and 89.34% lines. ESLint and production build passed. Vite reported the bundle-size advisory. |
| Scientific core independence | With HTTP imports denied, loaded six approved synthetic observations and validated both published configuration IDs. |
| Browser | The unchanged frontend connected over LIVE_HTTP, identified the synthetic origin, showed six observations and three after a MODIS query, and preserved valid-zero FRP in inspection. Configuration review was capability-blocked. The completed fixture run, evidence manifest and unavailable CSV export metadata were visible. |
| Offline verification | Both local suites passed with OS network denial and all three source trees read-only on macOS. The hosted archive already includes `backend/app`, `backend/tests`, `backend/requirements` and the required fixtures. The Docker entry point returned exit 3 locally because a Docker daemon was unavailable. Hosted Linux remains pending. |

The health response amendment remains exactly the two authorized OpenAPI
references. The identifier and fixture rejection tests passed. The scientific
schema, identity code, approved fixtures, dependency locks and frontend
source are byte-identical to the Task 010BR2 candidate or approved HEAD,
as applicable. Run submission remains capability-blocked with 409
`CAPABILITY_UNAVAILABLE`.

## Candidate and integrity

Workspace `/Users/salonij/Documents/GitHub/SANYAM-HX`, branch
`feature/task-010b-application-backend`, HEAD
`a0354426f55c5e0964176fd4103edc5953df43b3`. The Git index digest and the other
worktree revisions matched the pre-task state. An unrelated Task 011A report
appeared as untracked in the Research worktree during verification. This task
made no edits in either other worktree. The complete candidate has 22 created
and 13 modified paths relative to HEAD. All 35 passed the repository policy
and whitespace checks. Of the prior 32 candidate paths, 24 kept their hashes.

Added during Task 010BF2

- `backend/app/api/uvicorn_protocol.py`
- `backend/tests/integration/test_application_wire_target.py`
- `evidence/test_reports/task-010bf2-wire-request-target.md`

Updated during Task 010BF2

- `backend/app/__main__.py`
- `backend/app/api/http.py`
- `backend/app/config/__init__.py`
- `backend/requirements/README.md`
- `backend/requirements/application.in`
- `backend/tests/integration/test_application_http.py`
- `docs/architecture/application-backend.md`
- `docs/decisions/0004-local-synthetic-backend.md`
