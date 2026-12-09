# Task 009 scientific core acceptance evidence

**2026-12-09 · Task 009 implementation accepted by the owner. Merge pending.**

## Implementation and independent review

The reviewed checkout was `/Users/salonij/Documents/GitHub/SANYAM-HX` on
`feature/task-009-scientific-core`. HEAD and its upstream tracking ref
matched implementation commit `2a085895927c303e92e479ea818a3b0014cb7693`.
Its parent is the approved foundation
`3b3350904f5bbb519b23dced958252471bfe1b05`. The working tree and index
were clean before this evidence was added.

The commit matches the 33-path inventory reviewed in Task 009R2. It contains
seven modified and 26 added files across dependency declarations (4),
scientific core (14), scripts (3), tests (5), documentation (2), evidence
(2), and contract verification tooling (3). The prior reports retain the
exact paths. [Implementation evidence](task-009-scientific-core.md) ·
[Reviewed inventory](task-009f-scientific-core-corrections.md#proposed-staging-inventory)

| Original finding | Independent Task 009R2 disposition |
| --- | --- |
| 009F-01 · P1 · Source ordinal rounding and indexing | Resolved. Integral spellings retained their identities. Invalid ordinals were rejected before indexing or hashing. |
| 009F-02 · P1 · Unicode categorical ordering | Resolved. Both production entry points matched fixed canonical bytes and digests. The original fixture IDs were preserved. |
| 009F-03 · P1 · Mutation during snapshot publication | Resolved. Caller mutation and record reinitialization could not alter accepted evidence. Failed validation exposed no partially accepted bundle. |
| 009F-04 · P1 · Contradictory footprint metrics | Resolved. Positive intersection with positive separation was rejected. Zero and explicitly missing separation retained their distinct meanings. |
| 009F-05 · P2 · Missing-reason pointer scope | Resolved. Misspelled, unavailable-parent and out-of-scope pointers were rejected. Declared optional omissions were preserved. |
| 009F-06 · P2 · Checkout-backed package origin | Resolved. Isolated Python verified the import and schema origins. Missing registration and a different checkout were rejected. |

The owner-approved identity version 1 clarification orders `IN_SET` values
in `AssociationConfig.native_confidence_filters[*].value` lexicographically
by Unicode code point, with shorter prefixes first. Exact strings are
preserved without normalization, locale-sensitive collation, case folding
or accent removal. Duplicate categories and invalid Unicode are rejected.
RFC 8785 still governs object-property ordering and the canonical bytes
used to order confidence-filter objects. The compatibility audit covered
available project records. Private exports and unavailable remote records
were outside its scope. [Identity rule](../../docs/architecture/common-observation-schema.md#identity-and-deduplication) ·
[Owner decision](../../docs/decisions/0002-common-observation-schema.md#owner-clarification--2026-12-09)

## Execution evidence and acceptance gates

| Gate | Result |
| --- | --- |
| Independent review | **Passed.** All four P1 and both P2 findings passed reverification. Task 009R2 approved the candidate for controlled commit and execution of the remaining gates. |
| Local macOS | **Passed on the reviewed candidate.** Darwin x86-64, Python 3.12.16, Node.js 24.20.0, npm 11.19.0. The full suite passed 178 tests with no failures, skips or deselections. Branch-enabled coverage was 91% production and 84% verification code. Python and JavaScript each passed 21 original and seven categorical identity vectors. Isolated CLI smoke tests from outside the checkout reported schema 0.1.0 and validated six synthetic observations and six associations. The local Docker offline runner exited 3 because no daemon was available. |
| Codespaces Linux | **Passed for the implementation commit.** The owner-supplied terminal output records exit code 0, 178 passing tests, both identity suites and both isolated Python CLI smoke tests. |
| Hosted Linux network isolation | **Passed for the implementation commit.** GitHub Actions run `48230609872`, job `148053179938` (`offline-verification`), concluded successfully on 2026-12-09. |
| Policy and contract checks | **Passed for the implementation commit.** The recorded runs show zero repository-policy violations and passing scientific schema, OpenAPI and synthetic graph validation. |
| Owner acceptance | **Accepted.** The owner accepted implementation commit `2a085895927c303e92e479ea818a3b0014cb7693` on 2026-12-09 after the required verification gates passed. |
| Merge | **Pending.** Requires successful hosted verification of the final documentation revision and explicit owner merge approval. |

### Codespaces execution

Source is the terminal output supplied by the owner from
`/tmp/task-009-codespaces-verification.txt` in the remote Codespaces
filesystem. The recorded execution timestamp is
`Wed Dec 9 05:04:33 UTC 2026`. The branch was
`feature/task-009-scientific-core`. Initial and final Git checks reported
commit `2a085895927c303e92e479ea818a3b0014cb7693` and a clean working tree.

The environment was Linux `6.8.0-1070-azure` on `x86_64`, with Python
3.12.11, Node.js 24.23.0, npm 11.21.3 and Git 2.50.1. The repository's
isolated `.venv` used pip 25.0.1, pytest 9.0.3 and Ruff 0.17.6.

```sh
.venv/bin/python -B backend/scripts/install_scientific_core.py
.venv/bin/python -B backend/scripts/verify_environment.py
COVERAGE_FILE=/tmp/sanyam-task009.coverage bash backend/scripts/verify.sh
.venv/bin/python -I -B -m scientific_core schema-version
.venv/bin/python -I -B -m scientific_core validate-synthetic
```

Package registration, checkout-local import and schema resolution, runtime
checks and dependency checks passed. The repository policy scans each
covered 202 paths in HEAD and the index, with zero violations. Ruff lint
passed and all 34 files were already formatted.

Pytest collected and passed **178 tests in 11.93 seconds**. Draft 2020-12
meta-schema validation passed with 38 local references, 10 positive cases
and 23 negative cases. The scientific graph checks rejected all 13 negative
mutations. Formal OpenAPI 3.1 validation passed with 16 operation IDs and
requirement links, 297 local reference occurrences, 26 synthetic exchanges
and eight rejecting mutations.

| Branch-enabled coverage | Statements | Missed | Branches | Partial branches | Coverage |
| --- | ---: | ---: | ---: | ---: | ---: |
| Production scientific core | 816 | 57 | 250 | 19 | 91% |
| Verification code | 791 | 102 | 292 | 39 | 84% |

Python and JavaScript each passed 21 original identity vectors. JavaScript
passed all seven identity v1 categorical vectors, and all seven production
categorical regression cases passed in the Python suite. The CLI returned
the following output in command order.

```json
{"schema_version": "0.1.0"}
{"associations": 6, "data_origin": "SYNTHETIC", "observations": 6, "schema_version": "0.1.0", "validation_scope": "SYNTHETIC_GRAPH"}
```

The transcript ended with `=== SUCCESS ===` and verification exit code
`0`. This evidence covers execution in the Codespaces virtual environment.
The hosted run below provides the network-isolation evidence.

### Hosted execution and reproducibility

I checked the **Foundation verification** push run metadata and actual job
logs against `2a085895927c303e92e479ea818a3b0014cb7693`. The runner invoked
`bash backend/scripts/verify_offline.sh` on the committed snapshot. Image
provisioning installed the locked dependencies before isolated execution.
The subsequent container used Docker `--network none`, `--pull never`, a
read-only root and no host mounts. It ran as `verifier` on Linux amd64 with
Python 3.12.16, Node.js 24.20.0 and npm 11.19.0. The inspected image ID was
`sha256:d89ad5598dcaf57931d3f1dab518949f01475565771100eb578b0fdd0e6ca153`.

The repository policy gate scanned 202 committed paths and found zero
violations before provisioning. Inside the isolated container, Pytest passed
178 tests in 17.39 seconds. Branch-enabled coverage was 91% for the
production scientific core and 84% for verification code. Python and
JavaScript each passed 21 original and seven categorical identity vectors.
Draft 2020-12 meta-schema validation, all 38 local scientific schema
references and formal OpenAPI validation passed. Reproduce the hosted
execution from the exact commit with the committed runner and its Python
and JavaScript locks.
[Workflow run](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48230609872) ·
[Job logs](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48230609872/job/148053179938)

## Scientific scope

Task 009 establishes scientific record handling, strict parsing, immutable
snapshots, configuration identities, provenance and consistency validation.
Real-product qualification, real-world harmonization accuracy, numerical
Haversine and footprint correctness, candidate-search completeness,
observation opportunity, FRP harmonization and validated event identity
require separate scientific evidence. The software verification results
support the contract and synthetic cases exercised here.
