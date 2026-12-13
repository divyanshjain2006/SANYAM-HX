# UX-02 scientific application verification

## Baseline and scope

UX-02 starts from the verified `main` tip `a17fd148ec7e8ffa982ce6e0b3e98d49acc36ab6` on local branch `feature/ux-02-scientific-application`. PR #7 was already merged at `e2346f410c10669560885b16ba519a6beac9e200`. Its tree `938f7b38bc942c5f2d60298fdb2c90e364fe0e6f` matches the approved feature and tested merge trees. Both the 398-test foundation suite and the 88-test frontend suite passed on the exact merge revision after reruns. The later documentation-only main revision passed both suites as well. [PR #7](https://github.com/divyanshjain2006/SANYAM-HX/pull/7), [merge foundation run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48386227375), [merge frontend run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48386227555)

The candidate adds a responsive app shell, a compact navigation menu and dark/light themes. Overview shows records returned by discovery and clearly labels the offline example count. Explorer gives the offline map prominence and adds rectangular study-region presets to the existing HTTP query form. Studio previews the actual review request and keeps its sensitivity inputs as a local draft. Runs can compare two individual run records after explicit selection on the same endpoint. The Historical Activity page represents unavailable activity in a UTC calendar. Evidence links to the run's scoped Explorer overlay and keeps provenance and export metadata available.

The frontend introduces no scientific methods. The existing React, Vite, Leaflet and API layers remain in use. The dependency locks and authoritative contracts retain their accepted versions.

## Local verification

| Command | Result |
| --- | --- |
| `bash frontend/scripts/verify_frontend.sh --readonly` | 93 passed across 10 files, retaining all 88 existing tests. ESLint and production build passed. Coverage was 88.06% statements, 82.87% branches, 86.61% functions and 91.12% lines. All 16 API wrappers and 26 approved exchanges passed. The existing large-chunk warning remains. |
| `bash backend/scripts/verify.sh` | 398 passed in 43.66 s. Coverage was 94% application, 91% scientific core and 84% verification code. Ruff, dependency consistency, scientific-core import and schema independence, formal OpenAPI, scientific conformance, and both identity vector suites passed. |

The frontend verifier ran with workspace writes and network access denied and wrote temporary output outside the checkout. The backend verifier ran with workspace writes denied and allowed network access only on loopback for integration tests. Python 3.12.16, Node 24.20.0 and npm 11.19.0 were used on macOS. The first frontend attempt, concurrent with Python verification, timed out an existing stale-response regression. The serial reruns passed, including the final candidate. Hosted candidate verification remains pending independent review.

Five added regression cases cover scoped dashboard counts, theme and compact-menu focus, leap-month missing activity, region presets delaying dispatch until explicit query, a contract-equivalent review preview with isolated sensitivity inputs, and cancellation of a pending comparison after an endpoint switch. Existing tests cover Back, Forward, reload, unverified links, delayed responses and remounting the Leaflet map.

## Browser verification

- Used the in-app browser with the Vite development frontend and the existing FastAPI launcher (`.venv/bin/python -B -m backend.app`) on loopback. The six routes were inspected at desktop and 390 px compact viewport sizes. No document-level horizontal overflow was observed at either size in the checks run. Compact menu keyboard activation moved focus to the main landmark.
- The connected synthetic backend loaded six observations, and the MODIS query loaded three. Keyboard marker selection opened the inspector, which displayed valid `0 MW` separately from missing FRP. Six zoom and rapid Explorer–Studio round trips left one working map after remount. The browser console probe reported no warnings or errors during this check. Retained heap and listeners were not measured.
- Configuration review returned `BLOCKED` with `CAPABILITY_UNAVAILABLE` and showed no submit control. The scoped example link opened the read-only completed run with six associations and six dispositions. Individual comparison and the input manifest view worked. Switching from `127.0.0.1:8000` to `localhost:8000` left a history-restored run inactive and disabled polling. A deliberate connection failure kept `LIVE_HTTP` selected, and applying the working endpoint restored the example entry point.
- Explicit mock mode kept its fixture labels. The light-theme calendar rendered February 2024 in UTC with 29 unavailable days. Screenshots were saved outside the repository for visual review.

## Remaining scope and review gate

The current synthetic backend blocks numerical execution. API v1 has no general run catalog, historical aggregation, sensitivity execution, or export download contract. The offline map has no geographic basemap tiles. Geographic coverage, comparative science and long-term lifecycle resource use require separate evidence. See the [frontend integration requirements](../../docs/architecture/frontend-integration-requirements.md).

The candidate is local and unstaged. The change inventory and SHA-256 hashes are supplied separately. Independent review and authorized hosted verification are pending.

## UX-02-F correction evidence

The starting worktree matched all 15 hashes recorded by UX-02-R. The findings were reproduced in the in-app browser against the existing synthetic FastAPI service through two loopback capture receivers. The second comparison record came from an explicitly controlled fixture on the receiver.

| Finding | Original behavior | Corrected behavior |
| --- | --- | --- |
| Explorer counts and cursor state | Hiding both sensor layers reported an empty API query after loading three MODIS observations. The receiver recorded zero requests during the change. | The list reported three loaded, zero shown and three returned by API page 1. The same toggle sent zero requests. A separate query with limit two returned two records and a cursor, then one record and a null cursor. A bounding-box query returned zero records with a null cursor before the API-empty message appeared. |
| Skip navigation | Enter added `#main-content`, cleared scoped history state and removed the comparison. The receiver recorded zero requests. | Enter focused `main-content`. The URL and both runs stayed in place, and the receiver recorded zero requests. The BrowserRouter regression also checks the exact history state. |
| Skip-link contrast | The pre-fix colors measured 2.98:1 in light theme and 11.29:1 in dark theme. | At 1440 px and 390 px, computed colors measured 5.82:1 in light theme (`#ffffff` on `#087266`) and 10.34:1 in dark theme (`#08241d` on `#79dfcc`). Both widths showed a 2 px focus outline and no document overflow in the skip-link checks. |
| Map marker focus | Enter selected the observation, and marker reconstruction left focus on `BODY`. | Both Enter and Space left focus on the replacement for the same observation. The Enter check measured a visible 2 px outline. Map teardown and remount completed five times with zero map containers away from Explorer, one after returning and zero browser console warnings or errors in the lifecycle probe. |

The receiver observed the pending comparison disconnect at endpoint A. Endpoint B received zero run requests before confirmation, including during Back and Forward navigation. An unconfirmed copied URL and a mock-to-live switch issued capability and health reads only. Reload kept the prior live selection inactive in the default mock transport. Applying the original live scope restored a previously confirmed selection. These probes used only loopback services and the offline map.

Six added regression cases cover loaded-but-hidden rows, empty continuation pages with a cursor, an exhausted empty query, keyboard skip with BrowserRouter state and no refetch, computed contrast, and replacement-marker focus for Enter and Space with external focus left intact. The focused run passed 30 tests across three files. The consolidated lock-backed frontend run passed 99 tests across 10 files, with 88.44% statements, 83.10% branches, 87.65% functions and 91.32% lines. ESLint and the production build passed. The existing stale-response regression passed without timeout changes. The existing large-chunk warning remains.

The backend regression run passed 398 tests in 34.88 seconds with 94% application, 91% scientific-core and 84% verification-code coverage. Ruff, formal OpenAPI validation and identity conformance passed. The final 18-path candidate passed policy and whitespace checks. The real index hash matched the starting hash, and the protected files matched the reviewed baseline.

UX-02-F changes the Explorer and pagination display, AppShell and skip-link styling, Leaflet focus restoration, two frontend test files and this report. Focused independent UX-02-R2 confirmation is pending. Long-term map heap or listener retention was outside this browser check.
