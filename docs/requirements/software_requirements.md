# Software requirements

Draft for owner review. Source keys and section headings resolve through the [source inventory](../../research/research_notes/source_inventory.md). Priority and phase identify the planned delivery gate. Dependencies name other requirements, independent of implementation order within a phase.

## ARCH-001

**Independent scientific engine** · P0 · Phase 0 · PROPOSED

The modular monolith SHALL keep backend/scientific_core independent of backend/app, frontend, FastAPI, React, authentication, network and running servers/databases for local-data work.

- **Rationale** — Researchers need the same science outside a web session.
- **Source** — G §§6,16; HX §§35–36
- **Audience** — Engineers and researchers
- **Dependencies** — —
- **Acceptance** — A clean Python process runs a local fixture without importing application packages or connecting to services.
- **Verification** — Dependency review and isolated integration test.
- **Limitations** — Native readers may require optional local libraries.

## API-001

**Shared scientific call paths** · P0 · Phase 1 · PROPOSED

Python functions SHALL provide the canonical processing entry point. CLI commands, notebooks, tests and application services SHALL delegate to it. Shared versioned contracts belong under contracts/.

- **Rationale** — Multiple implementations can produce different science from identical settings.
- **Source** — HX §§35,37; SKH §10.6
- **Audience** — Engineers and researchers
- **Dependencies** — ARCH-001
- **Acceptance** — A given fixture and configuration yields equivalent outputs and provenance through each supported entry point. Unsupported contract versions fail clearly.
- **Verification** — Contract and integration tests across adapters.
- **Limitations** — Detailed schemas and transport design belong to Tasks 006–007.

## REP-001

**Versioned run identity** · P0 · Phase 1 · PROPOSED

Every run SHALL export a validated canonical configuration, algorithm version, run and experiment identities as applicable, dataset manifest, input/output checksums, Git revision, tool versions, seed where used, exclusions and limitations.

- **Rationale** — A map image cannot reproduce a scientific result.
- **Source** — HX §§14,42; G §§5,15
- **Audience** — All
- **Dependencies** — ARCH-001
- **Acceptance** — Replay resolves source assets and reproduces outputs within declared deterministic or numerical conventions. Changed scientific parameters produce a distinct run identity.
- **Verification** — Manifest replay and checksum comparison.
- **Limitations** — External archives and floating-point libraries can change.

## RES-001

**Scientific configuration applicability** · P0 · Phase 1 · PROPOSED

The configuration validator SHALL reject incompatible, unknown or inactive scientific options and version every preset. A parameter change SHALL invalidate its dependent outputs as specified below.

- **Rationale** — Silent defaults obscure scientific differences.
- **Source** — T §8; G §9; HX §§9,16–23
- **Audience** — Researchers and engineers
- **Dependencies** — REP-001
- **Acceptance** — Centroid-only mode rejects overlap settings. An FRP time gate does not change stored spatial candidates. An exported preset round-trips with units.
- **Verification** — Parameter matrix and dependency-invalidation tests.
- **Limitations** — Preset selection conveys purpose only. Threshold validation remains task-specific.

## SEC-001

**Credentials, privacy and input integrity** · P0 · Phase 0 · PROPOSED

Services SHALL validate external inputs, verify checksums, keep credentials in managed secrets, redact logs and minimize storage of user AOIs and notification destinations. Restrict private preferences and define retention before enabling alerts.

- **Rationale** — Scientific exports and logs can leak access tokens or sensitive operational locations.
- **Source** — G §17; SKH §10.10; T §12
- **Audience** — All
- **Dependencies** — ARCH-001
- **Acceptance** — Malformed input is rejected before publication. Synthetic secret markers and private destination identifiers are absent from exported artifacts and logs.
- **Verification** — Negative input, access-control and redaction tests using fake values.
- **Limitations** — External access terms and privacy retention period require review.

## Applicability and recomputation for RES-001

Every scientific control has units, an allowed domain, a default or explicit unset state, and an algorithm/configuration version. Reject inconsistent time intervals, invalid coordinates, unsupported product/mode combinations, overlaps outside [0,1], nonpositive resolution and negative tolerance. Record why a control is unavailable. New runs can reuse an artifact only when its full inputs, configuration and code dependencies are identical.

| Control | Applies to | First affected output and reusable evidence |
|---|---|---|
| Platform, product, collection, processing type, AOI and observation date window | All scientific selections | Re-evaluate input eligibility and downstream results. Immutable assets and compatible decoded records remain reusable. |
| Native confidence, view angle, day/night | Product-aware QC or a declared measurement subset | Recompute affected eligibility and dependent comparisons. Preserve raw flags. Never quietly apply a MODIS confidence threshold to VIIRS classes. |
| Association algorithm, spherical or ellipsoidal distance, radius where applicable, maximum centroid km, maximum acquisition difference in minutes | Fixed centroid/time baseline, or explicitly defined alternatives | Recompute eligible pairs and dependent edges. A geodesic alternative gets its own method identity. Footprint search cannot inherit a hard centroid exclusion. |
| Reconstruction tier, geometry uncertainty, minimum IoU, minimum smaller-footprint overlap, directional overlaps, maximum polygon separation in metres | Geometry-enabled methods | Rebuild changed footprints/index or rescore cached complete candidates. A looser search tolerance requires new retrieval unless cached bounds cover it. |
| Priors, model/calibration version, supplementary evidence sources | Approved hybrid/uncertainty methods | Recompute affected evidence, probabilities and abstentions. Reuse raw features only when provenance and support still match. |
| FRP comparison method, FRP-specific temporal and angle gates | Measurement comparisons | Recompute measurement eligibility, operator output and dependent aggregates. If a wider measurement window needs previously absent pairs, regenerate the required candidate set. |
| Grid resolution, CRS, origin and aggregation period | Remapping, opportunity and historical analysis | New grid invalidates spatial allocations. A changed period can reuse compatible per-overpass allocations and opportunities. |
| Map pan/zoom, layer visibility, palette, sort and display-only timeline | Presentation of an existing run | No scientific recomputation. Label the displayed subset and retain the run ID. Using the view extent or time selection as a new scientific AOI/window creates a new run. |

All four audience presets resolve to the same validated configuration format and engine. Advanced research controls expose only method-relevant settings. Presets with experimental parameters carry their maturity and limitations.
