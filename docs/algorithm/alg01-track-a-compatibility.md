# ALG-01 input compatibility for Track A

## Status and study scope

**Compatible at the Common Observation Schema 0.1.0 handoff, verified
with synthetic records.** Task 011B1-F acquires raw bytes and produces
receipts for independent mechanism review. Those receipts are upstream
evidence. ALG-01 starts at an admitted `ScientificBundle` after Track A
qualifies the payload, standardizes observations and publishes product-aware
provenance and QC. No live Track A payload has been qualified or tested by
this update. The [accepted qualification inventory](../../research/research_notes/task-011a-firms/qualification.md)
and [pilot protocol](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md)
set the local evidence boundary.

The proposed initial region is the CRS84 bounding box
`[73°E, 26°N, 78°E, 30°N]` using reported detection centres.
Use the half-open UTC interval
`[2024-01-01T00:00:00Z, 2024-01-06T00:00:00Z)`.
The initial candidates are Terra and Aqua MODIS, and Suomi NPP and NOAA-20
VIIRS. Add the exact NOAA-21 STANDARD descriptor only if Track A qualifies
its availability, input and product identity for this interval. NRT rows,
a native collection's existence, or observation counts cannot resolve
that availability question. Geographic and UTC study membership,
stream availability and completeness belong in the qualified input
manifest. ALG-01 runs on the supplied universe, with no area or
calendar-day coverage model.

## Required handoff

| Evidence | Accepted representation and ALG-01 handling |
|---|---|
| Raw bytes and parse provenance | Pass a schema 0.1.0 bundle plus an artifact mapping keyed by exact locators. Preserve original raw file bytes with SHA-256, size and namespace, verifiable row/pixel locators and original tokens. Include the completed ingestion run, checkable manifest and input/output artifacts. Keep licensed/sanitized receipts and qualification evidence linked through the run artifacts. Header-only, failed, untargeted and unresolved requests are evidence at this level. They create no observation records. |
| Product and platform | Link each observation to its exact descriptor revision. Preserve the platform, instrument, product code, processing level, collection, processor release and mode, and retain reasons for unresolved values. The combined MODIS response needs separately resolved Terra and Aqua descriptors. Product and observation identity v1 include the product version and source locator. Same coordinates and UTC across products, streams or distinct source rows do not collapse records. A real descriptor must be `VERIFIED_WITHIN_SCOPE` to enter ALG-01. |
| STANDARD versus NRT | For the proposed standard-only study, pass the exact qualified STANDARD descriptor IDs via `haversine_configuration(..., product_descriptor_ids=ids)`. The accepted configuration schema and identity recipe store this allowlist. Validate selected IDs against the bundle, including descriptor evidence for both instrument families. It is valid for a selected descriptor to have zero supplied observations. If an exact descriptor has not been qualified, leave availability unresolved and avoid substituting another mode. An intentionally separate NRT run uses its own explicit allowlist. Omitting the list leaves all supplied eligible descriptors in scope and can include mixed-mode candidates. |
| Eligibility | Supply a CRS84 detection centre in longitude/latitude order and a reported UTC Z timestamp at minute or finer precision with its original tokens and acquisition support. Explicit false in `source_detection` yields `NOT_EVALUATED` with `SOURCE_NON_DETECTION`. A missing classification does not by itself block an upstream-qualified detection row. Use source-backed `QCResult` records and explicitly select applicable failed results through `qc_exclusion_ids` when they affect baseline eligibility. Follow descriptor-specific rules for native confidence. Invalid structural inputs are rejected at admission. Valid records with unavailable inputs remain in the graph result's disposition accounting. |
| FRP | Keep `NativeMeasurement` provenance including raw token, units, validity, missing reasons and retrieval lineage. A qualified zero is numeric `0` with `VALID` and the verified unit, e.g. MW. `MISSING` and `INVALID` carry null value and their own reason, retaining any original empty or invalid token. An empty measurement array means no decoded occurrences. The centroid comparator neither requires FRP nor derives a replacement. FRP validity changes eligibility only if Track A supplies an explicitly applicable blocking QC rule for the observation. |
| Geometry | Retain qualified native corners and their provenance when available. The point comparator can use a qualified centroid with no footprint, geometry record or scan/track dimensions. A native geometry ID, if supplied, must resolve under the accepted bundle rules. A missing standardized centroid is an eligibility exclusion. |
| Opportunity and standard availability | `UNMATCHED` records a completed search with no eligible counterpart in the supplied universe. `NOT_EVALUATED` records exclusions. An empty universe yields empty edges and dispositions. Neither case supplies observation opportunity, non-detection, fire absence or STANDARD availability. NRT evidence stays attributed to its own product mode. |

In a standard-only run, out-of-scope records remain addressable and retain
their source and measurement evidence. They are reported as
`NOT_EVALUATED` / `OUTSIDE_PRODUCT_SCOPE`. Cross-sensor edges link
immutable observation IDs and do not carry a harmonized FRP or fire-event
identity. Join endpoints through `ScientificBundle.records` to resolve
each source or product descriptor. Preserve the run input bundle alongside
outputs to keep these references auditable.

## Change and acceptance criteria

The update adds optional exact descriptor selection to the existing
configuration factory. The builder uses the existing schema validation and
canonical configuration identity. The experimental Haversine formula,
6,371,000 m reference sphere, reported-time policy, 2,000 m / 1,800 s
reference gates, output shape and `alg-01-v1` method remain the same.
The Track A synthetic test uses artificial values and mode labels at the
proposed study coordinates and dates. The fixture is evidence of interface
compatibility only.

The new [compatibility checks](../../backend/tests/scientific/test_alg01_track_a.py)
require the four planned STANDARD platform identities to survive, NRT to
produce no edge in a STANDARD-only run, explicit source false to be
accounted for, valid zero/missing/invalid FRP to round-trip, and positions
without native geometry to produce valid candidates. A separate NRT scope
succeeds on its own synthetic records. A mode relabel under an old identity
is rejected. All 16 scoped results are checked against the independent
exhaustive vector reference with exact reported UTC deltas and a
2 × 10⁻⁸ m comparison tolerance. Reordering the bundle reproduces all
results and increasing thresholds yields nested endpoint sets.

At the 2,000 m / 1,800 s reference setting this synthetic fixture produced
four STANDARD edges, four ambiguous observations, one unmatched observation
and three unevaluated observations. Two of the three exclusions were NRT
records and one was explicitly marked false in the source. These counts
are fixture assertions and do not describe the Rajasthan study.

## Offline results

| Standard-only synthetic graph | 300 s | 900 s | 1,800 s | 3,600 s |
|---|---:|---:|---:|---:|
| 500 m | 2 | 3 | 3 | 3 |
| 1,000 m | 2 | 4 | 4 | 4 |
| 2,000 m | 2 | 4 | 4 | 4 |
| 5,000 m | 2 | 4 | 4 | 4 |

Six targeted tests passed in 1.84 s. The full offline suite passed 447 tests
in 51.54 s. Ruff and formal OpenAPI example checks passed. The original
16-setting experiment reproduced all recorded sensitivity results, the
nine generated artifact hashes and both benchmark graph digests. The
local QGIS 3.44.15 replay reproduced its original 16-setting report
byte-for-byte. The original candidate inventory SHA-256 remains
`a1f659c99ba4056f588d9197c7de403933bdb3dcffa145e8eebbcd5e448806c7`.
The scoped synthetic input fingerprint is
`ebbeaaca1d2047e22f446f8ed457bcdb4973b66d7353962707456bec12dcd4ff`.
The RFC 8785 SHA-256 of its ordered 16-result array, using synthetic
attempt numbers 80–95, is
`a061cee70e188f8043665b1c6360641c06c5282c92fdfebfb353578cd5472589`
after identity-v1 effective configuration ordering.
[ALG-01-F canonical result evidence](alg01-f-handoff.md#canonical-result-evidence).

This update added the compatibility tests and this assessment, and
updated the configuration factory, core README and earlier review
handoff. No dependencies were added. Protected-file checks passed and
the index is unchanged on `research/scientific-algorithm-engine` at
`a17fd148ec7e8ffa982ce6e0b3e98d49acc36ab6`.

## Reproduction

Use the registered, approved Python environment from the ALG-01 review
handoff. These commands run offline.

```sh
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$alg01_env/bin/python" -B -m pytest \
  backend/tests/scientific/test_alg01_track_a.py

export PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONHASHSEED=0
export HYPOTHESIS_STORAGE_DIRECTORY=/private/tmp/sanyam-alg01-track-a-hypothesis
export COVERAGE_FILE=/private/tmp/sanyam-alg01-track-a.coverage
"$alg01_env/bin/python" -B -m pytest -p pytest_cov.plugin -p hypothesis.extra.pytestplugin \
  --require-offline-tests -m 'not (performance or external or live_data)' \
  --cov=backend/app --cov=backend/scientific_core --cov=backend/scripts \
  --cov=validation/contracts --cov=contracts/api/v1 --cov-report=

"$alg01_env/bin/python" -B validation/analytical/run_alg01.py \
  results/generated/alg01-track-a-regression
qgis_prefix=/Applications/QGIS.app/Contents/Resources/qgis
qgis_tmp=$(mktemp -d /private/tmp/sanyam-qgis-track-a.XXXXXX)
env QT_QPA_PLATFORM=offscreen PROJ_NETWORK=OFF PROJ_DATA="$qgis_prefix/proj" \
  QGIS_CUSTOM_CONFIG_PATH="$qgis_tmp" XDG_CONFIG_HOME="$qgis_tmp" \
  /Applications/QGIS.app/Contents/MacOS/python -B validation/qgis/verify_alg01.py \
  results/generated/alg01-track-a-regression results/generated/alg01-track-a-qgis \
  --qgis-prefix "$qgis_prefix"
cmp results/generated/alg01-track-a-qgis/qgis-report.json evidence/test_reports/alg01-qgis.json
"$alg01_env/bin/python" -B -m ruff check --no-cache backend/scientific_core backend/tests
"$alg01_env/bin/python" -B -m ruff format --check --no-cache backend/scientific_core backend/tests
"$alg01_env/bin/python" -B contracts/api/v1/check_examples.py --formal
git diff --check HEAD
```

Real-data acceptance still depends on Track A's independent mechanism
review, qualified sample bytes, exact descriptor and mode evidence, and
a validated observation bundle. Independent reviewers can replay a
qualified bundle when it becomes available and reconcile the platform,
mode, date, quality and exclusions with Track A's manifest before assessing
the candidate graph.
