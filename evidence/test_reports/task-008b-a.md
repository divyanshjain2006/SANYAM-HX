# Task 008B-A — Foundation closure and pre-commit audit

## Checkout and readiness

Audited `feature/repository-foundation` at `28d1812b1d78db82bc9c7c14a9f49b034bc38938`.
Before corrections there were four modified tracked files, 53 untracked
files and no staged files. The proposed payload below contains **60 files**
after corrections, including this evidence. The five modified tracked files
are `.gitignore`, `PLANS.md`, `README.md`, `backend/requirements/README.md`
and `docs/decisions/0001-development-environment.md`. The other 55 are new.
No Task 009 or 010 production work is included.

Ignored worktree files consist of the repository venv, validation
`node_modules`, coverage, Ruff and Hypothesis caches, and Python bytecode.
The Hypothesis cache was generated locally and self-ignored by its own
generated ignore file. It now has an explicit repository ignore and guard.
No unexpected nonignored artifact, credential path or data file was found
in the candidate payload. No real credentials were opened or displayed.
The scanner is deliberately narrow and a pass is not a full secret audit.
No unnecessary direct development dependency was identified. Pydantic and
related packages enter through the OpenAPI verifier only. No runtime package
or lock version changed. The 38 requirements, scientific schema, API
contract, original synthetic observation artifacts and research sources are
unchanged. Deployment, real-product qualification and generated-client
compatibility remain separate.

## Security policy audited

- Normal tracked-blob limit is **524,288 bytes** (512 KiB). The sole configured
  research exception is `research/references/SKH_MASTER_Documentation.md`,
  **683,427 bytes**, SHA-256
  `6161ddbc3a80fa29fbe62c33fdcbdb5ade1be269ee038335263ebc6a23ffe71d`.
  No size limit or allowed bytes changed. The amended scanner checks exact
  size before reading the blob. The example assignment on line 2627 is
  exempt only for that exact path and matching bytes, and only for the
  recognized placeholder shape. Other lines and the private-key matcher
  still run. Synthetic regressions exercised a separate private-key finding,
  a second size-exempt file with identical bytes and an unexpected size.
- Credential and local-file paths are case-folded by the guard. It blocks
  `.env` and `.env.*` except `.env.example`; `.netrc`, `.netrc.local`,
  `_netrc`, `.urs_cookies*`, `.earthdata`, `.earthdata-token*`,
  `earthdata-token*`, `firms-token*`, `firms-key*`,
  `service-account*.json`, `tokens.local.json`, `*.token`, `*.token.json`,
  `.npmrc`, `.npmrc.local`, `.pypirc`, `pip.conf.local`, and
  `*.pem`, `*.key`, `*.p12`, `*.pfx`. It also blocks files inside
  `.credentials`, `.secrets`, `.earthdata`, `.venv`, `venv`, `env`,
  `.conda`, `node_modules`, `__pycache__` and `.hypothesis` directories,
  plus `pyvenv.cfg` and `.coverage` files.
- Prohibited trees are `datasets/{raw,processed,standardized,downloads,reference,cache}/`,
  `validation/reference_data/`, `results/` and `evidence/processing_logs/`,
  with an exception for empty `.gitkeep` placeholders. Other blocked paths
  include DB/SQLite files and their WAL, SHM and journal sidecars, Zarr paths
  and `hdf`, `hdf4`, `hdf5`, `h5`, `he5`, `hdf-eos`, `nc`,
  `nc4`, `tif`, `tiff`, `gpkg` and `parquet` files, including
  `gz`, `zip`, `bz2` and `xz` compound suffixes.
- Content patterns catch private-key PEM begin markers and case-insensitive
  start-of-line assignments to `NASA_FIRMS_MAP_KEY` or `EARTHDATA_TOKEN`,
  with optional whitespace, `export` and quote, followed by at least eight
  characters in `[A-Za-z0-9_./+=-]`. Matched values are not printed.
  Unrecognized or encoded secrets and historical blobs outside the selected
  HEAD/index are outside this check.
- CI uses only `contents: read`, disables checkout credential persistence
  and does not reference repository secrets. Its sole external action is
  `actions/checkout@df4cb1c069e1874edd31b4311f1884172cec0e10` (v6.0.3, verified
  in Task 008). Ordinary pull requests trigger it. Push uses `feature/**`
  and the other declared branch patterns. The current branch matches.
- Python inputs are in `backend/requirements/development.in`. The lock
  contains 31 exact version pins with SHA-256 hashes for selected CPython
  3.12 wheels on Intel macOS and Linux x86-64. Install using
  `--require-hashes --only-binary=:all:`. npm uses its validation-only v3
  lock and `npm ci --ignore-scripts`, with canonicalize 2.1.0 and recorded
  SHA-512 integrity. Dependency checks passed locally. Docker specifies
  Python 3.12.16 and Node 24.20.0 via versioned base tags. Image digests and
  Debian packages must be recorded from actual provisioning. Package
  locking does not make the container image bitwise reproducible.

## Corrections and verification

The prior pytest command could report success with `PYTEST_ADDOPTS=--collect-only`.
The local/offline entry point clears ambient pytest and runtime injection
options, explicitly selects offline tests and rejects a run with zero passes,
skips or expected failures. Regression tests covered passing, failed,
collection-only, skipped and xfailed child pytest processes. Docker now
calls the verifier explicitly and checks that its snapshot user is non-root.
This does not bypass the requirement to run Docker on an authorized host.

`PYTEST_ADDOPTS=--collect-only bash backend/scripts/verify.sh` exited 0 with
**48 tests actually passed**, no skips, and **86% branch-enabled verification
code coverage**. macOS x86-64 used Python 3.12.16, pip 26.2.2, Node 24.20.0,
npm 11.19.0 and Git 2.50.1. pytest was 9.0.3, pytest-cov 7.1.0, Hypothesis
6.170.33, Ruff 0.17.6, coverage 7.18.0, jsonschema 4.26.0, jsonschema-path
0.5.0, referencing 0.37.0, rfc8785 0.1.4, openapi-spec-validator 0.9.0 and
canonicalize 2.1.0. No additional tools were installed.

The entry point passed Ruff lint/format, pip check, formal OpenAPI, and
both security scans against 120 HEAD paths and 120 real-index paths.
Scientific validation resolved 38 references, passed 10 positive and 23
negative contract cases plus 11 selected upstream tests, and rejected 13
graph mutations. Both identity implementations passed 21 vectors. The API
checker resolved 297 references, verified 16 operation IDs and 26 mock
exchanges, and rejected eight mutations. Shell syntax, Git diff and unchanged
source hashes passed. An isolated index/object-store scan of the explicit
candidate inventory passed **175 paths** with zero violations.

Additional executed commands:

```sh
bash -n backend/scripts/verify.sh backend/scripts/verify_offline.sh
.venv/bin/python -I -B /private/tmp/sanyam-008b-docker-probe.py
.venv/bin/python -B backend/scripts/verify_environment.py
bash backend/scripts/verify_offline.sh
git diff --check
git diff --cached --exit-code
git diff --exit-code -- research/references
```

The temporary probe used fake Git and Docker executables. It verified
build failure 17 and container failure 29 propagated, and a simulated
successful run returned 0 with the expected isolation flags and verifier
entry point. It did not test Docker itself. The actual isolation wrapper
was blocked at exit 3 because Docker was unavailable. The platform verifier
correctly exited 1 for Darwin. Neither a hosted workflow, an isolated Linux
run, nor independent scientific validation took place.

## Owner disposition

| Task | Ready to review or accept | Decisions or evidence still needed |
|---|---|---|
| 004 Environment | Historical Codespaces runtime pass reviewed | Supply historical clean-checkout and image/feature metadata or authorize an explicit waiver. Run the approved isolated Linux check and review new Codespaces evidence as needed. |
| 005 Scientific requirements | Traceable requirements draft is ready | Approve scope and decide outstanding science policies. Method accuracy still requires independent validation. |
| 006 Scientific schema | Versioned draft and fixtures are ready | Approve identity, precision, missing-data and geometry semantics. Real product qualification and numerical geometry validation are separate. |
| 006B Verification | Local schema and cross-language evidence are ready | Accept the evidence scope. Repeat on the target Linux build through hosted CI or authorized Codespaces. |
| 007 API | Formal static OpenAPI and fixture checks are ready | Approve the transport and acceptance rules. Generated client and actual HTTP behavior remain deferred. |
| 008 Testing and security | Local infrastructure and guard evidence are ready | Approve size/placeholder policy and hosted run. Require a successful committed Linux CI and OS-isolation result before closure. |

No task or ADR was marked accepted.

## Proposed commits and exact staging inventory

After reviewing the diff, run only one group below at a time from the repository root. Require the stage to contain exactly that group's paths before committing. Do not push intermediate groups. The published tip needs the complete review set.

```sh
git status --short --branch
git diff --cached --name-status
```

The stage check after each group is:

```sh
git diff --cached --name-status
git diff --cached --check
.venv/bin/python -B backend/scripts/check_repository.py --staged
```

### Scientific requirements and source audit (12 files)

```sh
git add -- \
  docs/decisions/open_questions.md \
  docs/decisions/scientific_decision_register.md \
  docs/requirements/acceptance_criteria.md \
  docs/requirements/functional_requirements.md \
  docs/requirements/non_functional_requirements.md \
  docs/requirements/requirements_traceability.csv \
  docs/requirements/scientific_requirements.md \
  docs/requirements/scope_and_priorities.md \
  docs/requirements/software_requirements.md \
  docs/requirements/user_requirements.md \
  research/research_notes/research_audit.md \
  research/research_notes/source_inventory.md
```

### Scientific and API contracts (14 files)

```sh
git add -- \
  contracts/api/v1/openapi.json \
  contracts/examples/synthetic_api_v1.json \
  contracts/examples/synthetic_observation_artifacts.json \
  contracts/examples/synthetic_observation_bundle.json \
  contracts/schemas/common_observation_0.1.0.schema.json \
  docs/api/v1.md \
  docs/architecture/api-interface.md \
  docs/architecture/common-observation-schema.md \
  docs/architecture/observation-source-mappings.md \
  docs/decisions/0002-common-observation-schema.md \
  docs/decisions/0003-shared-api-contract.md \
  docs/requirements/api-contract-acceptance.md \
  docs/requirements/observation-schema-acceptance.md \
  evidence/test_reports/task-006b.md
```

### Verification, CI and foundation review evidence (34 files)

```sh
git add -- \
  .github/workflows/verification.yml \
  .gitignore \
  PLANS.md \
  README.md \
  backend/requirements/README.md \
  backend/requirements/development.in \
  backend/requirements/development.lock \
  backend/scripts/check_repository.py \
  backend/scripts/lock_development.py \
  backend/scripts/verify.sh \
  backend/scripts/verify_offline.sh \
  backend/tests/conftest.py \
  backend/tests/integration/test_contracts.py \
  backend/tests/integration/test_json_schema_upstream.py \
  backend/tests/integration/test_offline_gate.py \
  backend/tests/scientific/test_identity_properties.py \
  backend/tests/unit/test_environment.py \
  backend/tests/unit/test_repository_policy.py \
  contracts/api/v1/check_examples.py \
  docs/decisions/0001-development-environment.md \
  docs/requirements/testing-and-quality.md \
  evidence/test_reports/task-008.md \
  evidence/test_reports/task-008b-a.md \
  pyproject.toml \
  validation/contracts/Dockerfile.offline \
  validation/contracts/conformance.py \
  validation/contracts/identity_vectors.cjs \
  validation/contracts/identity_vectors.json \
  validation/contracts/identity_vectors.py \
  validation/contracts/package-lock.json \
  validation/contracts/package.json \
  validation/contracts/scientific_invariants.py \
  validation/contracts/upstream/LICENSE.JSON-Schema-Test-Suite \
  validation/contracts/upstream/draft2020-12-subset.json
```

## Owner execution steps

After all three reviewed commits are made and the working tree is clean,
publish the exact branch without forcing history:

```sh
git push --set-upstream origin HEAD:refs/heads/feature/repository-foundation
```

In Codespaces, open the pushed branch and verify the expected SHA and
workspace user before running the suite. Only provision packages with
approved access:

```sh
git rev-parse HEAD
git status --porcelain
id -un
test "$(id -u)" -ne 0
python3 --version
node --version
python3 -m venv .venv
.venv/bin/python -m pip --isolated install --only-binary=:all: --require-hashes -r backend/requirements/development.lock
npm --prefix validation/contracts ci --include=dev --ignore-scripts --no-audit --no-fund
.venv/bin/python -B backend/scripts/verify_environment.py
bash backend/scripts/verify.sh
```

If Docker is available and approved, run the committed snapshot using
`bash backend/scripts/verify_offline.sh`. It uses a clean commit archive,
installs dependencies during build, prints Linux image identity and uses
`--network none --pull never` with no mounts. Capture the actual runtime,
image ID, command and result. If the preflight is blocked, use the prepared
hosted job. A normal Codespaces run is not isolation evidence.

For hosted CI, the push or an ordinary PR triggers the workflow. On the
authorized GitHub CLI session for this repository:

```sh
git rev-parse HEAD
gh run list --workflow verification.yml --branch feature/repository-foundation --event push --commit "$(git rev-parse HEAD)" --limit 5
printf "Workflow run ID: "
read -r FOUNDATION_RUN_ID
gh run watch "$FOUNDATION_RUN_ID" --exit-status
gh run view "$FOUNDATION_RUN_ID" --log
```

Paste the matching run ID at the read prompt. For a pull request, select
its run in GitHub Actions and verify the tested PR merge revision and
source change before recording a result. Final acceptance requires
reviewing the hosted result for the intended revision, retaining isolation
output, and recording approved owner dispositions. No command here was
run against GitHub during Task 008B-A.
