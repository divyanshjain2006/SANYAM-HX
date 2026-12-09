# Task 009F scientific core corrections

**Task 009F status at the time of verification.** Unicode ordering was pending
owner disposition. See [Task 009F2 closure](#task-009f2-closure) for its
subsequent acceptance and the remaining verification gates.

## Workspace and original findings

The Task 009 checkout was `/Users/salonij/Documents/GitHub/SANYAM-HX` on
`feature/task-009-scientific-core`. HEAD was the approved foundation
`3b3350904f5bbb519b23dced958252471bfe1b05` and its ancestry check exited 0.
The five modified and 21 untracked Task 009 files were present. The separate
frontend worktree was outside implementation scope.

The inventory below preserves the Task 009R file and line locations. The
focused probes were repeated before editing, using the repository fixtures
and in-memory mutations.

| ID | Severity and original location | Reproduction, root cause and consequence | Disposition and regression |
| --- | --- | --- | --- |
| 009F-01 | P1 · `backend/scientific_core/fixtures.py:54–61` | Replacing the first fixture CSV ordinal `1` with `1.0` raised an unhandled Python indexing error. Replacing it with `1.00000000000000001` was admitted under the same source record ID. Binary64 parsing discarded evidence of fractional input and the loader used a float as a row index. | **RESOLVED.** The strict parser checks the literal's exact integrality before conversion and retains a marker when a fractional token would round to an integer. The schema validator rejects that marker for integer fields. The source-ID helper validates the applicable locator before hashing. The fixture loader indexes only an admitted ordinal and supports the documented one-member fixture dialect. The regression module covers the two original inputs, exponent forms, integer bounds, underflow, invalid structures, and bad fixture row, member and dialect references. |
| 009F-02 | P1 · `backend/scientific_core/identity.py:134–138` | U+E000 and U+10000 sort in different orders by Unicode scalar value and UTF-16 code units. The accepted configuration was assigned different IDs using two language defaults. RFC 8785 preserves array order. | **BLOCKED_BY_OWNER_DECISION.** Production ordering and the authoritative specification are unchanged. Five positive and two rejection vectors were prepared and independently checked in Python and JavaScript. Approval and compatibility conditions are below. |
| 009F-03 | P1 · `backend/scientific_core/graph.py:406–430` | A caller-owned artifact mapping mutated the payload during lookup. The result contained an unchecked schema version. Calling `Record.__init__` on a published record also replaced its projection, leaving the bundle data and index inconsistent. | **RESOLVED.** Record, bundle and configuration construction use detached JSON trees. The exact bundle snapshot is used for schema admission, indexing, link validation and freezing. The bundle snapshots immutable byte values and only exposes state after checks pass. Reinitialization is rejected. Regression tests mutate caller data during artifact resolution and record validation, mutate detached data, and verify failed publication and reinitialization diagnostics. |
| 009F-04 | P1 · `backend/scientific_core/graph.py:199–215` | An edge was admitted as `ELIGIBLE` with a 10 m² intersection and 500 m separation. The policy gate considered positive area without checking the supplied separation for consistency. The approved semantics require zero separation for intersecting polygons. | **RESOLVED.** Candidate admission rejects positive intersection with positive separation when both metrics are supplied. The whole-graph regression rejects the original pair of values and accepts zero separation. No geometric calculation is introduced. |
| 009F-05 | P2 · `backend/scientific_core/semantics.py:29–39` | A reason at `/acquistion` was accepted. A missing dictionary key and an explicit null were both seen as `None`. A free-form field named `missing_reasons` could also be mistaken for a nested model. | **RESOLVED.** Omitted targets must name a property in the applicable local schema. Explicit nulls retain their original requirements and measurements retain their own reason scope. Regressions cover misspellings, nested optional omissions, unavailable parents, nested ownership and opaque execution parameters. |
| 009F-06 | P2 · `backend/scripts/install_scientific_core.py:11–16` | Simulated registrations for two worktrees and a relocation wrote the same venv path file. The last registration won. The old verifier did not check package origin. | **RESOLVED.** The scientific verifier now runs a read-only preflight in isolated Python mode before testing. It checks the import origin and authoritative schema path. Use one venv per worktree and re-register after relocation. Regressions reject a missing package, wrong checkout and wrong contract path and exercise the real preflight outside the repository. |

The corrections keep the original observation and sidecar bytes, identity vectors,
scientific schema and OpenAPI contract unchanged. Production parsing preserves
binary64 behavior for general JSON numbers. Lexically exact admission of
source indices requires parsing the original JSON text. An already-rounded
float cannot supply its original lexical precision.

## Unicode compatibility and proposed owner amendment

The affected fields are the string members of
`native_confidence_filters[*].value` under `operator=IN_SET`. Descriptor IDs
and allowed geometry quality labels are ASCII. Confidence-filter objects
continue to be sorted by their RFC 8785 canonical bytes. JSON object-property
ordering stays under RFC 8785. Neither rule is replaced by the proposed
array-member comparator.

The checked-in synthetic observation and API examples have no `IN_SET` inputs.
The approved configurations reproduced these existing identities before changes.

- `config:917313a9f44f78ec17254a50893900bc9165465195566da3b8113ede8a8fa4ca`
- `config:f4ada6b69bb6ffa7455f8f9ac44e4032847d75af14076640645d7b0b7e7954ed`

For the review's U+E000 and U+10000 input, current Python and the proposed
comparator both gave `config:4d583693298ad66247e4c2202170407fa59e1848300e3dfdd779b89aae6ff3b2`.
JavaScript UTF-16 ordering gave
`config:dc6c79387c073794451c95ad93b15361d7ce0044a5752c298b1e07dbad0832ec`.
This is a clarification of unspecified behavior for the observed repository
and current Python IDs. An externally persisted ID derived from the other
ordering could change. The repository cannot establish whether such IDs exist.
Before approving the clarification as version 1, confirm whether affected IDs
were published. If they were, retain those published identities with their
original provenance and approve a distinct, versioned identity policy and
explicit lineage for newly derived IDs. Never silently rehash an existing
configuration or its dependent runs.

Proposed text to insert immediately after the identity recipe table in
`docs/architecture/common-observation-schema.md`, subject to owner approval.

> Sort categorical value sets lexicographically by the numeric Unicode code
> point of each successive scalar value. If one string is a prefix of another,
> put the shorter string first. Reject duplicate values and invalid Unicode
> before hashing. Preserve distinct encodings and apply no Unicode
> normalization, locale-sensitive collation, case folding or accent removal.
> This comparator governs categorical array elements only. Sort confidence
> filter objects by their RFC 8785 canonical bytes, and retain RFC 8785
> object-property ordering.

On approval, replace the last section's pending categorical-order sentence
with a reference to this rule. The proposal vectors include ASCII, accented
and canonically equivalent encodings, non-Latin scripts, supplementary-plane
and private-use characters, reversed category and filter order, duplicates,
and an unpaired surrogate. The expected positive bytes were constructed with
explicit category orders and ASCII property names, then independently
compared with RFC 8785 output in Python and JavaScript. Each positive digest
is fixed. The Python cases also check current production IDs. The existing
21-vector suites remain separate.

## Scientific and operational limits

The footprint correction verifies internal consistency of supplied metrics.
It conveys no numerical footprint, geometry topology, or real-data validation.
Native source qualification, numerical radii and tolerances, search
completeness, and downstream scientific validation remain separately gated.

The scientific snapshot already archives all of `backend/scientific_core/`,
`backend/tests/`, `backend/scripts/`, `contracts/`, and
`validation/contracts/`. This includes both new regression modules and the
new proposal vectors. The checkout preflight reads paths in isolated mode
with bytecode disabled. The new JavaScript check reads only local locked
assets. The image and workflow settings retain non-root execution,
network isolation, no implicit pull during execution, a read-only root,
no host mounts, dropped capabilities, no new privileges, and the
actual-test-execution gate.

## Verification run

The final full run used Darwin x86-64, Python 3.12.16, Node.js 24.20.0, and npm
11.19.0. The isolated venv was already provisioned. The final run exited 0
with **178 passes**. It included all 48 foundation tests and all 85 previous
production tests, plus 45 cases added during Task 009F. There were zero
failures, skips, or deselections. Coverage with branch measurement enabled was
**91% production** and **84% verification code**. Subprocess CLI checks are
separate from the in-process coverage measurement.

```sh
set -eu
task009f_tmp=$(mktemp -d /private/tmp/sanyam-task009f-suite.XXXXXX)
trap 'rm -rf -- "$task009f_tmp"' EXIT
export GIT_OPTIONAL_LOCKS=0 TMPDIR="$task009f_tmp" COVERAGE_FILE="$task009f_tmp/.coverage" NPM_CONFIG_CACHE="$task009f_tmp/npm"
bash backend/scripts/verify.sh
```

The run passed Ruff lint and format, dependency consistency, 176 HEAD and
176 index path checks, formal OpenAPI validation, 38 scientific schema
reference resolutions, 10 positive and 23 negative scientific schema cases,
13 independent graph corruptions, and the foundation Python and JavaScript
identity suites with 21 vectors each. Python and JavaScript also each passed
all seven proposal vectors. The checks establish contract and software
behavior on synthetic inputs.

The package preflight and both CLI smoke commands exited 0 from outside the
checkout. The CLI reported schema `0.1.0` and validated a synthetic bundle with
six observations and six associations.

```sh
repo_python="$PWD/.venv/bin/python"
repo_installer="$PWD/backend/scripts/install_scientific_core.py"
cd /private/tmp
"$repo_python" -I -B "$repo_installer" --check
"$repo_python" -I -B -m scientific_core schema-version
"$repo_python" -I -B -m scientific_core validate-synthetic
```

The original Task 008 wheel cache was unavailable, so a fresh installation
from locked wheels was not repeated. A temporary isolated venv copied only
the seven installed runtime distributions after checking the installed
versions, available per-file RECORD hashes and matching complete lock lines
in the scientific and development locks. The copy excluded generated
bytecode and the unrelated installed `jsonschema` command wrapper. The
temporary runtime contained attrs 26.1.0, jsonschema 4.26.0,
jsonschema-specifications 2025.9.1, referencing 0.37.0, rfc8785 0.1.4,
rpds-py 2026.9.1 and typing-extensions 4.16.0. It passed the following
commands before removal. The package and its lock entries required no
dependency changes.

```sh
"$task009f_runtime/bin/python" -I -B -m pip --isolated --disable-pip-version-check check
"$task009f_runtime/bin/python" -I -B backend/scripts/install_scientific_core.py
cd /private/tmp
"$task009f_runtime/bin/python" -I -B "$repo_root/backend/scripts/install_scientific_core.py" --check
"$task009f_runtime/bin/python" -I -B -m scientific_core schema-version
"$task009f_runtime/bin/python" -I -B -m scientific_core validate-synthetic
```

Shell and JavaScript syntax, Git whitespace, the unstaged candidate file
policy audit, and the protected-path diff check passed. The candidate
audit applied the repository path, tracked-size and content rules directly
to the 31 changed or untracked files without staging them. The following
offline runner command exited 3 because Docker was unavailable locally.

```sh
bash -n backend/scripts/verify.sh
bash -n backend/scripts/verify_offline.sh
node --check validation/contracts/categorical_order_proposal.cjs
git diff --check
git diff --cached --quiet
git diff --exit-code HEAD -- AGENTS.md PLANS.md contracts frontend research .github/workflows
bash backend/scripts/verify_offline.sh
```

Before merge, record the owner's disposition on the proposed Unicode rule,
complete independent reverification, and run Codespaces and hosted isolation
checks on the exact committed revision.

## Task 009F2 closure

On 2026-12-09 the owner authorized the Task 009F amendment conditional on the
publication check. The check used the non-shallow local repository on
`feature/task-009-scientific-core` at the approved foundation revision
`3b3350904f5bbb519b23dced958252471bfe1b05`. The initial five modified
and 26 untracked files were present. The audit covered the 11 commits in
`git rev-list --all`, including available remote-tracking history. All 88
distinct reachable file blobs were searched for concrete configuration IDs.
All historical JSON blobs were decoded and walked for literal `IN_SET` rules.
There were two distinct stored IDs and zero such rules. Both IDs came from
the synthetic observation and API fixtures. Only the baseline ID also
appears in the observation sidecar. There were no local release tags.

The working-tree search included the uncommitted core and tests, identity
artifacts, verification reports and research notes. An inventory including
ignored paths under experiments, dataset manifests, results and evidence
found no stored experiment or scientific output carrying another ID. The two
divergent hashes in the Task 009F report above were deliberate comparison
results. The vector digests are synthetic test expectations. Neither appeared
as an affected published configuration. No available record indicated an
unresolved external publication. This check covers locally available project
records. Private exports, external registries and remote refs unavailable
locally cannot be ruled out. If conflicting published evidence appears later,
preserve every historical ID and its lineage for a versioned owner decision.

**009F-02 is resolved within this compatibility scope.** The exact amendment
quoted above now appears after the authoritative recipe table. The decision
retains identity version 1 and schema 0.1.0. Only categorical string sets in
`AssociationConfig.native_confidence_filters[*].value` with operator
`IN_SET` are affected. The existing Python string comparator already orders
Unicode code points and handles prefixes as specified. The production change
documents that behavior at its call site. Other arrays retain their previous
semantics. Both fixture configuration IDs listed above were recomputed from
the unchanged source bundle and matched in full.
[Identity rule](../../docs/architecture/common-observation-schema.md#identity-and-deduplication) · [Owner decision](../../docs/decisions/0002-common-observation-schema.md#owner-clarification--2026-12-09)

The seven proposal cases are now the accepted `categorical_order_vectors.json`
cases. Only the metadata status changed. The independent Python comparator
and the JavaScript code-point comparator use the same fixed UTF-8 bytes and
SHA-256 digests, including the reversed-input pair. Both reject exact
duplicates and invalid Unicode. JavaScript also demonstrates that the UTF-16
alternative disagrees on the mixed private-use and supplementary-plane case.
Each positive case exercises both production `config_id` and
`validate_configuration` against the fixed digest. Both production entry
points are exercised for each rejection, with a diagnostic-code check on the
identity function. The original 21-vector corpus and approved fixtures remain
byte-for-byte identical to HEAD.

### Local verification for Task 009F2

On Darwin, Python 3.12.16, Node 24.20.0 and npm 11.19.0, the following
full verification command exited 0. Pytest collected 178 and passed 178,
with zero failures, skips or deselections. All 48 foundation cases, 85
original production cases and 45 correction cases ran. Production coverage
was 91% and verification-code coverage was 84%, both including branches.

```sh
task009f2_tmp=$(mktemp -d /private/tmp/sanyam-task009f2.XXXXXX)
export TMPDIR="$task009f2_tmp" COVERAGE_FILE="$task009f2_tmp/.coverage" NPM_CONFIG_CACHE="$task009f2_tmp/npm" GIT_OPTIONAL_LOCKS=0
bash backend/scripts/verify.sh
```

Ruff lint and formatting passed for 34 Python files. Draft 2020-12
meta-schema validation, 38 local schema references, 10 positive and 23
negative structural cases, and 13 negative graph mutations passed. Formal
OpenAPI validation and the 26 synthetic HTTP exchanges with eight negative
mutations passed. Python and JavaScript each passed 21 original vectors
and the seven accepted categorical cases. All six Task 009R findings have
passing local regressions. The HEAD and index scans each covered 176 paths
with zero findings. Pip dependency consistency passed and the seven
scientific runtime pins matched their installed versions and full
development-lock entries. No dependency change was needed.

The isolated checkout preflight and both CLI commands in the previous
section were rerun from `/private/tmp`. They exited 0, reported schema
0.1.0 and validated six synthetic observations and six associations.
Shell and Node syntax, Git whitespace and the empty index diff were
checked separately. The working-tree policy check applied path, size and
content rules to the actual 33 candidate files, including untracked files.
It found zero violations. The scientific schema, API and fixture trees and
the original identity vectors matched HEAD. Task 009 remains pending
independent reverification, Codespaces and network-isolated hosted Linux
verification of the exact committed revision. Docker was unavailable locally.

### Proposed staging inventory

The following command enumerates the combined Task 009, 009F and 009F2
changes from the foundation. It has not been executed. The three former
proposal asset names were untracked before promotion and have no index
entries to remove.

```sh
git add -- \
  backend/requirements/README.md \
  backend/requirements/development.in \
  backend/requirements/scientific-core.in \
  backend/requirements/scientific-core.lock \
  backend/scientific_core/README.md \
  backend/scientific_core/__init__.py \
  backend/scientific_core/__main__.py \
  backend/scientific_core/configuration.py \
  backend/scientific_core/errors.py \
  backend/scientific_core/fixtures.py \
  backend/scientific_core/graph.py \
  backend/scientific_core/identity.py \
  backend/scientific_core/models/__init__.py \
  backend/scientific_core/parsing.py \
  backend/scientific_core/provenance/__init__.py \
  backend/scientific_core/schema.py \
  backend/scientific_core/semantics.py \
  backend/scientific_core/timestamps.py \
  backend/scripts/install_scientific_core.py \
  backend/scripts/verify.sh \
  backend/scripts/verify_offline.sh \
  backend/tests/integration/test_scientific_core_integration.py \
  backend/tests/regression/test_categorical_identity.py \
  backend/tests/regression/test_scientific_core_corrections.py \
  backend/tests/scientific/test_core_invariants.py \
  backend/tests/unit/test_scientific_core.py \
  docs/architecture/common-observation-schema.md \
  docs/decisions/0002-common-observation-schema.md \
  evidence/test_reports/task-009-scientific-core.md \
  evidence/test_reports/task-009f-scientific-core-corrections.md \
  validation/contracts/Dockerfile.offline \
  validation/contracts/categorical_order.cjs \
  validation/contracts/categorical_order_vectors.json
```
