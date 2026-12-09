# Task 010UX-A frontend functional verification

Candidate for independent Task 010UX-AR review. The starting commit was
`1dbd400d108d2a466801cbd27a11e329873239ad` in
`/Users/salonij/Documents/GitHub/SANYAM-HX-Frontend` on
`feature/task-010ux-frontend`. The worktree and index were clean at start.
Verification used Intel macOS, CPython 3.12.16 in a workspace-local virtual
environment, Node 24.20.0, npm 11.19.0 and Leaflet 1.9.4. The Python and
contract-test environments were provisioned from their existing locks. The
installed frontend package versions were checked against its lock. No new
dependencies or scientific methods were introduced.

## Leaflet reproduction and correction

Task 010B review captured five exceptions after Explorer navigation. In
this task, 14 ordinary navigation probes in the in-app browser under the
offline mock and eight under LIVE_HTTP on the starting code did not reproduce
the timing-sensitive exception. A deterministic regression on the starting
component, using real Leaflet under StrictMode with controlled frame and
timer execution, did reproduce it. The stack was
`_onZoomTransitionEnd → _move → _getNewPixelOrigin → getPosition`, ending in
`Cannot read properties of undefined (reading '_leaflet_pos')`.

Leaflet 1.9.4 schedules a 250 ms fallback timer in `_animateZoom`.
`remove()` deletes the map pane without clearing that zoom timer. The
callback then reads the position of the removed pane. A second regression
reproduced the same property error when a wheel event queued a zoom and the
component unmounted before the wheel debounce expired, with zoom transitions
already disabled. Source inspection also found a separately queued inertia
frame and temporary document handlers for pinch and box zoom that can outlive
normal handler removal.

The component now owns each map and its resize listener for one mount.
It removes the map on teardown and also if layer setup fails after allocation.
The fallback update is ignored once the mount is disposed. Automatic bounds
fitting is synchronous. The map disables the uncancelled animated zoom,
inertia, wheel zoom, touch pinch and box zoom paths. Scrolling over the map
scrolls the page. Drag to pan, zoom buttons and double-click zoom remain
available. Resize uses a scoped listener without Leaflet's debounced
resize callback. StrictMode stays enabled, and live double setup and
cleanup are covered by regressions. Marker activation supports click, Enter
and Space. Layer replacement, literal-text tooltips, supplied geometry and
antimeridian edge handling remain covered by tests.

## Functional workflows

- Research Studio reads the validated configuration verdict and deployment
  capabilities independently. A disabled submission capability removes the
  submission controls even if the configuration review is otherwise admissible.
  For the local FastAPI backend, review still runs and the UI explains that
  numerical processing is unavailable. Explicit mock submission remains a
  simulation with its existing submission and polling behavior.
- Overview and Research Studio can link to read-only synthetic example
  results. The links carry an example selector instead of a run ID. The
  selector resolves only for the offline completed-fixture scenario or the
  documented port 8000 loopback endpoint advertising the synthetic fixture
  capability. API v1 has no generic run discovery. Arbitrary deployments
  require an explicitly entered run ID. The run-selection guard checks the
  originating scope when a history entry is consumed.
- Runs links to associations, dispositions and evidence. Evidence links back
  to the same run and shows export metadata. Selected long identity fields
  expand to their exact, selectable values. The view labels prepared results
  as read-only synthetic evidence.
- Connection status and origin have separate labels. The connected FastAPI
  demonstration still shows synthetic origin. A failed endpoint remains in
  LIVE_HTTP, shows the connection failure and sends no mock results.
  Applying an endpoint again restarts reads, including after a same-endpoint
  outage.

## Genuine browser verification

The in-app browser used Vite on `127.0.0.1:5173` and the checkout's
`.venv/bin/python -B -m backend.app` launcher on `127.0.0.1:8000`.
After the final lifecycle correction, ten mock and twelve LIVE_HTTP
Explorer–Research Studio cycles completed, alternating the zoom-in and
zoom-out controls immediately before navigation. The browser showed one
map pane on the final remount and returned no console warnings or errors
during the checks. This short run did not measure heap retention or browser
event-listener retention.

LIVE_HTTP displayed six observations and three after an explicit MODIS API
query. Clicking a positioned marker populated its inspector after remount.
Keyboard activation was also verified on a non-overlapping MODIS marker.
The table preserved both valid zero FRP and missing FRP. Configuration review
showed `BLOCKED` and `CAPABILITY_UNAVAILABLE`. The example routes displayed
six candidate associations, six dispositions, the manifest and a CSV export
marked `NOT_GENERATED`, without typing a run ID. A deliberately unreachable
loopback endpoint kept LIVE_HTTP active, and restoring the real endpoint
reloaded the six observations.

## Final corrections after Task 010UX-AR

**P1 · Run selection replay.** On the unchanged candidate, choosing the
offline completed fixture, navigating to Overview, switching to another
LIVE_HTTP endpoint and pressing Back reactivated the earlier ID. The
original browser trace showed run, association and disposition requests to
the unrelated endpoint. A focused test reproduced five ID-bearing requests.
The old URL cleanup reached only the active history entry.

Runs, Evidence and Explorer now resolve run IDs through a shared guard
before any dependent request or polling can start. Browser history binds
the exact ID to the original transport and normalized endpoint. Mock quick
picks, Studio receipts, explicitly loaded IDs, Explorer overlays and links
between Runs and Evidence use the same binding. In-page result links retain
it. Mismatched or unverifiable selections prefill the input for explicit
confirmation and remain inactive until confirmed. A copied or legacy URL
can lack the history binding. Reload restores matching browser history state
when the original connection is selected. The capability-gated `?example=1`
route keeps its original behavior.

The in-app browser exercised mock-to-live Back and Forward, live-to-live
history and reload on Runs and Evidence, an Explorer overlay restored on
another endpoint, and same-scope result and section links. The receiving
listener on port 8999 logged 34 requests and **zero run-data requests**.
The intended listener on port 8997 logged 37 run-data requests across run
detail, associations, dispositions, evidence and exports. The original
connection reopened the same Evidence entry after reload. The accepted
map implementation and lifecycle tests were reused.

**P2 · Duplicate loading status.** Holding the first run response open
reproduced two visible loading messages. Runs now renders one `role=status`
message. A deferred-response regression verifies one message while pending
and none after the run loads.

The added regressions also cover scope confirmation for legacy URLs in all
three consumers, matching scope on remount, Back and Forward, cancellation
of a delayed run, preservation of the evidence and section links, and a
scoped Studio receipt. The corrected candidate is pending focused independent
verification and hosted verification.

### Final local verification

`bash frontend/scripts/verify_frontend.sh --readonly` passed 88 tests across
ten files, including all 80 tests from the reviewed candidate. ESLint and
the production build passed. Coverage was 87.63% statements, 82.41% branches,
85.51% functions and 90.81% lines. The frontend suite ran with repository
writes and networking denied. The existing Vite chunk-size warning remains.

`bash backend/scripts/verify.sh` passed 398 tests in 29.39 seconds. Application,
scientific-core and verification-code coverage remained 94%, 91% and 84%.
Ruff, formal OpenAPI validation, fixture and identity checks passed. The
backend suite ran with repository writes denied and networking limited to
loopback for socket tests. Repository-policy and whitespace checks covered
the final 19 candidate paths. Protected tracked files and the index matched
the reviewed hashes. Hosted Linux verification remains pending.

## Original verification results

| Check | Result |
| --- | --- |
| `bash frontend/scripts/verify_frontend.sh --readonly` | 80 tests across ten files passed, retaining all 72 existing tests. ESLint and production build passed. Coverage was 86.71% statements, 81.60% branches, 84.57% functions and 89.76% lines. The build retained the existing chunk-size warning. |
| `bash backend/scripts/verify.sh` | 398 tests passed in 35.78 seconds. Coverage was 94% application, 91% scientific core and 84% verification code. Ruff, formal OpenAPI validation, fixture conformance and Python and JavaScript identity checks passed. |
| Scientific-core independence | The isolated `scientific_core validate-synthetic` command verified six observations and six associations with imports of the application, FastAPI, Uvicorn, HTTPX and SQLite blocked. |
| Repository integrity | Policy and whitespace checks covered actual candidate files. The index remained empty. No backend, contract, fixture, scientific identity, lockfile, research or workflow changes. |
| Hosted isolation | Docker is unavailable locally. Network-isolated hosted verification of the Task 010UX-A candidate remains pending. |

Three existing regression files update assertions for blocked submission
from a disabled button to an absent control. The rejection and permitted
submission behavior remains exercised. The eight added cases cover timed
teardown and remount, layers and literal tooltips, partial initialization,
wheel and resize teardown, blocked and admissible reviews with submission
disabled, scoped fixture navigation, and transport failure and recovery.

## Exact file inventory

Modified:

- `PLANS.md`
- `evidence/test_reports/task-010b-backend-acceptance.md`
- `frontend/src/hooks/ApiClientProvider.jsx`
- `frontend/src/layouts/AppShell.jsx`
- `frontend/src/maps/ObservationMap.jsx`
- `frontend/src/pages/EvidencePage.jsx`
- `frontend/src/pages/ExplorerPage.jsx`
- `frontend/src/pages/OverviewPage.jsx`
- `frontend/src/pages/ResearchStudioPage.jsx`
- `frontend/src/pages/RunsPage.jsx`
- `frontend/tests/regressions_010f.test.jsx`
- `frontend/tests/regressions_010f2.test.jsx`
- `frontend/tests/studioRunsEvidence.test.jsx`

Created:

- `evidence/test_reports/task-010ux-a-functional-corrections.md`
- `frontend/src/components/Identifier.jsx`
- `frontend/src/hooks/useExampleRun.js`
- `frontend/src/hooks/useRunSelection.js`
- `frontend/tests/functionalExperience.test.jsx`
- `frontend/tests/mapLifecycle.test.jsx`

## Handoff

The map remains an offline CRS84 display without geographic basemap tiles.
The service still offers synthetic fixture reads and configuration review.
Numerical execution, live NASA ingestion and scientific validation remain
outside scope. The prior Task 010B merge and post-merge runs are recorded
separately in its [acceptance report](task-010b-backend-acceptance.md).
Task 010UX-B owns the wider visual redesign after independent functional review.
