# Task 010 frontend acceptance evidence

**2026-12-09 · Accepted, merged and post-merge verified.** Independent
review resolved all 16 findings. Both hosted verification suites passed on
the integrated revision and again on post-merge main revision
`a0354426f55c5e0964176fd4103edc5953df43b3`.

## Scope and ancestry

Task 010 implements the React and Vite Baseline Explorer foundation. The
52 reviewed files cover Overview, Baseline Explorer, Research Studio,
Processing Runs, Evidence and Exports, plus the API client, synthetic
transport, tests and dedicated workflow. The UI uses the approved OpenAPI
operations and labels synthetic data and execution. Scientific configuration
identity remains governed by the approved API. [Frontend scope](../../frontend/README.md)

| Git reference | Verified commit |
| --- | --- |
| Original approved foundation and merge base | `3b3350904f5bbb519b23dced958252471bfe1b05` |
| Reviewed frontend implementation and first integration parent | `f2efe23b094699a69c4df89f0feed8ddc90c92d0` |
| Reviewed and post-merge-verified backend and second integration parent | `22d8da5189060888f2944ce3efdb6b01719ba57b` |
| Original integrated revision | `1f2f0a4133895f0aec3c8746b7ec5ec5c9394fd3` |
| Verified integrated revision and branch HEAD before final documentation | `4c215c8d50c7dc66ddee860a00b41317fe006f5e` |

The review used `/Users/salonij/Documents/GitHub/SANYAM-HX-Frontend` on
`feature/task-010-frontend`. The verified integrated revision directly
descends from the original integrated revision. The only changed path
between them is `.github/workflows/frontend-verification.yml`. The frontend
application tree matches the reviewed implementation.

## Independent review history and dispositions

Task 010R identified 16 findings. Task 010R2 confirmed eight resolved and
eight partially resolved after Task 010F. Task 010R3 resolved 15 after
Task 010F2 and reproduced the remaining ordering-sensitive submission
retry. Task 010R4 independently verified the Task 010F3 fix and resolved
the last blocker. It approved controlled commit and hosted verification.

| Finding | Final independent disposition |
| --- | --- |
| P0-01 · Scientific deployment labeling | Resolved. Synthetic HTTP execution is identified and requires opt-in. Deployment and endpoint switches clear obsolete state. |
| P0-02 · Leaflet tooltip HTML | Resolved. Markup-like API content rendered as literal text in an open tooltip. |
| P1-01 · Stale configuration validation | Resolved. Out-of-order validation results cannot enable submission for edited inputs. |
| P1-02 · Blank scientific parameters | Resolved. Blank and invalid values are rejected, and explicit zero remains distinct. |
| P1-03 · Submission idempotency | Resolved. A reordered equivalent payload replays the original request bytes, key and accepted receipt after an interrupted response. Explicit new attempts use fresh keys. |
| P1-04 · Manual refresh and polling | Resolved. Manual refresh preserves polling through terminal state. |
| P1-05 · Explorer cursor and geometry scope | Resolved. A same-filter refresh immediately disables old continuation, and obsolete pages cannot enter the refreshed results. |
| P1-06 · Live dataset discovery | Resolved. Live initialization uses discovered datasets and scopes dependent state to the selected dataset. |
| P1-07 · HTTP response integrity | Resolved. Wire status is authoritative. Invalid media and malformed bodies are rejected, and body-read cancellation is preserved. |
| P1-08 · Invalid live endpoint | Resolved. Invalid startup values block requests until an endpoint is applied explicitly. Errors suppress credentials. |
| P1-09 · Strict synthetic matching | Resolved. Scenarios preserve request validation and strict mode serves all 26 approved exchanges. |
| P1-10 · Local read-only verification | Resolved. The write-protected run passed with temporary outputs outside the checkout. Zero-test execution failed as required. |
| P2-01 · Antimeridian display | Resolved. Seam contact is described accurately and supplied geometry is preserved. |
| P2-02 · Blank bounding-box fields | Resolved. Blank components are rejected. |
| P2-03 · Partial result pages | Resolved. Cursors and partial notices are represented and scoped to the selected results. |
| P2-04 · Inspector keyboard navigation | Resolved. Roving focus and Arrow, Home and End navigation work. |

The Task 010R4 production-browser probe used a controlled loopback server
that accepted the first POST, recorded its raw body and key, then interrupted
receipt delivery. After threshold edit, restoration, reordered revalidation
and navigation, the retry matched the original parsed payload, raw bytes
and key and replayed the original receipt. The server counted one logical
attempt until the explicit new attempt produced a distinct receipt. The
browser captured no console warnings or errors. Retry scope includes the
endpoint, transport and deployment environment. [Retry regression](../../frontend/tests/regressions_010f2.test.jsx#L159) · [API semantics](../../docs/api/v1.md)

## Verification gates

| Gate | Actual result |
| --- | --- |
| Independent review | Passed. All 16 findings resolved. |
| Local frontend | Passed. 68 tests across eight files. Statement, branch, function and line coverage were 86.24%, 80.86%, 83.51% and 89.34%, respectively. All 16 public HTTP wrappers and 26 approved exchanges passed. ESLint, production build, browser and local read-only verification passed. All 52 review candidates passed repository policy. |
| Standalone hosted frontend | Passed on `f2efe23b094699a69c4df89f0feed8ddc90c92d0`. Run `48261264054`, job `148155481107`. 68 tests across eight files in 6.43 seconds. Coverage matched the local run and the production build passed. The policy check audited 228 committed paths with zero violations. [Run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48261264054) · [Job](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48261264054/job/148155481107) |
| Standalone hosted foundation | Passed on the same standalone frontend commit. Run `48261263675`, job `148155480634`. 48 foundation tests passed in 4.60 seconds with 86% verification-code coverage. This run predates integration of the scientific core. [Run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48261263675) · [Job](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48261263675/job/148155480634) |
| Original integrated hosted Python | Passed on `1f2f0a4133895f0aec3c8746b7ec5ec5c9394fd3`. Run `48262021694`, job `148158009839`. 178 tests passed in 17.96 seconds with 91% production and 84% verification-code coverage. The policy check audited 255 committed paths with zero violations. [Run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48262021694) · [Job](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48262021694/job/148158009839) |
| Integrated hosted frontend | Passed on `4c215c8d50c7dc66ddee860a00b41317fe006f5e`. Run `48263182392`, job `148161912747`. 68 tests across eight files passed in 5.90 seconds. Statement, branch, function and line coverage were 86.24%, 80.86%, 83.51% and 89.34%, respectively. The production build passed in 212 ms. The policy check audited 255 committed paths with zero violations. [Run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48263182392) · [Job](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48263182392/job/148161912747) |
| Integrated hosted Python | Passed on `4c215c8d50c7dc66ddee860a00b41317fe006f5e`. Run `48263182497`, job `148161913291`. 178 tests passed in 17.55 seconds with 91% production and 84% verification-code coverage. Categorical identity verification passed. The policy check audited 255 committed paths with zero violations. [Run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48263182497) · [Job](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48263182497/job/148161913291) |
| Owner acceptance | Accepted on 2026-12-09. The owner explicitly accepted the independently reviewed frontend, backend integration and corrected CI triggers. |
| Merge and post-merge foundation | PR #4 merged at `a0354426f55c5e0964176fd4103edc5953df43b3`. Network-isolated Linux verification passed 178 Python tests in 11.81 seconds, with 91% scientific production coverage and 84% verification-code coverage. [Run 48264456031](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48264456031) |
| Post-merge frontend | On the same main revision, a separate network-isolated Linux suite passed all 68 frontend tests. [Run 48264455974](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48264455974) |

### Integrated workflow trigger correction

At `1f2f0a4133895f0aec3c8746b7ec5ec5c9394fd3`, the frontend workflow's push and
pull-request path filters were `frontend/**`, `contracts/**` and the frontend
workflow file itself. The diff from the frontend parent to the merge commit
contained no matching paths. The unfiltered Foundation verification workflow
ran and passed on the merge commit, as recorded above.

Task 010CI removed the frontend path filters from push and pull requests,
kept the existing push branch patterns and added manual dispatch. Only the
event block changed. After the push, both hosted jobs reported the exact
same integrated checkout SHA in their logs. Their results total 246 passing
tests across two separate suites, with 178 Python and 68 frontend tests.

The GitHub Actions job logs were checked for the Task 010 runs above.
Task 009 post-merge evidence was also checked independently.
At `22d8da5189060888f2944ce3efdb6b01719ba57b`, 178 tests passed in 12.14
seconds with 91% production and 84% verification-code coverage. The
historical Task 009 acceptance report is preserved. [Post-merge run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48259878802) · [Historical acceptance](task-009-hosted-acceptance.md)

## Reproducibility and limitations

Local frontend verification used `bash frontend/scripts/verify_frontend.sh`
and its `--readonly` mode. The hosted frontend runner used
`bash frontend/scripts/verify_frontend_offline.sh` from the committed
revision with the locked frontend dependencies. The standalone execution
image was `sha256:92273d599c85d586a0e28795444aa845b9240190ad4a2442964fcd1d77e00b9d`.
It ran as the non-root `verifier` user on Linux amd64 with networking
disabled, a read-only root and Docker `--pull never` during verification.
The original integrated Python run used `bash backend/scripts/verify_offline.sh`
and image `sha256:7a12594bbb209acfc240dc4c45708e62f5d3d47271e6b05e80216cbca6b76ea3`.

On the verified integrated revision, both hosted jobs ran on Linux amd64
as the non-root `verifier` user, with Docker networking disabled,
`--pull never`, and a read-only container root. The Python job log also
confirmed no host mounts. Their inspected image IDs were:

- Frontend `sha256:2ab7f6b074401e41a41ccb7fdbe5715724829dfe968e31755e189802095902e6`
- Python `sha256:267b9cc5e2c8e7467899f16fb4d507ab1bdb9558921aa19e0ae3bab54b4ffb52`

Submission retry state is retained in memory during the current session
and clears on reload or close. The browser and contract evidence covers
synthetic fixtures and controlled HTTP responses. The integrated checks
exercise separate software suites in one repository revision. Real NASA
ingestion, live FastAPI integration, real-world harmonization accuracy,
numerical Haversine and footprint correctness, FRP harmonization,
observation opportunity and physical fire-event identity remain outside
this evidence. Scientific maturity is unchanged. [Frontend limitations](../../frontend/README.md)
