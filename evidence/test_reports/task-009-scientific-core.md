# Task 009 scientific core verification

**Review status** Pending owner review, Codespaces execution and hosted Linux
network-isolated verification of the committed Task 009 revision.

## Workspace and runtime

The initial checkout at `/Users/salonij/Documents/GitHub/SANYAM-HX` was clean on
`feature/task-009-scientific-core` at
`3b3350904f5bbb519b23dced958252471bfe1b05`. The foundation ancestry check passed.
The separate Antigravity worktree showed `feature/task-010-frontend`. This
verification used the backend checkout.

Local runtime was Darwin 25.6.0 x86-64, CPython 3.12.16 in the isolated repository
venv, Node.js 24.20.0, npm 11.19.0, Git 2.50.1 and pip 26.2.2. The test stack
used pytest 9.0.3, pytest-cov 7.1.0, coverage 7.18.0, Hypothesis 6.170.33, Ruff
0.17.6, OpenAPI Spec Validator 0.9.0 and canonicalize 2.1.0.

## Local verification

```sh
.venv/bin/python -B backend/scripts/install_scientific_core.py
COVERAGE_FILE=/private/tmp/sanyam-task009.coverage bash backend/scripts/verify.sh
git diff --check
git diff --exit-code HEAD -- contracts frontend research PLANS.md .github/workflows
```

These checks exited 0. The full suite recorded **133 passes** (85 Task 009 and
48 foundation), zero failures and zero skips. Coverage with branch measurement
enabled was **90% scientific core** and **84% verification code**. Pytest also
ran CLI subprocesses with Python isolated mode from outside the repository.
Those subprocesses exercised the entry point independently of in-process
coverage instrumentation.

| Check | Result |
| --- | --- |
| Scientific contract | Draft 2020-12 meta-schema, 38 local references, 10 positive and 23 negative structural cases passed. |
| Independent identity suite | Python and JavaScript each passed 21 vectors. Production parsing and canonical bytes also passed all 21 vectors, including the seven rejection cases. |
| Production identity and graph | Checked published fixture identities, a deterministic recipe and UUIDv4 attempt distinction. The six observations, six candidate associations, six dispositions, native records and linked artifact bytes passed. |
| Independent semantic suite | Rejected 13 corrupted graph variants. Replay, overlapping queries, ordering, revisions and time boundaries passed. |
| Production scientific invariants | Exercised distinct coincident observations, exact replay and conflicting projections, immutable nested values and artifact bytes, valid zero FRP, native confidence and timestamp precision, polarity and run-scoped evidence, many-to-many outcomes, null probabilities and different disposition states. |
| API contracts | Formal OpenAPI validation with local references passed. 16 operation IDs, 297 reference occurrences, 26 synthetic exchanges and eight rejecting mutations checked. |
| Repository policy and lint | 176 HEAD and 176 index paths scanned with zero violations. Ruff lint and format checks passed. The HEAD and index scans covered the foundation revision. |

The CLI subprocess cases returned 0 for `schema-version`, `validate-synthetic`,
`validate-observation PATH`, `validate-config PATH` and `sha256 PATH`. Invalid
input, invalid usage and missing files returned 1, 2 and 3 respectively with
structured diagnostics.

## Independent runtime dependency installation

The already available Task 008 wheels supplied the new seven-package lock.
Installation in a fresh temporary virtual environment used `--no-index` and
`--require-hashes` and exited 0. No application or test dependencies were added
to that environment. The exact commands were run from the repository root
and the temporary environment was removed after the check.

```sh
runtime_env=$(mktemp -d /private/tmp/sanyam-task009-runtime.XXXXXX)
.venv/bin/python -B -m venv "$runtime_env"
"$runtime_env/bin/python" -B -m pip --isolated --disable-pip-version-check install \
  --no-index --no-cache-dir --find-links=/private/tmp/sanyam-008-wheels/mac \
  --only-binary=:all: --require-hashes -r backend/requirements/scientific-core.lock
"$runtime_env/bin/python" -B -m pip --isolated --disable-pip-version-check check
"$runtime_env/bin/python" -B backend/scripts/install_scientific_core.py
cd /private/tmp
"$runtime_env/bin/python" -I -B -m scientific_core validate-synthetic
"$runtime_env/bin/python" -I -B -m scientific_core schema-version
```

From the repository root, the Linux lock also selected seven existing
hash-verified wheels for CPython 3.12 x86-64. This check ran on macOS.

```sh
runtime_wheels=$(mktemp -d /private/tmp/sanyam-task009-linux-wheels.XXXXXX)
.venv/bin/python -B -m pip --isolated --disable-pip-version-check download \
  --no-index --no-cache-dir --find-links=/private/tmp/sanyam-008-wheels/linux \
  --only-binary=:all: --require-hashes \
  --platform manylinux_2_17_x86_64 --platform manylinux2014_x86_64 \
  --implementation cp --python-version 3.12 --abi cp312 \
  --dest "$runtime_wheels" -r backend/requirements/scientific-core.lock
```

## Pending verification

`.venv/bin/python -B backend/scripts/verify_environment.py` exited 1 on the Mac
because the configured execution target is Linux x86-64. The local command
confirmed the isolated venv and compatible toolchain. The local
`bash backend/scripts/verify_offline.sh` exited 3 because Docker was
unavailable. No Task 009 hosted run was executed.

The scientific verification archive now includes `backend/scientific_core/`.
The Docker image provisions the checkout-backed import before read-only
execution. The workflow retains network isolation, non-root execution, no
host mounts, dropped capabilities, no new privileges and the actual-test gate.
Record the successful Codespaces and hosted commands for the committed
revision before closing the task.

The results verify contracts, synthetic record semantics and software
behavior. Product qualification, geometry topology and numerical validation,
candidate search completeness, radius and tolerance decisions, and real-data
scientific validation remain pending.

[Runtime and test commands](../../backend/scientific_core/README.md)
