# SANYAM — Master Development Instructions

## 1. Project identity

Project: SANYAM
Scientific framework: SANYAM-HX

Purpose:
Develop a scientifically rigorous, explainable,
reproducible and uncertainty-aware framework for
harmonizing MODIS and VIIRS active-fire observations.

Target audiences:
- Scientists and researchers
- Emergency responders
- Firefighters
- Land managers

Scientific correctness takes priority over speed,
visual appearance and unnecessary complexity.

## 2. Mandatory task workflow

Before implementing any task:

1. Read AGENTS.md and relevant project documentation.
2. Inspect the current repository and Git status.
3. Understand the task requirements.
4. Identify scientific and technical assumptions.
5. Identify affected files and dependencies.
6. Define acceptance criteria.
7. Create an implementation and testing plan.
8. Implement only the approved task.
9. Execute applicable tests.
10. Report results, limitations and remaining risks.

Do not implement future modules prematurely.

Do not expand the approved scope without permission.

## 3. Scientific integrity

- Never fabricate satellite observations.
- Never fabricate scientific results.
- Never fabricate research papers or citations.
- Never invent scientific coefficients.
- Never invent accuracy percentages.
- Never silently change scientific equations.
- Never present experimental methods as established.
- Never treat synthetic results as real-world accuracy.
- Never guarantee universal 100% scientific accuracy.
- Never hide failed experiments.
- Preserve missing information as missing or unknown.
- Document assumptions, units and validity conditions.

Classify scientific methods as:

- ESTABLISHED
- PROPOSED
- EXPERIMENTAL
- REQUIRES_VALIDATION
- VALIDATED_WITHIN_DEFINED_SCOPE
- UNSUPPORTED

Every scientific method must have documented
references, assumptions and validation requirements.

## 4. Satellite scientific principles

The following rules are mandatory:

- Hotspot count is not physical fire count.
- Hotspot coordinates are not exact flame locations.
- Pixel footprints are not burned areas.
- No detection does not mean no fire.
- Valid non-detection is not proof of fire absence.
- VIIRS is not automatically ground truth for MODIS.
- MODIS is not automatically ground truth for VIIRS.
- Sensor agreement is not physical accuracy.
- FRP and FRE are different physical quantities.
- Do not sum instantaneous FRP across different
  acquisition times as one physical measurement.
- Do not automatically merge candidate associations
  into a confirmed physical fire event.

## 5. Data preservation and provenance

Original observations must remain immutable.

Preserve where available:

- Source asset
- Original observation identifier
- Satellite platform
- Sensor
- Product identifier
- Collection version
- Processing version
- Processing mode
- Acquisition timestamp
- Timestamp precision
- Native confidence
- Native QA flags
- Native FRP
- Original coordinates
- Geometry provenance
- Input checksum
- Processing-run identifier

Never silently substitute NRT, RT or URT data
for standard scientific products.

Never remove valid distinct observations simply
because they have similar coordinates or timestamps.

## 6. Architecture rules

Maintain separate top-level backend and frontend folders.

backend/scientific_core:
    Independent scientific processing package.

backend/app:
    Application services, API and persistence.

frontend:
    User interfaces and visualization.

contracts:
    Shared schemas, interfaces and API contracts.

The scientific core must not depend on:

- FastAPI
- React
- User authentication
- A running application server
- A running database
- Network availability for local-data operations

Keep scientific calculations separate from
application services and frontend visualization.

Use a modular monolith initially.

Do not introduce unnecessary microservices.

## 7. Scientific algorithms

Maintain a reproducible Haversine baseline:

- Maximum centroid distance: 2 km
- Maximum acquisition-time difference: 30 minutes

These are experimental baseline parameters,
not universal scientific constants.

Support configurable research parameters.

Preserve deterministic footprint-aware matching
as the proposed advanced association core.

Add probabilistic, Bayesian or learned algorithms
only when scientifically justified and evaluated.

Keep separate:

- Candidate generation
- Observation association
- Physical fire-event inference
- FRP measurement harmonization
- Observation opportunity
- Common-grid aggregation

Preserve many-to-many candidate relationships.

Do not force every observation into a match.

Do not report uncalibrated evidence scores
as scientific probabilities.

## 8. Geospatial requirements

- Use explicit coordinate reference systems.
- Use documented distance conventions.
- Never calculate physical area in degrees.
- Use appropriate equal-area or geodesic calculations.
- Preserve geometry quality and provenance.
- Handle invalid and missing geometries explicitly.
- Account for antimeridian crossings where applicable.
- Do not describe approximate rectangles as
  exact native satellite footprints.
- Do not use IoU as the sole association criterion.

Distinguish centroid distance, polygon separation,
IoU and directional overlap.

## 9. Configuration requirements

Scientific configurations must be:

- Explicit
- Validated
- Versioned
- Reproducible
- Exportable
- Independent of frontend presentation

Support purpose-specific presets for:

- Emergency response
- Firefighters
- Land management
- Scientific research

Support advanced research controls for:

- Association algorithm
- Distance thresholds
- Temporal thresholds
- Footprint overlap
- Geometry quality
- Satellite and product selection
- Observation uncertainty
- Grid resolution
- Measurement comparison settings

Reject scientifically incompatible configurations.

Never silently ignore user-selected parameters.

Operational interfaces must not present experimental
thresholds as validated emergency-response settings.

## 10. Missing data and observation opportunity

Distinguish:

- FIRE_DETECTED
- VALID_NON_DETECTION
- CLOUD_OBSCURED
- OUTSIDE_SWATH
- INVALID_OBSERVATION
- UNKNOWN

Do not infer observation opportunity solely
from detection-only CSV records.

Preserve unmatched and ambiguous observations.

Do not silently interpret missing FRP as zero.

## 11. Backend development standards

- Prefer simple, modular and testable Python.
- Use type annotations for public interfaces.
- Document scientific functions and their units.
- Keep business logic outside API route handlers.
- Validate all external inputs.
- Use explicit error handling.
- Separate raw and derived data.
- Avoid duplicated scientific implementations.
- Avoid unnecessary global state.
- Use deterministic execution where appropriate.

Do not add dependencies without justification.

Use approved dependency versions.

## 12. Frontend development standards

- Use React, Vite and JavaScript unless approved otherwise.
- Keep frontend and scientific calculations separate.
- Follow the agreed API contracts.
- Use reusable components.
- Clearly identify synthetic and mock data.
- Display loading, error and missing-data states.
- Explain scientific parameters using accessible language.
- Preserve uncertainty and provenance information.
- Do not represent missing observations as safe areas.
- Do not present experimental results as operational facts.

Provide simple operational views and advanced research views.

## 13. Testing requirements

Write tests appropriate to each module.

Required testing categories where applicable:

- Unit tests
- Integration tests
- Scientific correctness tests
- Analytical tests
- Synthetic-data tests
- Regression tests
- Property-based tests
- Performance tests
- Real-data evaluation

Test normal cases, edge cases and failure cases.

Never weaken a test simply to make an
incorrect implementation pass.

Never claim tests passed unless executed.

Report actual test commands and results.

Distinguish implemented, tested, verified
and scientifically validated capabilities.

## 14. Independent verification

Use appropriate independent methods:

- QGIS
- Google Earth Engine
- Analytical calculations
- Independent Python or statistical notebooks
- Suitable independent reference observations

Running identical code in multiple environments
is not independent algorithm verification.

Cross-platform agreement is not physical ground truth.

Document verification tolerances, assumptions,
coordinate systems and input datasets.

## 15. Experiment reproducibility

Every scientific experiment should preserve:

- Experiment ID
- Processing-run ID
- Dataset manifest
- Algorithm and configuration version
- Input checksums
- Output checksums where applicable
- Git commit
- Dependency versions
- Random seeds where applicable
- Execution parameters
- Validation results
- Exclusion reasons
- Known limitations

Store structured scientific evidence.

Avoid relying only on screenshots.

## 16. Repository responsibilities

backend/:
    Scientific and application implementation.

frontend/:
    User-facing application.

contracts/:
    Authoritative schemas and interface definitions.

research/:
    Literature, mathematics and scientific hypotheses.

validation/:
    Independent verification implementations.

experiments/:
    Experiment configurations and protocols.

datasets/:
    Dataset manifests and local data.

results/:
    Generated scientific outputs.

evidence/:
    Selected verification artifacts and reports.

docs/:
    Approved scientific and technical documentation.

deployment/:
    Deployment infrastructure.

Do not duplicate responsibilities unnecessarily.

## 17. Security and data management

- Never commit credentials.
- Never expose NASA API keys.
- Never expose Earthdata tokens.
- Never commit real .env files.
- Never commit virtual environments.
- Never commit large satellite datasets.
- Never expose secrets through logs.
- Use environment variables and managed secrets.
- Preserve original files and user changes.
- Do not perform large downloads without approval.
- Do not use paid cloud resources without approval.
- Do not bypass API rate limits.

Default automated tests must work offline.

Live-data tests require explicit authorization
and appropriate credentials.

## 18. Git safety

Before making changes:

- Inspect git status.
- Verify the repository.
- Verify the active branch.
- Preserve existing user modifications.

Use short-lived branches:

- feature/*
- research/*
- validation/*
- fix/*
- docs/*

Do not:

- Force-push.
- Reset user changes.
- Delete branches.
- Rewrite Git history.
- Clean untracked files.
- Overwrite local configuration.
- Modify unrelated files.
- Commit or push without explicit authorization.

Keep main stable and reviewed.

## 19. AI collaboration rules

Codex and Antigravity must not simultaneously
edit the same module without coordination.

Read current contracts before implementation.

Treat previous AI-generated code and research
as material requiring independent review.

Prefer evidence over AI agreement.

Challenge incorrect assumptions.

Do not introduce ML or deep learning simply
to make the project appear advanced.

## 20. Scientific and architectural decisions

Record important decisions in docs/decisions/.

Each decision should include:

- Decision ID
- Question
- Status
- Proposed approach
- Alternatives
- Supporting evidence
- Assumptions
- Trade-offs
- Validation requirements
- Limitations

Do not convert proposed decisions into accepted
decisions without project-owner approval.

## 21. Operational safety

SANYAM is a supplementary scientific and
situational-awareness platform.

It must not replace:

- Emergency services
- Incident-command systems
- Official evacuation instructions
- Professional firefighting assessments

Clearly communicate observation latency,
coverage limitations and uncertainty.

Never interpret absence of a hotspot as
proof that an area is safe.

## 22. Definition of done

A task is complete only when:

- Approved requirements are satisfied.
- Relevant code is implemented.
- Applicable tests have been executed.
- Results are documented.
- Scientific assumptions are recorded.
- Limitations are disclosed.
- Relevant contracts are updated.
- No unrelated files are changed.
- No credentials or large datasets are committed.
- Remaining validation work is explicitly identified.

## 23. Required completion report

At the end of every task, report:

1. Task objective
2. Implementation summary
3. Files created
4. Files modified
5. Scientific methods used
6. Assumptions and limitations
7. Dependencies added
8. Test commands
9. Actual test results
10. Independent verification status
11. Known issues and remaining risks
12. Git status
13. Recommended next task

Do not claim completion of work that was not performed.

## 24. Current development stage

Current stage: Repository foundation.

Production scientific modules must not be
implemented until their requirements, methodology
and acceptance criteria are approved.

Do not initialize additional frameworks,
install unnecessary dependencies or build future
modules without a specific approved task.

