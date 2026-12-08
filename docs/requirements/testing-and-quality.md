# Foundation verification and scientific test policy

## Local and hosted verification

Use CPython 3.12.x and Node 24.x on Linux x86-64 in Codespaces. The verification
image specifies Python 3.12.16 and Node 24.20.0 on Debian Bookworm. The
development lock also supports binary selection on Intel macOS. The Linux
environment verifier retains its Linux requirement. Record actual versions,
Docker image ID, base images as resolved in provisioning logs, Git revision,
test commands, outcomes and limitations. Versioned tags constrain package
runtime versions but can be rebuilt. A recorded digest identifies the
specific test image.

Install the locks and run the single local entry point shown in the
[README](../../README.md). Its checks need no network after provisioning.
The Docker entry point requires a clean reviewed committed revision for
reproducible evidence. It scans committed Git blobs and archives only
contract, validation, required documentation and verification code paths.
Docker provisions dependencies first, then starts the local image ID with
network disabled, pull forbidden, a read-only root, an unprivileged user,
and no project, credential or socket mounts. The test container receives
only that archive. The GitHub Actions workflow profiles a clean checkout
with read-only repository permission on a bounded Linux job. It does not
deploy or use live data. Hosted execution requires a committed revision and
the owner's authorized runner capacity.

The default suite reports pytest failures, contract-level totals, branch
coverage for verification code, and JavaScript identity totals. Ruff targets
Python 3.12 and excludes virtual/local data and generated artifacts. There
is no target for production coverage before production modules exist. Use
`bash backend/scripts/verify.sh` for the full offline-capable local checks.
Use `bash backend/scripts/verify_offline.sh` for OS isolation. A successful
script exits 0. A failed component returns nonzero and stops the suite.
The Docker preflight exits 3 when the daemon is unavailable.
The environment verifier returns 1 for incompatible runtimes. Pytest uses
its standard exit codes, including 5 when selection yields no tests.

## Test discovery and evidence

The root configuration discovers `test_*.py` and `*_test.py` in the
existing unit, integration, scientific, regression and performance test
directories. Use registered markers. Performance is excluded by default.
Select performance explicitly with `-m performance`. External and live-data
tests skip unless enabled with `--run-external` or `--run-live-data`,
respectively. Tests carrying both markers require both flags. Explicitly
select the approved subset with `-m` or by test path. Enabling a test flag
cannot grant authorization for live products, downloads or credentials.
Current tests require neither live observations nor external tools beyond
the installed verification runtimes. Property checks fix their generation
policy and disable the Hypothesis example database. New tests must not rely
on wall clock, network, unordered records or hidden seeds.

Structural contract validation, semantic graph checks and identity
conformance use the checked-in scientific schema and synthetic fixtures.
OpenAPI validation uses the official validator with local-only references
and the independent request/response checker. The selected official JSON
Schema tests cover two groups, required properties and conditional branch
selection. The referenced RFC 8785 Appendix B numbers exercise only the
published supported input subset. Complete standards suites, generated
client compatibility and HTTP behavior require their own evidence.
Generated-client testing belongs with Task 010, once a generator and client
runtime are selected. Source scientific fixtures are not real observations.

Future numerical modules require analytical references, declared units and
CRS, boundary cases and tolerances justified by the numerical method. Include
synthetic, regression and deterministic property tests before real products.
Properties include nonnegative distance, symmetry where applicable, IoU in
[0, 1], intersection area no larger than either input, contained smaller
footprint overlap of one, and zero separation for intersecting footprints.
Keep valid zero FRP separate from missing FRP. Relaxing a fixed baseline
threshold cannot remove eligible pairs when all other inputs and rules are
fixed. Cover threshold equality, missing timestamps, dateline wrap, invalid
geometry, empty results and stable input ordering. Cross-check against
independent analytical or GIS results and disclose shared dependencies.
Report test counts, exclusions and failed cases. Preserve fixture, schema,
algorithm, configuration and environment identities for reruns. Software
verification does not establish sensor or scientific accuracy.

## Repository guard

Scan HEAD in CI and the full index with
`.venv/bin/python -B backend/scripts/check_repository.py --staged` locally.
Git blob checks inspect the selected committed or staged bytes. They do
not scan unstaged/untracked files and do not print matched token text.
The proposed 512 KiB per tracked-blob limit has a single hash-pinned exception
for the existing SKH research Markdown. Its documented example token line
is recognized only in that exact file revision. Small approved synthetic
JSON fixtures, manifests and reviewed evidence are permitted. Native satellite
files and local data/results paths are blocked independently of size. A
different binary fixture or large artifact requires explicit review. Marker
checks are intentionally narrow. A maintained secret scanner would expand
coverage and needs a separate tool and exception review. Do not interpret a
passing result as a complete secret or dependency vulnerability assessment.

## Traceability

| Evidence | Existing requirements |
|---|---|
| Scientific schema, identity and graph checks | DAT-001, QC-001, ALG-001, ALG-003, REP-001, VAL-001, NFR-001 |
| OpenAPI validator, fixture checker and future client verification | API-001, RES-001, UI-001, NFR-002 |
| Dependency locks, runtime verifier, offline container and CI | ARCH-001, REP-001, SEC-001, NFR-004 |
| Tracked repository guard and synthetic rule tests | SEC-001, DAT-001, NFR-002 |

The existing 38 requirement IDs and all scientific decision statuses remain
unchanged. [Execution evidence](../../evidence/test_reports/task-008.md)
