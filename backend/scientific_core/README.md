# Scientific Python core

The core admits and preserves records defined by Common Observation Schema
v0.1.0. It runs in Python 3.12 without application services. These interfaces
implement record and evidence rules for the approved contract and execute
the experimental ALG-01 centroid comparator. Footprint geometry, product
qualification and real-data validation have separate gates.

## Setup and execution

Keep the checkout and its authoritative `contracts/` directory together. The
installer registers the absolute `backend/` path in the active virtual
environment with a path-only `.pth` file. Imports and default synthetic fixture
locations then work from any working directory. Re-run the installer after
moving the checkout. This is a checkout-backed installation.
Use a separate virtual environment for each worktree. Registering a second
checkout in the same environment replaces the first registration. The
verification script starts by checking the package import and schema paths
against the checkout under test. The read-only check also works on its own
with the installer script's `--check` option.

Run setup from the repository root. Use the existing repository `.venv` for
development. An independent scientific runtime needs only the scientific lock.
Install from an approved wheelhouse to provision without network access.

```sh
python3.12 -m venv .venv
.venv/bin/python -B -m pip --isolated install --no-index \
  --find-links=/absolute/path/to/approved/wheels --only-binary=:all: \
  --require-hashes -r backend/requirements/scientific-core.lock
.venv/bin/python -B backend/scripts/install_scientific_core.py

core_python="$PWD/.venv/bin/python"
"$core_python" -I -B -m scientific_core schema-version
"$core_python" -I -B -m scientific_core validate-synthetic
"$core_python" -I -B -m scientific_core validate-observation /absolute/path/to/observation.json
"$core_python" -I -B -m scientific_core validate-config /absolute/path/to/config.json
"$core_python" -I -B -m scientific_core sha256 /absolute/path/to/source
```

`validate-synthetic` accepts paired `--bundle` and `--artifacts` arguments
for a local copy of the synthetic fixture format. Defaults point to the two
checked-in fixtures. Successful commands emit one JSON object to stdout.
Diagnostics go to stderr with a category, code, message and JSON Pointer.
Exit codes are **0** for success, **1** for rejected data, **2** for invalid
usage and **3** for local I/O errors. Record and configuration commands declare
`RECORD_LOCAL` scope. Full linkage requires all relevant bundle records and
explicitly supplied artifact bytes.

## Python interfaces

| Interface | Responsibility |
|---|---|
| `parse_json`, `read_json` | Admit strict UTF-8 JSON. Reject duplicate keys, non-finite numbers, unsafe integer tokens and invalid Unicode. |
| `validate_structure(record_type, payload)` | Use the checked-in Draft 2020-12 schema and Gregorian UTC format checker. The reference registry resolves local definitions without network fallback. |
| `Record(record_type, payload)` | Enforce exchange structure and record-local invariants. The typed `RecordType` enumerates all 13 P0 models. Schema-defined values are kept in an immutable mapping with nested immutable mappings and tuples. `to_dict()` returns a detached exchange projection. |
| `reconcile_observation(published, proposed)` | Return the existing record on canonical replay. Raise a conflict on an incompatible projection of the same observation identity. Cross-source equivalence is carried separately in `IdentityAssessment`. |
| `ScientificBundle(payload, artifacts)` | Verify referenced records, origin, source relationships, identities, supplied bytes, provenance, run and configuration compatibility, and association results. Artifact keys resolve only from the caller’s byte mapping, which the bundle retains as an immutable snapshot. |
| `load_synthetic_bundle()` | Check the approved synthetic graph, source ordinals and original fixture tokens, input manifests, output projections and replay evidence. |
| `validate_configuration(payload)` | Validate the selected parameter branch and verify or compute its canonical identifier. Preserve the supplied list order in the exchange projection. The identity recipe normalizes declared sets. |
| `haversine_configuration(...)` | Materialize the experimental inclusive 2,000 m and 1,800 s gates with reported UTC representatives. The caller supplies the method version, radius in metres and optional exact product descriptor IDs. |
| `identity`, `sha256_file` | Generate version 1 identities and hash exact source bytes. Identity helpers taking individual fields or mappings expect documented identity preimages. `new_run_id()` generates an independent UUIDv4 attempt identity. |
| `timestamps.parse_utc`, `timestamps.has_reported_time` | Parse Gregorian UTC Z labels through microsecond precision and check minute-or-finer representative availability. |

The record model uses one typed wrapper for RawAsset, ProductDescriptor,
SourceRecordReference, Observation, NativeMeasurement, NativeConfidence,
GeometryRecord, QCResult, AssociationConfig, ProcessingRun,
CandidateAssociation, AssociationDisposition and IdentityAssessment. This
keeps field and nullability definitions in the schema. The CLI and Python
entry points share the same validation logic.

```python
from scientific_core import load_synthetic_bundle, validate_configuration

bundle = load_synthetic_bundle()
first = bundle.data["observations"][0]
published = bundle.records[first["observation_id"]]
config = validate_configuration(bundle.to_dict()["configs"][0])
print(published.identifier, config.identifier)
```

## ALG-01 centroid candidates

```python
from scientific_core import haversine_configuration, identity, load_synthetic_bundle
from scientific_core.matching.baseline import ALGORITHM_VERSION, REFERENCE_RADIUS_M, run_baseline

bundle = load_synthetic_bundle()
config = haversine_configuration(
    earth_radius_m=REFERENCE_RADIUS_M,
    algorithm_version=ALGORITHM_VERSION,
)
result = run_baseline(bundle, config, run_id=identity.new_run_id())
print(result.to_dict()["candidate_associations"])
```

Pass an admitted `ScientificBundle` and a validated `AssociationConfig`.
`run_baseline` returns an immutable `AssociationResult` containing eligible
many-to-many edges, one disposition for every supplied observation, and
an input provenance envelope. `sensitivity_grid` accepts 16 unused attempt
IDs in distance-major order and yields one result per gate combination.
For a standard-only study, pass the exact qualified STANDARD descriptor
IDs as `product_descriptor_ids`. Omission selects the unrestricted baseline
scope. The configuration helper does not infer processing mode from an
observation timestamp, sensor or product label. Track D owns canonical
`ProcessingRun` publication and output artifacts. Effective result
configurations use identity-v1 set ordering. Hash the whole envelope
with `sha256(identity.canonical_bytes(result.to_dict()))` for exact
attempt replay checks. See the [BE-01 canonical publication handoff](../../docs/algorithm/alg01-f-handoff.md#track-d-be-01-canonical-result-publication), the
[Track A compatibility assessment](../../docs/algorithm/alg01-track-a-compatibility.md),
[mathematical specification](../../research/mathematical_models/alg01-harmonization.md)
and [review handoff](../../docs/algorithm/alg01-review.md).

## Scientific scope and remaining gates

- RFC 8785 preserves code-point distinctions and canonicalizes decoded
  numbers within the approved domain. Source tokens and byte references
  preserve the original values. Identity v1 compares categorical confidence
  values by Unicode code point and orders confidence-filter objects by their
  canonical bytes. [Identity and deduplication](../../docs/architecture/common-observation-schema.md#identity-and-deduplication)
- Source-record integer fields retain exact-integrality checks at JSON
  admission. Integral decimal and exponent spellings are valid within the
  schema range. Fractional tokens that would round to integers cannot become
  record indices. Python callers should use the strict parser on original JSON
  text because a previously rounded float cannot reconstruct its source token.
  Only the indexing step converts an admitted synthetic CSV ordinal to an
  integer. The source artifact and its checksum remain unchanged.
- The UTC parser retains the distinction between reported representatives,
  quantization intervals, acquisition support and missing time. Minute
  anchors convey minute precision. A coarse or unresolved time can make
  an association unevaluable. The core performs no interval-aware matching.
- Configuration validation and checks on supplied result evidence establish
  contract consistency. ALG-01 executes only `HAVERSINE_BASELINE` at
  version `alg-01-v1`. Geometry-based methods require separate numerical
  validation. Product-specific confidence schemes, source units and viewing
  geometry require qualified inputs.
- Geometry checks cover CRS84 exchange constraints, provenance, linked
  support and ring closure. Topology, winding, antimeridian and polar
  geometry, distances and areas need the future geometry implementation.
- Algorithms must establish candidate search completeness before declaring
  an observation unmatched. Bundle admission checks run status, evidence
  references, eligibility prerequisites and edge consistency. It cannot
  independently prove search completeness, provenance authenticity, physical
  fire identity or calibration. Shared retrieval lineage is preserved for
  later attribution.
- The generic bundle verifies exact supplied bytes and treats artifact
  encodings as opaque. The approved synthetic loader additionally checks
  its known manifest and output encodings. Real adapter and persistence
  layers must validate their own encodings and enforce append-only publication.

## Development verification

With approved dependency access, use the full verification lock and Node.js 24.
Run in Codespaces with the committed Task 009 revision checked out.

```sh
.venv/bin/python -B -m pip --isolated --disable-pip-version-check install \
  --only-binary=:all: --require-hashes -r backend/requirements/development.lock
npm --prefix validation/contracts ci --include=dev --ignore-scripts --no-audit --no-fund
.venv/bin/python -B backend/scripts/install_scientific_core.py
.venv/bin/python -B backend/scripts/verify_environment.py
COVERAGE_FILE=/tmp/sanyam-task009.coverage bash backend/scripts/verify.sh
```

The existing hosted job archives the scientific source and installs its path
during image provisioning. The isolated container then runs the same suite
as a non-root user with a read-only root and writable temporary storage.
The two coverage summaries describe production Python and verification
Python separately. Record the actual hosted verification result for the
committed revision before accepting Task 009.
