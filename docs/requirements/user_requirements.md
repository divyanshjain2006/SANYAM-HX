# User requirements

Draft for owner review. Source keys and section headings resolve through the [source inventory](../../research/research_notes/source_inventory.md). Priority and phase identify the planned delivery gate. Dependencies name other requirements, independent of implementation order within a phase.

## SAFE-001

**Shared operational interpretation** · P0 · Phase 1 · PROPOSED

All audience views and exports SHALL label acquisition time, freshness, uncertainty, coverage and evidence type. Explain that missing detections cannot establish safety and that official incident guidance takes precedence.

- **Rationale** — Latency and partial coverage can mislead time-critical users.
- **Source** — G §§4,21; SKH §§1.6,9.8
- **Audience** — All
- **Dependencies** — DAT-001
- **Acceptance** — An empty or cloud-obscured AOI cannot be labelled safe. A footprint, candidate, FRP value and synthetic benchmark are labelled with their distinct meanings.
- **Verification** — Scenario-based review of maps, alerts and exports.
- **Limitations** — A satellite indicator cannot establish tactical safety.

## USR-001

**Responder monitoring** · P1 · Phase 7 · PROPOSED

Responders SHALL see recent and unmatched detections, acquisition and availability times, latency, AOI and gaps. Opt-in area notifications SHALL include source, age and coverage and handle duplicate deliveries.

- **Rationale** — Responders need timely observations without false reassurance.
- **Source** — T §9; SKH §§9.3–9.4
- **Audience** — Emergency responders
- **Dependencies** — SAFE-001,UI-001
- **Acceptance** — A late unmatched observation remains visible with age. A repeated delivery of the same notification has a stable identity.
- **Verification** — Delayed, duplicate and missing-coverage walkthrough.
- **Limitations** — No warning delivery time or fire confirmation is guaranteed.

## USR-002

**Firefighter situational awareness** · P1 · Phase 7 · PROPOSED

The map SHALL show a recent timeline, platform, footprint quality, coverage and FRP limitations. Optional weather and terrain overlays SHALL carry source, timestamp and scale.

- **Rationale** — Context from different sources can appear contemporaneous.
- **Source** — T §9; SKH §§9.4–9.6
- **Audience** — Firefighters
- **Dependencies** — SAFE-001,UI-001
- **Acceptance** — A stale weather layer and centroid-only observation remain visibly distinct from contemporaneous native footprints.
- **Verification** — Field-persona walkthrough with delayed and missing layers.
- **Limitations** — No tactical routing, safety clearance or life-preservation claim.

## USR-003

**Land management interpretation** · P1 · Phase 4 · PROPOSED

Users SHALL compare seasonal calendars and regions with usable-overpass denominators, sensor availability, land cover and exportable statistics. Flag candidate agricultural activity and persistent anomalies with evidence.

- **Rationale** — Repeated industrial heat and changes in coverage can resemble burning trends.
- **Source** — T §9; SKH §§9.7–9.9
- **Audience** — Land managers
- **Dependencies** — AGG-003
- **Acceptance** — An uncovered season is distinguishable from covered non-detections. Attribution without independent evidence remains unresolved.
- **Verification** — Regional comparison and export review.
- **Limitations** — Detections alone cannot determine burning purpose.

## USR-004

**Researcher control and evidence** · P1 · Phase 5 · PROPOSED

Researchers SHALL access applicable controls, method provenance, algorithm comparisons, sensitivity, ablation, run history, independent verification and reproducible exports through one engine.

- **Rationale** — A result must be explainable and repeatable beyond the UI.
- **Source** — T §9; HX §§32,41–43
- **Audience** — Scientists
- **Dependencies** — RES-001,EXP-001
- **Acceptance** — A researcher restores a completed run and follows a displayed edge to both source observations and method version.
- **Verification** — End-to-end replay and provenance inspection.
- **Limitations** — Comparison depends on shared input scope and appropriate reference data.
