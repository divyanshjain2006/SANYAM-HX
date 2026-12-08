# SANYAM Development Plan

## Phase 0 — Repository foundation

- [ ] Task 001: Repository initialization
- [ ] Task 002: Repository structure
- [x] Task 003: Repository Foundation Review
- [ ] Task 004: Reproducible Development Environment and Dependency Management
- [ ] Task 005: Scientific requirements
- [ ] Task 006: Common observation schema
- [ ] Task 007: API and data contracts
- [ ] Task 008: Testing and CI infrastructure

### Task 004 acceptance criteria

- Prepare a minimal dev container and document Linux x86-64, Python 3.12.x,
  Node.js 24.x LTS, npm, Git, and a repository-local Python venv with pip.
- Document dependency ownership and locking, sanitized environment variable
  names, ignored local storage, and directory responsibilities.
- Check ignore behavior with hypothetical paths under case-sensitive Git
  settings, including paths that must remain trackable.
- Provide a standard-library environment checker runnable without credentials,
  data, or network access.
- Preserve the scaffold and keep application, ingestion, and scientific code
  out of this task.
- Build and open the container from a clean revision in GitHub Codespaces.
  Confirm a non-root user, verify the checker succeeds with network access
  disabled after provisioning, and record exact tool and image versions.
  Task 004 stays open until this execution evidence is reviewed.

The Codespaces runtime check passed at the recorded revision. See the
[environment decision addendum](docs/decisions/0001-development-environment.md).
The owner deferred the blocked isolated-network check to Task 008. Exact
resolved image provenance and clean-checkout evidence remain outstanding.

### Task 005 review gate

The [scope and priorities](docs/requirements/scope_and_priorities.md),
[source inventory](research/research_notes/source_inventory.md), scientific audit,
requirements matrix and decision register form the review package. Check
source traceability, module-specific acceptance, product applicability,
uncertainty, audience safety and phase assignments. Record owner dispositions
before marking this task complete or approving the Task 006 schema.

### Task 007 review gate

Review the [OpenAPI contract](contracts/api/v1/openapi.json), [application
interface](docs/architecture/api-interface.md) and [API acceptance
checklist](docs/requirements/api-contract-acceptance.md). Record owner
disposition before marking Task 007 complete or treating the transport as
approved for backend and mock frontend development.

### Task 008 verification carryover

Re-run the post-provisioning verifier in a genuinely network-isolated
environment and retain the isolation mechanism, runtime output and exit status.

The [Task 008 test policy](docs/requirements/testing-and-quality.md) and
[execution record](evidence/test_reports/task-008.md) describe local
verification. Review the dependency locks, repository guard and Linux
workflow. Keep Task 008 open until the intended committed revision has
an actual hosted CI result. Owner disposition is required for Task 004's
unavailable historical metadata.

## Phase 1 — Baseline Explorer

- [ ] Scientific core foundation
- [ ] Application backend foundation
- [ ] Frontend foundation
- [ ] FIRMS MODIS ingestion
- [ ] FIRMS VIIRS ingestion
- [ ] Raw-data preservation
- [ ] Standardization
- [ ] Product-aware quality control
- [ ] Haversine baseline
- [ ] Configurable thresholds
- [ ] Many-to-many candidate associations
- [ ] Interactive hotspot explorer
- [ ] Scientific exports
- [ ] Baseline validation

## Phase 2 — Native scientific data

- [ ] MODIS HDF4 ingestion
- [ ] VIIRS NetCDF ingestion
- [ ] Native product metadata
- [ ] Geolocation products
- [ ] Fire masks and QA

## Phase 3 — Footprint harmonization

- [ ] Footprint reconstruction
- [ ] Spatial indexing
- [ ] Polygon intersection
- [ ] Overlap metrics
- [ ] Footprint-aware association
- [ ] Geometry uncertainty
- [ ] QGIS verification

## Phase 4 — Scientific harmonization

- [ ] Observation opportunity
- [ ] FRP observation operators
- [ ] Measurement comparison
- [ ] Conservative spatial remapping
- [ ] Common-grid aggregation
- [ ] Historical burning activity

## Phase 5 — Research Studio

- [ ] Algorithm selection
- [ ] Advanced configuration
- [ ] Algorithm comparison
- [ ] Sensitivity analysis
- [ ] Ablation studies
- [ ] Experiment history
- [ ] Evidence explorer
- [ ] Reproducible exports

## Phase 6 — Advanced research

- [ ] Adaptive matching
- [ ] Probabilistic association
- [ ] Confidence calibration
- [ ] Independent satellite evidence
- [ ] Cross-region validation
- [ ] SANYAM-HX evaluation

Advanced methods require scientific justification.

## Phase 7 — Application refinement

- [ ] Emergency response mode
- [ ] Firefighter mode
- [ ] Land management mode
- [ ] Scientific research mode
- [ ] Accessibility
- [ ] Performance optimization
- [ ] Security review

## Phase 8 — Scientific release

- [ ] Independent verification
- [ ] Scientific validation report
- [ ] Complete documentation
- [ ] Reproducibility package
- [ ] Research manuscript
- [ ] Deployment
- [ ] Release review

## Task completion rule

Only mark a task complete after reviewing its
implementation, tests, evidence and acceptance criteria.

