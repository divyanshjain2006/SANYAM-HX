# Task 008 — Foundation verification record

## Local evidence

Working checkout was `feature/repository-foundation` at `28d1812` with prior
uncommitted foundation work. This is a worktree result. It does not certify
that GitHub Actions ran or that this worktree was a clean source snapshot.
CPython 3.12.16 in the repository venv, pip 26.2.2, Node 24.20.0, npm 11.19.0,
and Git 2.50.1 were observed on Intel macOS.

| Check | Status and evidence |
|---|---|
| Python development provisioning | Passed. Resolved 31 packages, hashed Mac and Linux wheel selections, installed the Mac selection from the trusted local wheelhouse and ran pip check. A Linux cross-target hash-locked download from the prepared wheelhouse also passed. Linux installation and execution in a container remain pending. |
| JavaScript provisioning | Passed. npm generated and consumed the lockfile for canonicalize 2.1.0 in validation/contracts. Scripts, audit and funding checks were disabled during install. |
| Pytest and Ruff | Passed. 40 pytest items, including 50 deterministic examples within one Hypothesis test and 11 upstream schema cases. Ruff lint and format checks passed. Branch-enabled coverage was 85% across verification code. There is no production coverage target. |
| Scientific schema | Passed Draft 2020-12 meta-schema, 38 local reference occurrences, 10 positive and 23 negative structural cases. The semantic graph checker rejected 13 corruptions. |
| Selected upstream schema tests | Passed 11 cases using Draft202012Validator. The official suite revision was e2a68a15cd490750fd6b95e604e4054d7d978d1f. Only the required validation group (7) and then-versus-else branch group (4) were used. Selected source URIs and MIT license are in validation/contracts/upstream. |
| Identity | Passed in each language. 14 positives and 7 rejection vectors, including six added numeric cases derived from RFC 8785 Appendix B. The scientific checks also cover replay, asset/file ordering, product versions and config identity. Recipes were unchanged. |
| API | The OpenAPI Spec Validator CLI returned OK and the local-URI-only OpenAPI 3.1 entry point passed (exit 0). The API checker covered 297 local reference occurrences, 16 operations, 26 exchanges and eight rejecting mutations. Common schema and API bytes were unchanged. Runtime HTTP and generated-client behavior are outside this result. |
| Repository guard | Passed HEAD and the real index with 120 paths each. An isolated temporary index and object store representing the candidate checkout, including the untracked Task 005–008 files, passed 173 paths with no violations. Synthetic tests exercised forbidden paths, credential markers, the documented-example exception and index-vs-worktree behavior. An initial scan failed on a placeholder in the SKH Markdown. The amended guard recognizes that line only for the existing pinned file bytes. No raw token value is logged. |
| Workflow static checks | Passed YAML parsing and assertions for triggers, read-only scope, checked-out action pin, credential persistence and runner deadline. Both Bash entry points passed syntax checks. |
| Linux runtime verifier on Mac | Expected failure (exit 1). Python and Node were in range and the repository venv isolated. Darwin falls outside the execution target. |
| Docker OS isolation | Blocked (preflight exit 3). The Mac had no usable Docker daemon or alternative installed container runtime. No isolated Linux test was executed. |
| Hosted CI | Prepared, unexecuted. Requires owner-authorized execution on a committed revision. |
| Scientific validation and later tools | Numerical geometry, live datasets, independent scientific accuracy, generated client compatibility, performance benchmarks and formal runtime HTTP tests were not executed. None were counted as passes or skips of existing automated tests. |

## Commands

Approved package resolution followed the [lock-generation procedure](../../backend/requirements/README.md). The pip install below used hashes from the selected Mac and Linux wheel bytes. The local downloaded wheels are intentionally outside Git.

```sh
.venv/bin/python -m pip --isolated --disable-pip-version-check install --no-index --find-links=/private/tmp/sanyam-008-wheels/mac --require-hashes --only-binary=:all: -r backend/requirements/development.lock
npm --prefix validation/contracts ci --ignore-scripts --no-audit --no-fund --registry=https://registry.npmjs.org
.venv/bin/python -m openapi_spec_validator contracts/api/v1/openapi.json
bash backend/scripts/verify.sh
bash -n backend/scripts/verify.sh backend/scripts/verify_offline.sh
.venv/bin/python -B backend/scripts/verify_environment.py
bash backend/scripts/verify_offline.sh
git diff --check
```

To repeat the candidate snapshot guard without changing the repository's
index or object store:

```sh
(
  set -e
  QA_TEMP="$(mktemp -d)"
  mkdir "$QA_TEMP/objects"
  export GIT_OBJECT_DIRECTORY="$QA_TEMP/objects"
  export GIT_ALTERNATE_OBJECT_DIRECTORIES="$(git rev-parse --show-toplevel)/.git/objects"
  export GIT_INDEX_FILE="$QA_TEMP/index"
  git read-tree HEAD
  git add -A -- .
  .venv/bin/python -B backend/scripts/check_repository.py --staged
)
```

The test entry point runs pip check, Ruff, the local-only OpenAPI check,
pytest with coverage, and npm test. Hash-verified compatibility selections
and Python transitive pins are in the lockfile. Key versions were pytest
9.0.3, pytest-cov 7.1.0, Hypothesis 6.170.33, Ruff 0.17.6, jsonschema
4.26.0, jsonschema-path 0.5.0, referencing 0.37.0, rfc8785 0.1.4,
openapi-spec-validator 0.9.0 and canonicalize 2.1.0.

The checkout workflow pin was checked with
`git ls-remote https://github.com/actions/checkout.git 'refs/tags/v6.0.3*'`.
The annotated tag peeled to `df4cb1c069e1874edd31b4311f1884172cec0e10`.
No credentials, satellite data or workflows were provisioned on hosted
infrastructure during this task. [Checkout release](https://github.com/actions/checkout/releases/tag/v6.0.3) ·
[OpenAPI validator](https://pypi.org/project/openapi-spec-validator/0.9.0/) ·
[RFC 8785 Appendix B](https://www.rfc-editor.org/rfc/rfc8785.html#appendix-B)

## Task 004 closure

The original report confirms Linux x86-64, vscode UID 1000, Python 3.12.11,
Node 24.23.0, npm 11.21.3, Git 2.50.1, isolated repository venv and exit 0
at commit `2a9dddf`. The attempted `unshare` failed with Operation not
permitted. No historical resolved image digest, feature revision or
contemporaneous clean-checkout attestation is present. Both Task 004 and
Task 008 remain open. Review a network-isolated run before treating Linux
CI as verified, and seek an explicit owner exception or supporting evidence
for missing historical Codespaces metadata. [Original report](task-004-codespaces.txt) ·
[ADR addendum](../../docs/decisions/0001-development-environment.md)

## Task 008B-B — Hosted read-only Ruff failure

The owner reported that [hosted run 48095562815](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48095562815)
at commit `84f9fb58c39d5847a04b4c99420d81a1ffc82c1c` built the image,
installed the locked dependencies, started the non-root isolated container
and passed its runtime check. Ruff then failed to initialize
`/work/.ruff_cache` on the read-only filesystem and exited 2.
The job logs were unavailable through this session's web tool.
The owner's Codespaces result separately records 48 tests, 86% coverage
and passing contract/identity checks. Docker was unavailable there.

Both Ruff invocations in `backend/scripts/verify.sh` now use `--no-cache`.
Their existing check modes and exit propagation are intact. The Docker
wrapper, Dockerfile, workflow and pytest execution gate are unchanged.
The container still uses `--network none`, `--read-only`, `--pull never`,
a non-root user, dropped capabilities and no-new-privileges, with no host
mounts. No dependency or contract was changed.

### Filesystem review

| Step | Write behavior during isolated execution |
|---|---|
| Checkout, Git blob scans and image provisioning | Host or image build phase. The snapshot reads installed runtimes and `.venv/pyvenv.cfg`. pip check inspects installed metadata without installing packages. |
| Ruff lint and format | Both use `--no-cache`. Format runs in check mode. |
| Contract and identity validation | Read checked-in schemas, fixtures and installed modules. Python bytecode writes are disabled for the runner and child processes. |
| Pytest, coverage and Hypothesis | The pytest cache provider is disabled. Test workspaces and temporary Git repositories use the system temporary directory. Coverage uses `/tmp/.coverage`. Hypothesis storage uses `${TMPDIR:-/tmp}/sanyam-hypothesis`. |
| npm test | Runs the provisioned local identity test. npm cache/logs use `/tmp/npm-cache`. |

The isolated container's writable `/tmp` must remain available. Future
tests and tools need to direct new writes there. This review found no other
current step configured to write into the snapshot.

### Local regression

With Ruff 0.17.6 on Intel macOS, both original Ruff invocations exited 2
when `RUFF_CACHE_DIR` named a regular file. This reproduces cache
initialization failure under an unusable cache path. The local error
was `ENOTDIR`, while the hosted error was `EROFS`.

From the repository root, repeat the focused regression using the full
verification entry point:

```sh
probe_dir="$(mktemp -d)"
touch "$probe_dir/blocked-cache"
RUFF_CACHE_DIR="$probe_dir/blocked-cache" \
  COVERAGE_FILE="$probe_dir/.coverage" \
  NPM_CONFIG_CACHE="$probe_dir/npm-cache" \
  TMPDIR="$probe_dir" \
  bash backend/scripts/verify.sh
```

The complete suite exited 0 with the blocked cache still in place.
On Python 3.12.16 and Node 24.20.0, 48 Pytest tests passed with no skips
and 86% branch-enabled verification-code coverage. This included the
five actual-execution gate cases. Scientific schema and formal OpenAPI
validation passed. Python and JavaScript passed 21 identity vectors each.
The HEAD and index guards each scanned 175 paths with zero violations.

A separate failing Python fixture produced a lint error and a formatting
error. With caching disabled, each command returned 1 and the
`bash -e` probe stopped before its next command. Shell syntax and
`git diff --check` passed. This local cache regression does not establish
Docker or network-isolation success. Task 008 remains open until the
corrected committed revision passes the hosted network-isolated job.
