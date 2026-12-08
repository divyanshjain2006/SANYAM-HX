# Functional requirements

Draft for owner review. Source keys and section headings resolve through the [source inventory](../../research/research_notes/source_inventory.md). Priority and phase identify the planned delivery gate. Dependencies name other requirements, independent of implementation order within a phase.

## UI-001

**Explorer observation and association inspection** · P0 · Phase 1 · PROPOSED

Explorer SHALL expose satellite layers, timestamps, unmatched observations, candidate inspector and exports. Add footprint, opportunity, uncertainty, comparable FRP, calendars and regional statistics as their scientific modules qualify.

- **Rationale** — A map alone hides ambiguous associations and coverage.
- **Source** — SKH §§9.4–9.9; T §10
- **Audience** — All
- **Dependencies** — ALG-003,REP-001
- **Acceptance** — Selecting an edge shows both original records, evidence and run ID. Unavailable measurement or geometry appears explicitly. Export retains units and provenance.
- **Verification** — Map, inspector and export parity walkthrough.
- **Limitations** — Product-area name provisional. Later layers depend on their scientific release gates.

## RES-002

**Algorithm Comparison Laboratory** · P2 · Phase 5 · PROPOSED

Research Studio SHALL compare baseline, footprint, a justified published comparator and optional hybrid on the same frozen inputs, eligibility and reference populations. Display edges gained/lost, exclusions, task metrics and resource use.

- **Rationale** — Selection effects can masquerade as method improvements.
- **Source** — HX §§11,31–32; T §10
- **Audience** — Researchers
- **Dependencies** — EXP-001,VAL-001
- **Acceptance** — Changed input manifests prevent a like-for-like comparison label. Show paired failures and abstentions alongside aggregate metrics.
- **Verification** — Controlled comparison protocol review.
- **Limitations** — Published comparator pending suitability review.

## RES-003

**Sensitivity Analysis Laboratory** · P2 · Phase 5 · PROPOSED

Research Studio SHALL run versioned parameter sweeps and module ablations, retaining fixed controls, populations, failed runs, results and cost. Isolate each changed component or document interactions.

- **Rationale** — A threshold sweep answers a different question from removing a module.
- **Source** — SKH §§8.7–8.8; HX §32
- **Audience** — Researchers
- **Dependencies** — EXP-001,RES-001
- **Acceptance** — Every matrix cell resolves to a run or a recorded failure. A remapping ablation uses conservation metrics rather than association F1.
- **Verification** — Sweep manifest and matched-input audit.
- **Limitations** — Grid size, search range and compute budget require approval.

## EXP-001

**Experiment and evidence management** · P1 · Phase 5 · PROPOSED

Experiment management SHALL preserve protocols, immutable inputs, versioned configurations, runner environment, seeds, outputs, exclusion reasons, validation results and independent verification exports.

- **Rationale** — Reconstruction depends on data and execution history.
- **Source** — SKH §8.10; HX §§32–34,42
- **Audience** — Researchers
- **Dependencies** — REP-001
- **Acceptance** — The evidence explorer resolves a run and exports identifiers, checksums, CRS, timing, geometry, QA, parameters, versions and limitations for QGIS/GEE.
- **Verification** — Replay and cross-export completeness test.
- **Limitations** — Permissions and licenses can restrict redistribution of raw inputs.
