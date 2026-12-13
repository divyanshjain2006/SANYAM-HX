# ALG-01 independent review handoff

**Status** Executable experimental baseline with offline numerical evidence.
Independent acceptance is pending. See the
[ALG-01-F correction and BE-01 handoff](alg01-f-handoff.md) for the
frozen R2 candidate and the independent equivalent-workload benchmark.

## Preflight and capability inventory

Worktree `/Users/salonij/Documents/GitHub/SANYAM-HX-Algorithms` on
`research/scientific-algorithm-engine`. The clean starting and current HEAD
is `a17fd148ec7e8ffa982ce6e0b3e98d49acc36ab6`, the locally verified
`origin/main` at preflight. It contains the accepted Task 009 and
Task 011A revisions. Audit evidence includes AGENTS.md, PLANS.md, ADR-0002,
the accepted scientific decision register, Common Observation Schema v0.1.0,
the checked-in fixtures and known scientific invariants, the source mapping
and qualification register, and both SKH and HX reference documents.

| Capability | Recovered at starting revision | ALG-01 disposition |
|---|---|---|
| Common Observation Schema and identity | Accepted structural/semantic admission, immutable records, RFC 8785 identity v1, duplicate/conflict handling | Reused via `Record`, `ScientificBundle`, identity and timestamp helpers |
| Provenance | Accepted artifact checksums, run/manifest references, product and observation linkage | Added deterministic input-record digest, source asset SHA-256 manifest, effective config and attempt ID |
| Scientific method contracts | Haversine/footprint config branches, threshold and evidence checks, synthetic illustrative graph | Added executable `HAVERSINE_BASELINE` at `alg-01-v1` |
| UTC eligibility and descriptor gates | Minute-or-finer precision, granule-time exclusion, native confidence and product linkage | Added per-observation eligibility, optional explicit blocking QC, complete temporal index and experiment outputs |
| Candidate graph | Accepted edge/disposition shapes and identity, synthetic evidence | Added complete many-to-many eligible edges, degree-based ambiguity, explicit unmatched/unevaluated accounting |
| Scientific evaluation | Contract tests and archived research proposals | Added analytical tests, separate vector oracle, full-grid comparisons, benchmarks and local QGIS comparison |
| Future methods | Footprint contract and geometry admission; no complete geometry or area engine | Footprint and opportunity proposed for ALG-02. FRP, grid and HX remain research and real-data gates |
| Source acquisition | Accepted Task 011A scoped qualification and caveats | Track A owns acquisition, product mapping and real sample qualification |

Review [the mathematical model and complexity](../../research/mathematical_models/alg01-harmonization.md),
[SD-002 numerical addendum](../decisions/alg01-spherical-comparator.md),
[accepted schema semantics](../architecture/common-observation-schema.md)
and the [implementation](../../backend/scientific_core/matching/baseline/__init__.py).
The reference radius, method version, explicit QC selection and reporting
of multi-edge nodes as `AMBIGUOUS` are implementation decisions presented
for review.

## Track integration

The follow-up [Track A compatibility assessment](alg01-track-a-compatibility.md)
records the mixed-platform and mixed-mode interface checks.

**Track A.** Supply a source-backed, one-origin `ScientificBundle`.
Provide immutable original bytes, verified byte checksums and locators,
original source IDs or reproducible row/pixel identities, and linked
descriptor, platform, instrument, product, collection, processing
version and mode. Preserve UTC representatives, precision, interval basis,
native coordinates, CRS transformation provenance, and all native QA,
confidence and measurements including shared retrieval lineage.
Standardize resolved positions as CRS84. Use provenance-bearing missing
reasons for unavailable fields. A real descriptor requires
`VERIFIED_WITHIN_SCOPE`, and upstream must provide qualified detection
records. An absent `source_detection` field is allowed for an upstream
qualified detection row. Explicit false is ineligible. Real confidence
rules must be verified for the descriptor and scheme. Use scope-qualified
failed QC records and communicate their IDs explicitly. Descriptor
verification and the core's byte checks cannot establish authenticity
or validate the source adapter.

**Track D.** Use
`run_baseline(bundle, config, *, run_id, qc_exclusion_ids=()) -> AssociationResult`
or `sensitivity_grid(bundle, config, *, run_ids, qc_exclusion_ids=())`.
The method version and radius are explicit. Supply fresh UUIDv4 run IDs
outside the supplied input bundle. The grid expects 16 attempt IDs in
distance-major and then increasing-time order. Use `to_dict()` to
serialize detached edge and disposition records. `AssociationMethod`
defines the callable shape for a future footprint method. Each result
carries the effective configuration, origin, per-asset hashes and
selected QC IDs. To reproduce the ordered input hash, use all observations,
their linked source records, assets, product descriptors and ingestion runs,
explicitly scoped/filtered descriptors, and selected QC records and their
runs. Deduplicate by record ID, order lexically, and hash each record's
RFC 8785 bytes followed by LF. It is a fingerprint of the evaluated
record projection. The underlying byte artifacts are independently
verified during bundle admission.

The core returns complete eligible edges only and one disposition per
input. `NOT_EVALUATED` reports ordered reasons, `UNMATCHED` means zero
eligible pairs in the supplied universe, and `AMBIGUOUS` preserves all
eligible alternatives. No automatic pair rejection cross-product is
materialized. Track D should record exact input/outputs as checksummed
artifacts, effective config, method and dependency versions, source
revision, actual lifecycle timestamps and run limitations under the
existing `ProcessingRun` contract. Publish only on successful completion.
Do not reuse an attempt ID for distinct recipes or overlap publication
across retries. Keep observational input and derived outputs separately.

**Track C via the integration owner.** Report spherical centroid distance
in m, time between reported acquisition labels in s, declared UTC
precision and data origin. Label the 2,000 m / 1,800 s preset experimental.
Show excluded versus unmatched separately, preserve many-to-many
alternatives and treat null probabilities and missing evidence as
unavailable. No absence-of-fire inference follows from any disposition.
Operational users also need latency and observed coverage from an
appropriate qualified source.

**Shared contract proposals.** Existing schema v0.1.0 and OpenAPI
support ALG-01 publication with no revision. For owner review, consider a
versioned per-method disposition/reason-code vocabulary and a declared
QC policy reference in the run recipe. A future opportunity record needs
sensor, overpass, spatial coverage/QA and explicit missing-coverage
reasons. Geometry and measurement extensions need uncertainty, temporal
support, and reference lineage reviewed with Tracks A and D. A later
probability contract requires a hypothesis, calibration version,
domain and abstention model. These are proposals only.

## Scientific evaluation protocol for ALG-05

Preregister the comparison population, AOI/time windows, product collection
and modes, sampling design and unit of independence. Use independent
and attributable reference observations or reviewed labels with sufficient
spatial and temporal support. Separate positive, negative,
ambiguous and unevaluable examples, preserve coverage and exclusion
totals, and adjudicate disagreements blinded to the candidate method
where feasible. Separate events, sites, dates and platform context
between calibration and holdouts to avoid leakage. Set validity scope
and minimum coverage for reporting.

| Measure | Reference and reporting conditions |
|---|---|
| Precision, recall, F1 | Derive TP, FP and FN against an independently labelled pair universe. Precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN). Report undefined denominators as missing. Show counts, clustered intervals and abstention/coverage. False positives and negatives require known labels. |
| Spatial/time error | Report candidate distance and absolute acquisition separation descriptively. Use signed geolocation/time residuals or radial spatial error only with aligned independent reference labels, precision and support. Stratify by geometry quality, latitude, time separation and sensor. |
| FRP bias, MAE, RMSE | For compatible support, use signed differences and actual comparable paired MW values. Report mean residual, mean absolute residual and root mean squared residual with sample counts, saturation/censoring treatment and uncertainty. Separate association uncertainty from measurement error. |
| Calibration | With independently calibrated probabilities and binary labels, assess Brier score, reliability, calibration slope and coverage/risk on held-out data. Omit where only scores or deterministic threshold edges exist. |
| Conservation | Compare input to allocated plus explicit clipped/missing residual by quantity, sensor and acquisition; report absolute and scale-aware relative residuals. |
| Runtime, memory and graph size | Record measured scope, input count, eligible pairs, edges, state and degree counts, timing stages, process memory vs traced allocations, environment and data/algorithm/config hashes. Test sparse and dense windows and document any output limits. |

No real ground truth metrics or FRP statistics were computed in ALG-01.
Future evaluation needs qualified samples and a defensible truth protocol.

## Executed evidence

### Geometry, eligibility and independent comparison

Analytical cases cover coincidence, known arcs, small angles, near
antipodes, antimeridian and polar behavior. The [independent oracle](../../backend/tests/scientific/alg01_reference.py)
uses an exhaustive Cartesian enumeration, vector central angle
`atan2(|u×v|,u·v)`, and independent UTC parsing. Acceptance checks include
exact and just-outside thresholds, UTC precision, invalid/non-finite
inputs, empty/one-sided data, duplicate identities, exclusions,
many-to-many graphs, determinism, invariance, provenance and round-trip
output admission. Method comparisons allow 2×10⁻⁸ m at the reference
radius, several binary64 rounding steps at Earth scale. A tiny-arc
case uses 3×10⁻¹⁵ relative tolerance against its simplified analytical
formula. Reported UTC deltas agree exactly in the evaluated fixtures.
The tolerances judge numerical agreement and never modify the gates.

The grid used 35 synthetic observations, with 33 eligible and two excluded
for missing centroid and unusable acquisition time. The maximum distance
difference against the exhaustive Python oracle was 4.525×10⁻¹⁰ m.
QGIS 3.44.15 independently matched all 16 spherical graphs and
UTC differences, with maximum spherical difference 4.547×10⁻¹³ m.
This compares algorithms on a shared synthetic model.
See the [QGIS workflow](../../validation/qgis/ALG01.md) and
[QGIS evidence](../../evidence/test_reports/alg01-qgis.json).
The [Earth Engine workflow and script](../../validation/gee/ALG01.md)
received a local JavaScript syntax check. Earth Engine execution and
product catalog verification await authorization.

### All 16 sensitivity runs

Numbers are eligible edges. Runs are indexed in row-major order below,
with attempt ID suffixes `064` through `073` in hexadecimal.
The complete report identifies each attempt, configuration, state counts,
exclusion reason counts, canonical edge and disposition hashes.

| Spatial gate | 300 s | 900 s | 1,800 s | 3,600 s |
|---|---:|---:|---:|---:|
| 500 m | 1 | 2 | 3 | 4 |
| 1,000 m | 2 | 4 | 6 | 8 |
| 2,000 m | 3 | 6 | **9** | 12 |
| 5,000 m | 4 | 8 | 12 | 16 |

All 16 endpoint sets agreed with the exhaustive oracle and QGIS, all
comparable endpoint sets were nested and each grid member matched its
standalone execution. At the experimental reference setting, 18
observations had one qualifying edge each, 15 were unmatched and two
were not evaluated. Dedicated many-to-many tests cover tied positions and
the multi-edge state independently of this fixture.

### Benchmark

Two labelled synthetic workloads, 1,200 observations and 360,000
cross-sensor possibilities each, with 60 spatial clusters and seed 2841.
macOS 26.7.3, Intel x86-64, Python 3.12.16. Local hardware reporting
identified a 2.6 GHz six-core Intel Core i7 and 16 GB RAM.

| Scheduling | Time-gated pairs | Edges | Indexed median/peak traced bytes | Exhaustive median/peak traced bytes |
|---|---:|---:|---:|---:|
| Separated time windows | 4,358 | 3,003 | 0.421181 s / 6,403,203 B | 0.438016 s / 724,416 B |
| Coincident time windows | 266,992 | 3,003 | 1.098540 s / 6,524,091 B | 0.456725 s / 724,416 B |

Three post-admission wall-time repetitions per method. The separate
`tracemalloc` repetition measures tracked Python allocations, excluding
pre-existing inputs and native/runtime RSS. The indexed path also
fingerprints inputs and emits complete graph records and dispositions.
The exhaustive oracle emits endpoint pairs and metrics only. Times
characterize these actual end-to-end execution scopes. They do not
establish a like-for-like search speedup. The largest benchmark distance
difference was 2.377×10⁻⁹ m with exact edge and temporal equality.
Dense overlapping windows are the principal runtime stressor. Archive-scale
loads and process RSS await workload qualification.

### SHA-256 inventory

Full evidence is in the [experiment report](../../evidence/test_reports/alg01-experiment.json).
Each run has canonical RFC 8785 SHA-256 for the edge array and the
disposition array. Exact file-byte hashes identify the generated outputs.
The [candidate inventory](../../results/generated/alg01/candidate-inventory.json)
contains all candidate and disposition records. Its exact bytes hash to
`a1f659c99ba4056f588d9197c7de403933bdb3dcffa145e8eebbcd5e448806c7`.
It is locally generated and ignored by Git. The [offline runner](../../validation/analytical/run_alg01.py)
recreates it and related input/output artifacts from versioned fixture code.
The primary experiment report hashes to
`27feaf39fcc0188b93c3ac34ad40856b8de94a4b531cbd07fe4d4da5a0c5f543`.
The QGIS report hashes to
`6e8593c08bb7515a7e2f9a2feb3c3b23e22571edea5bead1517888d870ea3c92`.

| Benchmark | Edge array SHA-256 | Disposition array SHA-256 |
|---|---|---|
| Separated | `516d83d03141f14abd62ded37293e6dd75d0ccfd1b84803d8ad93872b4bac2ee` | `9374cc322b3235ba268e291d67aa571eab508a4a2ca1513a8ec8d9a57ce1ff83` |
| Coincident | `cd3f0262ed2f6b212567c00965fc7dc2755d11bcfda0e673ec99f3dfbd8d301c` | `b222d02909c180ee78cd5d83a43b1477347717afa43de9a3b1054398ef52c97d` |

### Test and replay commands

In this checkout a scratch Python 3.12 environment registered the worktree
with `backend/scripts/install_scientific_core.py`. It reused the already
provisioned locked Python packages and Node dependency directory from the
sibling frontend worktree via a read-only path. No package installs
or lock changes were required. The following are the executed actions,
with temporary paths represented by shell variables.

```sh
"$alg01_env/bin/python" -I -B backend/scripts/install_scientific_core.py --check
"$alg01_env/bin/python" -B -m pip --disable-pip-version-check check
"$alg01_env/bin/python" -B -m pytest backend/tests/scientific/test_alg01.py
export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONHASHSEED=0
export HYPOTHESIS_STORAGE_DIRECTORY=/private/tmp/sanyam-alg01-hypothesis
export COVERAGE_FILE=/private/tmp/sanyam-alg01.coverage
"$alg01_env/bin/python" -B -m pytest -p pytest_cov.plugin -p hypothesis.extra.pytestplugin \
  --require-offline-tests -m 'not (performance or external or live_data)' \
  --cov=backend/app --cov=backend/scientific_core --cov=backend/scripts \
  --cov=validation/contracts --cov=contracts/api/v1 --cov-report=
"$alg01_env/bin/python" -B -m coverage report --include='*/backend/scientific_core/*'
"$alg01_env/bin/python" -B -m ruff check --no-cache backend/app backend/scientific_core \
  backend/scripts backend/tests contracts/api/v1/check_examples.py validation/contracts validation/analytical
"$alg01_env/bin/python" -B -m ruff format --check --no-cache backend/app backend/scientific_core \
  backend/scripts backend/tests contracts/api/v1/check_examples.py validation/contracts validation/analytical
"$alg01_env/bin/python" -B -m ruff check --no-cache validation/qgis/verify_alg01.py
"$alg01_env/bin/python" -B -m ruff format --check --no-cache validation/qgis/verify_alg01.py
"$alg01_env/bin/python" -B contracts/api/v1/check_examples.py --formal
NODE_PATH="$PWD/../SANYAM-HX-Frontend/validation/contracts/node_modules" npm --prefix validation/contracts test
NODE_PATH="$PWD/../SANYAM-HX-Frontend/validation/contracts/node_modules" node validation/contracts/categorical_order.cjs
node --check validation/gee/javascript/verify_alg01.js
"$alg01_env/bin/python" -B validation/analytical/run_alg01.py results/generated/alg01
qgis_prefix=/Applications/QGIS.app/Contents/Resources/qgis
env QT_QPA_PLATFORM=offscreen PROJ_NETWORK=OFF PROJ_DATA="$qgis_prefix/proj" \
  QGIS_CUSTOM_CONFIG_PATH="$qgis_tmp" XDG_CONFIG_HOME="$qgis_tmp" \
  /Applications/QGIS.app/Contents/MacOS/python -B validation/qgis/verify_alg01.py \
  results/generated/alg01 results/generated/alg01-qgis --qgis-prefix "$qgis_prefix"
"$alg01_env/bin/python" -B backend/scripts/check_repository.py --head
"$alg01_env/bin/python" -B backend/scripts/check_repository.py --staged
git diff --check
```

Focused suite 43 passed in 4.35 s after fixing a collision between
byte-identical empty synthetic assets. Full offline suite 441 passed in
50.46 s without skips. Combined line and branch coverage was 94% for
the scientific core and 99% for the baseline runner. Ruff, OpenAPI formal validation, repository policy, QGIS, and 21
Node identity and seven categorical-order vectors passed. The categorical
check initially had no Node dependencies on its module path and passed
on rerun with the existing locked path. Earth Engine syntax passed.
A separate local run reproduced all nine generated artifact hashes
and the input, edge and disposition hashes for both benchmark workloads.
The Docker-isolated repository verification wrapper requires a clean
committed snapshot and Docker. Local checks used the unchanged allowed
checkout and did not run that wrapper.

## Git scope and independent review gate

The worktree diff adds 15 files and modifies one. The list includes
untracked additions because the Git index is untouched.

| Change | Files |
|---|---|
| Modified | `backend/scientific_core/README.md` |
| Added core | `backend/scientific_core/matching/baseline/__init__.py`, `backend/scientific_core/matching/baseline/distance.py` |
| Added tests and oracle | `backend/tests/scientific/alg01_fixtures.py`, `backend/tests/scientific/alg01_reference.py`, `backend/tests/scientific/test_alg01.py` |
| Added science and handoff | `research/mathematical_models/alg01-harmonization.md`, `docs/decisions/alg01-spherical-comparator.md`, `docs/algorithm/alg01-review.md` |
| Added verification | `validation/analytical/run_alg01.py`, `validation/qgis/ALG01.md`, `validation/qgis/verify_alg01.py`, `validation/gee/ALG01.md`, `validation/gee/javascript/verify_alg01.js` |
| Added structured evidence | `evidence/test_reports/alg01-experiment.json`, `evidence/test_reports/alg01-qgis.json` |

No dependency changes. The staged diff is empty. Protected paths were checked against the
starting revision, including AGENTS.md, PLANS.md, contracts/OpenAPI,
CI, application/persistence, acquisition/qualification, requirements,
frontend and deployment. Generated experiment files are Git-ignored.
No real data or credentials were accessed.

For independent acceptance, reproduce the experiment with the same fixture
checksums, inspect the boundary and index-completeness proof, and review
the policy for explicit QC and multi-edge ambiguity with the integration
owner. Confirm how near-threshold values should be escalated across
platforms. Approve the radius convention and numeric execution scope if
supported. Qualified real point data and independent labels are needed for
physical evaluations. Native supports, opportunity masks, verified
measurement lineage, and calibrated uncertainty are separate later
scientific gates. Reviewers should register the decision independently
before any staging or publication.
