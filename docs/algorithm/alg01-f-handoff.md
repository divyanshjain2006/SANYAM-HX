# ALG-01-F acceptance-correction handoff

**Status** Frozen correction candidate for focused ALG-01-R2 review.
Independent acceptance is pending.

## Corrected findings

1. **Candidate integrity.** The review began with 16 additions and two
   modified tracked files. Its final snapshot had 17 additions and the
   same two modified tracked files. The difference was the Track A
   compatibility document plus changes to the core README and earlier
   review handoff. ALG-01-F verified all 19 final snapshot digests before
   editing and carries the Track A follow-up forward. The [source-candidate
   manifest](../../results/generated/alg01-f-freeze/candidate-manifest.json)
   contains the corrected inventory, sizes and SHA-256 hashes. The
   [source overlay archive](../../results/generated/alg01-f-freeze/source-candidate.tar.gz)
   contains exactly those changed files. Scientific experiment inventories
   are generated data and are listed separately.
2. **Earth Engine angle.** The comparator now calls
   `dot.atan2(crossNorm)`. The API uses the receiver as x and the
   argument as y. The original call returned π/2 for coincidence and
   missed every expected pair in the review's local emulation. The
   [offline regression](../../validation/gee/javascript/verify_alg01_offline.cjs)
   executes the actual corrected script in Node with the documented
   number semantics and the used collection/filter/join operations.
   All six analytical cases and all 16 complete endpoint sets passed.
   [Official Number.atan2 reference](https://developers.google.com/earth-engine/apidocs/ee-number-atan2)
3. **Canonical publication.** Configuration identity and publication
   reuse one identity-v1 configuration projection. Validation still
   preserves the caller's exchange ordering. Effective configurations in
   published results order declared sets as the existing identity recipe
   does. Under the same attempt, equivalent descriptor permutations now
   produce byte-identical RFC 8785 results for both STANDARD-only and
   mixed STANDARD/NRT synthetic scopes. Changed sets and changed attempt
   IDs remain distinguishable.

All nine requested primary review input files were available and hashed.
The review packet preserves copies, along with the working independent
reproduction scripts. The [experiment replay](../../evidence/test_reports/alg01-f-experiment.json)
reproduced all nine generated artifact hashes, the input and output
fingerprints for the two benchmark graphs and all 16 original sensitivity
results. QGIS 3.44.15 reproduced its complete report byte-for-byte. The unchanged
independent probe reproduced its JSON exactly, including 16 sensitivity
checks, 80 input permutation checks and the numerical boundary results.
The experimental 6,371,000 m radius, temporal/spatial gate policies,
numerical kernel, graph semantics and scientific-core dependencies
retain their reviewed behavior.

## Canonical result evidence

| Scope | Complete RFC 8785 result SHA-256 under either permutation | Ordered 16-result array SHA-256 under either permutation |
|---|---|---|
| STANDARD | `45ce52720aabf439bac49cbec1dd9084840342a6bbba2cecdb9154e01a7c2de6` | `a061cee70e188f8043665b1c6360641c06c5282c92fdfebfb353578cd5472589` |
| Mixed | `da7cb2fbe8d94052a297542b02fcc2954915db0fa79582fad77f71285883ab51` | `e77a74566df218d5aa9ff0abe8f209b1f088f2e5afda4adb037625a7ea582181` |

In the independently reported STANDARD case, the sorted input already
produced the current canonical hash. The reversed input previously
produced `9112f18ddaa3082348d03836b6feece40b61485b3524c40398cc9e2f47480711`.
Only the effective configuration array ordering explains the difference.
The STANDARD sensitivity fixture's previous whole-array hash
`f714b233bc61be21f7694740a2a80110654152e3be444cb5445e36bfcfeaa44f`
now agrees with the sorted projection above. Its input fingerprint and
endpoint and disposition arrays are stable. The regenerated unscoped
experiment report file has newer execution-source fingerprints and new
timing measurements. The underlying nine experiment files, including
the original candidate inventory, reproduce bit-for-bit.

| Evidence file | Exact file SHA-256 |
|---|---|
| [Permutation and attempt evidence](../../evidence/test_reports/alg01-f-canonical.json) | `c38dc74b40f9b961123c89ae6a09619177d8effc00314bbea7a931d4714a7edd` |
| [Earth Engine offline evidence](../../evidence/test_reports/alg01-f-gee.json) | `c341692eaabd67ce3509d674cd894a4f86d4a9ff41b641d284b967c29798e846` |
| [Corrected experiment report](../../evidence/test_reports/alg01-f-experiment.json) | `5b2d778a567de76faf87f0564e1cbf35f55de8cb4df85a5c4d9e881d65be31ff` |
| [QGIS report](../../evidence/test_reports/alg01-qgis.json) | `6e8593c08bb7515a7e2f9a2feb3c3b23e22571edea5bead1517888d870ea3c92` |

## Track D BE-01 canonical-result publication

1. Admit the bundle and validate the submitted configuration under the
   existing schema. Persist the submission separately if request-order
   provenance is needed. The effective configuration in the result keeps
   the same `config_id`. Identity v1 sorts descriptor IDs and
   method-defined geometry tiers lexically, categorical filter sets by
   Unicode code point, and filter objects by canonical bytes. ALG-01
   publishes the method's applicable subset of those fields.
2. Use an attempt ID allocated for one recipe. An edge ID includes the
   attempt, configuration and fixed-polarity endpoints. A disposition ID
   includes the attempt and observation. A new attempt therefore produces
   new record IDs even when the graph and configuration agree.
3. To checksum a complete result, compute
   `sha256(identity.canonical_bytes(result.to_dict())).hexdigest()`.
   The bytes cover the provenance, sorted edge records and sorted
   dispositions. Use the canonical bytes as the artifact if its file
   checksum is meant to equal this whole-result checksum. Hash the
   actual stored bytes for any other encoding. Record both semantics
   explicitly when storing separate hashes.
4. A retry of the same attempt with the same inputs and an equivalent
   allowlist permutation should have the same whole-result digest.
   Compare the recipe and input provenance as well as the digest before
   treating a publication as an idempotent replay. Preserve conflicting
   payloads for diagnosis and reject replacement under that attempt ID.
   The digest does not replace either the config ID or attempt ID.
5. Write and verify the output artifacts before committing their
   references, edge and disposition rows and completed run state in one
   database publication transaction. If the artifact store is external,
   stage immutable bytes first and expose the canonical references only
   once the database commits. Keep partial or failed attempts
   distinguishable and recover or remove unreferenced temporary artifacts
   according to the application storage policy. The accepted
   `ProcessingRun` contract carries the checksummed output refs.

## Equivalent-workload benchmark from ALG-01-R

The independent benchmark used the same kernel and equivalent materialized
outputs in both traversals to isolate temporal indexing. This is a
performance comparison, separate from the vector-based mathematical
oracle. Each synthetic workload had 1,200 observations, 60 clusters
generated with seed 2841, 360,000 possible pairs and 3,003 emitted edges.
The separated and coincident workloads had 4,358 and 266,992
time-qualified pairs, respectively. The timings are three-repetition
local medians from the Intel macOS / Python 3.12.16 review environment.

| Workload | Scope | Indexed / exhaustive median s | Indexed / exhaustive traced bytes | Indexed / exhaustive worker peak RSS bytes |
|---|---|---:|---:|---:|
| Separated | Candidate generation on prepared inputs | 0.0231 / 0.2015 | 360,476 / 360,396 | 41,705,472 / 43,098,112 |
| Separated | Full result | 0.4318 / 0.6187 | 6,403,203 / 6,403,147 | 46,510,080 / 46,080,000 |
| Coincident | Candidate generation on prepared inputs | 0.8063 / 0.8659 | 360,608 / 360,468 | 44,290,048 / 42,311,680 |
| Coincident | Full result | 1.2147 / 1.2559 | 6,403,275 / 6,403,219 | 45,993,984 / 47,505,408 |

Both traversals emitted identical output hashes for each benchmark row.
Full result includes input preparation and provenance, graph construction
and IDs. Isolated materialization from precomputed pairs was 0.1132 s
and 0.1086 s for the two workloads. End-to-end canonical serialization
was measured separately. Traced Python allocation was recorded on a
separate invocation. macOS process RSS was the worker's lifetime peak
before tracing, including fixture admission, dependency and process
overhead. The [raw equivalent benchmark](../../results/generated/alg01-f-freeze/review-inputs/equivalent-benchmark.json)
includes the individual timings, stages and digests. The indexed traversal
reduced work most when acquisition windows were separated. These results
apply to the measured synthetic workloads.

## Verification and reproduction

Use the approved pre-provisioned scientific environment in the checkout
under test. The focused Python suite passed all 51 tests in 4.43 s
(49 existing and two permutation cases). The consolidated offline suite
passed all 449 tests in 44.12 s. Ruff check and format passed. OpenAPI
formal validation passed. Python and Node passed 21 identity vectors
each. Node passed seven additional categorical ordering vectors.
Schema conformance passed 38 local references, 10 positive cases and 23
negative cases. The existing core independence probe successfully ran
with application, networking and database imports and socket connections
blocked. Repository-policy scans passed all 300 HEAD and index paths and
the candidate bytes passed the same path/content and size checks.

```sh
export GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONHASHSEED=0
export HYPOTHESIS_STORAGE_DIRECTORY="$scratch/hypothesis" COVERAGE_FILE="$scratch/coverage"
"$python" -B -m pytest -p hypothesis.extra.pytestplugin \
  backend/tests/scientific/test_alg01.py backend/tests/scientific/test_alg01_track_a.py
"$python" -B -m pytest -p pytest_cov.plugin -p hypothesis.extra.pytestplugin \
  --require-offline-tests -m 'not (performance or external or live_data)' \
  --cov=backend/app --cov=backend/scientific_core --cov=backend/scripts \
  --cov=validation/contracts --cov=contracts/api/v1 --cov-report=
"$python" -B validation/analytical/run_alg01.py "$scratch/experiment"
node validation/gee/javascript/verify_alg01_offline.cjs "$scratch/experiment" "$scratch/gee.json"
"$python" -B "$freeze/review-inputs/reproduce-canonical.py" "$scratch/canonical.json"
cmp "$scratch/canonical.json" evidence/test_reports/alg01-f-canonical.json
cmp "$scratch/gee.json" evidence/test_reports/alg01-f-gee.json
"$python" -I -B "$freeze/review-inputs/independence.py"
"$python" -B contracts/api/v1/check_examples.py --formal
"$python" -B validation/contracts/conformance.py
"$python" -B validation/contracts/identity_vectors.py
NODE_PATH="$node_deps" npm --prefix validation/contracts test
NODE_PATH="$node_deps" node validation/contracts/categorical_order.cjs
"$python" -B backend/scripts/check_repository.py --head
"$python" -B backend/scripts/check_repository.py --staged
"$python" -B "$freeze/review-inputs/verify-frozen.py" "$freeze/candidate-manifest.json"
```

The local QGIS replay uses the [documented QGIS workflow](../../validation/qgis/ALG01.md)
and the corrected experiment output. The regenerated experiment report
includes variable runtime data. Match the named artifact SHA-256 values
and scientific fields, along with the QGIS and scoped publication
evidence, during reproduction.

## R2 review controls and limits

The dedicated candidate worktree is reserved for read-only R2 review
after freeze. Keep parallel implementation sessions out of this
worktree while R2 is in progress. The independent review chat was idle
during the correction, and no parallel implementation chat was active
in the worktree at freeze. Use the read-only source overlay and verify
the detached manifest digest and the live inventory at both review
boundaries. A changed file, index, or new untracked path invalidates
the snapshot. Store all replay outputs outside the frozen packet, with
no implementation edits during the review.

Hosted Earth Engine execution and Docker-isolated verification remain
pending. Numerical checks use synthetic observations. They establish
agreement for the experimental spherical geometry and input scope.
Real-data association accuracy, opportunity, FRP harmonization and
native-footprint methods remain separate validation work.
