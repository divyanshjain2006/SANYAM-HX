# Research prototype evidence

## Integrated application rehearsal

The verified application revision is `31435ac82b5b914dfe1d2cc47d2b1e98c4cc8c0d`.
PR #62 merged that exact tree with ordered parents
`bd91077b5c16ff07f43ea9e486e7af6b6f753013` and
`781abbfeae4bb79b917c7a3602a0fde7d2e8a06d`. All 27 approved file identities
and modes matched the approved integration revision
`751025abf69fd7d09a60798250d902691dc6c41d`.
[PR #62](https://github.com/divyanshjain2006/SANYAM-HX/pull/62) · [Closure evidence](https://github.com/divyanshjain2006/SANYAM-HX/issues/60#issuecomment-8307061627)

| Verification | Result |
| --- | --- |
| Hosted Foundation | 2,077 tests passed. 28 JavaScript vectors and formal OpenAPI validation passed. [Workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/53297198865) |
| Hosted Frontend | 341 tests passed. ESLint and production build passed. [Workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/53297198793) |
| Local integrated Chrome 159 | Six page walkthrough on the approved local synthetic API. Map selection and camera reset, configuration resolution, real HTTP 202 admission, worker execution, completed results, and evidence publication passed. |
| Persistence | A new API process serving the same SQLite database returned the completed run. Four candidate associations and six dispositions remained available, and the inspected publication was unchanged. |
| Accessibility sampled in Chrome | Visible forward and reverse keyboard focus at 320, 390 and 1440 CSS px. Settings returned focus on Escape. The Evidence run-ID field retained focus and verified input reference and SHA-256 copying matched exactly. |

A Research Studio keyboard submission currently returns focus to the document
body when its receipt appears. The monitoring control is still available.
VoiceOver speech verification remains pending. Historical Activity offers
planning and unavailable-data labels. The run counts above describe the fixed
synthetic bundle. No live satellite ingestion or hosted deployment was used.

## Reviewed scientific evidence

These package identifiers and SHA-256 values identify the manifest files
verified in the research evidence custody. Authorized reviewers can request
the evidence packages and their source register. Original restricted assets
and runtime artifacts retain their access controls.

| Package | Manifest SHA-256 | Reviewed scope |
| --- | --- | --- |
| RES-FINAL-01 reconciled | `5c720f4a257287559eb8e6d328c012600f40bdc603b064c65b455ea362d37a9f` | Primary evidence inventory, reproducibility and limitations across the seven methods and five platforms. |
| RES-FINAL-01-R | `16827eae855832aadd32247413928ee797606003272c56cbd50b23f90c5324c2` | Independent scientific reproducibility approval for bounded claims and retained evidence. |
| SCI-VAL-01 | `9727fc6d3a23708fc9a560e96c23a09880ed82c1736c97bd81c3215e54904ae5` | Seven-module validation matrix and independently checked synthetic demonstration. |
| SCI-INT-02 research handoff | `cb72fa4ffa7375935f12aa5b3032d30f7410f97954410a56fc412e8987aee684` | Bounded native centre-distance and scan-reference checks with explicit physical abstentions. |

The RES-FINAL-01 scientific replay passed 922 tests under Python 3.12.16 and
pytest 9.0.3 after scientific-core registration was corrected in the isolated
environment. The original 921-pass run with one OBS-001 child-process import
failure remains part of the evidence. Independent replays reproduce fixed
scientific quantities within the documented profiles. A scan-clock check
supplies representation evidence at the scan level; pixel integration times
still need producer evidence.

Expanded NOAA-20 and NOAA-21 Linux qualification remains pending. The
Suomi NPP runtime evidence is scoped to the previously tested source and
runtime, including the recorded zlib detached-signature limitation.
API-03 installed-host qualification is **NOT RUN**. Genuine native
association validation, pixel timing, physical measurement support and
valid non-detection remain unresolved. Grouped execution remains
default-off. Production deployment has not been completed.

## Verification commands

Use the tested application revision for a revision-specific reproduction.
Use one virtual environment per checkout and register the package after
moving a checkout. For Foundation verification, provision the approved
development lock and JavaScript contract tools.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip --isolated install --only-binary=:all: --require-hashes -r backend/requirements/development.lock
.venv/bin/python -B backend/scripts/install_scientific_core.py
.venv/bin/python -I -B backend/scripts/install_scientific_core.py --check
npm --prefix validation/contracts ci --include=dev --ignore-scripts --no-audit --no-fund
bash backend/scripts/verify.sh
```

The Foundation suite uses local fixtures and may bind IPv4 loopback.
`bash backend/scripts/verify_offline.sh` takes a clean committed revision
and an available Docker daemon, provisions Linux and runs verification
with OS-level network isolation.

```sh
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
npm --prefix frontend run lint
npm --prefix frontend run test
npm --prefix frontend run build
```

[Verification policy](requirements/testing-and-quality.md) · [Runtime and lockfile policy](../backend/requirements/README.md) · [Host qualification scope](../deployment/api03/README.md) · [Repository data and credentials rules](../AGENTS.md)
