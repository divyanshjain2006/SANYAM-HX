# Task 011B1-A bounded FIRMS acquisition verification

**Date** 2026-12-09 · **Status** Offline implementation verified locally, independent Task 011B1-R review pending

## Scope and starting state

The workspace was `/Users/salonij/Documents/GitHub/SANYAM-HX-Research` on `research/task-011b1-acquisition-mechanism`, at the clean approved starting revision `9ea314d1a1e0b2a39ae9d6fb72a45f96a261da20`. The starting revision is an ancestor of the candidate. The index stayed unchanged. Task 011B1-A implements the accepted January 2024 pilot with a fixed request plan, synthetic transport, credential-safe receipts, immutable raw retention and an acquisition manifest. It reuses the scientific identity v1 byte-level `asset_id` recipe. [Protocol](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md) · [Architecture and invocation](../../docs/architecture/firms-historical-acquisition.md)

No virtual environment was present in this worktree at the start. A local copy of the already provisioned CPython 3.12.16 verification environment was registered against this checkout. Seven runtime and 31 development package versions matched their existing locks. Node.js 24.20.0 and npm 11.19.0 were used with the provisioned canonicalize 2.1.0, matching the existing npm lock. No lock or tracked dependency changed.

## Verification commands and coverage

```sh
bash backend/scripts/verify.sh
.venv/bin/python -B -m coverage report --include='*/scientific_core/acquisition/*'
.venv/bin/python -B -m scientific_core.acquisition
.venv/bin/python -B -m scientific_core.acquisition --simulate --source-revision "$(git rev-parse HEAD)"
git diff --check HEAD
git diff --cached --check
```

| Check | Local result |
|---|---|
| Existing backend suite plus acquisition tests | 267 Python tests passed in 33.27 seconds, including all 178 existing tests and 89 new acquisition tests |
| Branch-enabled coverage | 93% scientific-core code, 84% verification code, 95% acquisition package |
| Dependency, style and contracts | Installed dependency consistency, Ruff lint and formatting (43 files), formal OpenAPI 3.1 validation and scientific contract checks passed |
| Python and JavaScript identity | Python verification passed. JavaScript passed 21 identity vectors and seven categorical-order vectors through the full script. |
| Repository policy | The full script scanned 262 HEAD paths and 262 index paths with zero violations. The new files were checked directly against the same path, content and size rules. |
| Whitespace | Tracked, index and new-file checks passed. |
| Independence and archive | All eight acquisition modules use standard-library absolute imports and relative scientific-core imports. The existing recursive archive selection includes all eight modules and the test file after commit. |

The 89 new tests cover exact request scope and ordering, denied execution, availability gates, the six accepted illustrative scenarios and three additional scope-boundary cases, quota and auth stops, deadline handling through EOF, exact byte limits and overflow, the aggregate logical row cap, per-platform/date/row reconciliation, credential reflection and refusal redaction, raw hash stability, conflicting assets and interrupted writes. Fake clocks and injected failures provide deterministic offline transport evidence.

## Synthetic demonstration

The dry run printed five planned slots and `LIVE_DISABLED_TASK_011B1_A`. The artificial run successfully exercised five attempts and retained 472 received bytes with zero rejected bytes. It charged nine logical data rows, including four availability records and five artificial Area records. Its manifest reported `COMPLETE_REQUEST_EXECUTION`, `COMPLETE_RESPONSE_SET`, and unverified observation opportunity and scientific coverage. The five synthetic Area rows exercised the accepted-row path. Temporary demonstration assets were removed. No real NASA credentials were accessed and no authenticated requests or observation downloads occurred.

## Review and release gates

- **Task 011B1-R.** Review the bounded plan, admission and manifest against the owner-accepted protocol. Hosted Linux verification for this candidate remains pending.
- **Task 011B1-B.** Add and independently verify a real HTTPS adapter with a strict DNS-through-EOF cancellation boundary, TLS verification and no proxy or authentication fallback. The current offline receiver detects a late return from its injected transport. It cannot cancel a blocked callback. Live execution remains disabled and requires separate explicit owner authorization.
- **Task 011B2.** Qualify the actual responses, including exact headers, encoding, native tokens, units, fill values, platform, collection, processing mode/build and provider failure signals. NOAA-21 remains conditional on exact standard-stream metadata. Daily delivery, native-file claims, real-world scientific accuracy and observation opportunity remain unverified.
- **Roadmap.** Reconcile `PLANS.md` later alongside the parallel application-backend roadmap changes.

## Candidate inventory

All paths below are new and unstaged. No tracked files were modified.

```text
backend/scientific_core/acquisition/__init__.py
backend/scientific_core/acquisition/__main__.py
backend/scientific_core/acquisition/csv_profiles.py
backend/scientific_core/acquisition/manifest.py
backend/scientific_core/acquisition/runner.py
backend/scientific_core/acquisition/scope.py
backend/scientific_core/acquisition/storage.py
backend/scientific_core/acquisition/transport.py
backend/tests/integration/test_firms_acquisition.py
docs/architecture/firms-historical-acquisition.md
evidence/test_reports/task-011b1-a-firms-acquisition.md
```
