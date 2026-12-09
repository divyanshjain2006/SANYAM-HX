# SANYAM Development Plan

## Phase 0 — Repository foundation (accepted 2026-12-08)

- [x] Task 001: Repository initialization
- [x] Task 002: Repository structure
- [x] Task 003: Repository Foundation Review
- [x] Task 004: Reproducible Development Environment and Dependency Management
- [x] Task 005: Scientific requirements
- [x] Task 006: Common observation schema
- [x] Task 007: API and data contracts
- [x] Task 008: Testing and CI infrastructure

### Acceptance and evidence

The owner accepted the environment, 38 requirements and priorities,
scientific schema v0.1.0, API v1 and verification policy for initial
development. Verification approval covers the locked development tools,
scientific testing policy, security guard, 512 KiB limit and hash-pinned
SKH exception, and network-isolated GitHub Actions verification. Repository initialization and the directory scaffold are
present in Git. Task 003 review remains complete. Task 004 uses the
original runtime report, the explicit historical metadata exception and
the later verification records. Task 006B checks and Task 008B's correction
and hosted isolation pass are recorded in the
[hosted verification evidence](evidence/test_reports/task-008b-hosted-ci.md).
Scientific maturity and open research gates remain in the
[decision register](docs/decisions/scientific_decision_register.md).

### Tasks 009 and 010 handoff

- Task 009 can begin the independent Python scientific core for approved
  contracts, local synthetic fixtures, provenance and semantic validation.
  Add baseline numerical behavior only under its documented radius,
  tolerance and validation criteria. Real ingestion remains gated by
  product qualification.
- Task 010 can begin React and JavaScript development against the approved
  OpenAPI operations and synthetic exchanges. Verify generated-client
  compatibility or the chosen client bindings and then test HTTP behavior
  against an implemented service. Keep synthetic status visible.
- After merging the closure via PR, branch separately from the same main
  revision under `feature/task-009-scientific-core` and
  `feature/task-010-frontend`. Coordinate any shared contract changes
  through owner-reviewed versioned changes.
- With each production path, extend Ruff and Python coverage targets,
  pytest discovery as needed, the offline archive allowlist in
  `backend/scripts/verify_offline.sh`, and hosted verification. Add frontend
  lint, test and build checks and a locked frontend install when introduced.
  The current snapshot contains verification code and fixtures only.
  Maintain offline default tests and separate numerical and real-data
  scientific evidence.

## Phase 1 — Baseline Explorer

- [x] Task 009 · Scientific core foundation (accepted and merged 2026-12-09). Post-merge verification on `22d8da5189060888f2944ce3efdb6b01719ba57b` passed 178 tests in 12.14 seconds with 91% production and 84% verification-code coverage. [Acceptance evidence](evidence/test_reports/task-009-hosted-acceptance.md) · [Post-merge workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48259878802)
- [x] Task 010 · Frontend foundation (accepted, merged and post-merge verified 2026-12-09 at `a0354426f55c5e0964176fd4103edc5953df43b3`). [Acceptance evidence](evidence/test_reports/task-010-frontend-acceptance.md) · [Foundation workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48264456031) · [Frontend workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48264455974)
- [ ] Task 010B · Application backend foundation (independently accepted for the local synthetic scope). Hosted verification passed on implementation revision `775f71c98d21dcd885b395a7e4a9c39bca7f1cd3`. Integrated verification, final merge approval and post-merge verification are pending. [Acceptance evidence](evidence/test_reports/task-010b-backend-acceptance.md) · [Foundation workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48344359174) · [Frontend workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48344358960)
- [x] Task 011A · Scientific FIRMS qualification (accepted, merged and post-merge verified at `9ea314d1a1e0b2a39ae9d6fb72a45f96a261da20`). Sample acquisition remains separately gated. [Acceptance evidence](evidence/test_reports/task-011a-firms-acceptance.md) · [Foundation workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48341618131) · [Frontend workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48341618257)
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

### Upcoming Phase 1 tasks

- [ ] 010UX-A · Leaflet lifecycle and functional presentation corrections.
- [ ] 010UX-B onward · Frontend visual and usability redesign.
- [ ] 011B1-A · Bounded acquisition mechanism.
- [ ] 011B1-R · Independent offline acquisition verification.
- [ ] 011B1-B · NASA sample acquisition after separate owner authorization.
- [ ] 011B2 · Scientific sample qualification.
- [ ] 011B3 · Production ingestion.
- [ ] 011C · Standardization and product-aware QC.
- [ ] 012 · Baseline numerical matching and independent validation.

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

