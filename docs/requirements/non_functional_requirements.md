# Non functional requirements

Draft for owner review. Source keys and section headings resolve through the [source inventory](../../research/research_notes/source_inventory.md). Priority and phase identify the planned delivery gate. Dependencies name other requirements, independent of implementation order within a phase.

## NFR-001

**Numerical and scientific correctness** · P0 · Phase 1 · PROPOSED

Each method SHALL publish units, reference geometry, domain, precision and a justified absolute or relative tolerance before testing.

- **Rationale** — Floating-point agreement has meaning only against a reference convention.
- **Source** — G §§13–14; HX §§29–33
- **Audience** — Researchers and engineers
- **Dependencies** — VAL-001
- **Acceptance** — Boundary, missing-data, denominator-zero, invalid geometry and analytical known-answer cases have specified outcomes. Undefined metrics are explicitly missing.
- **Verification** — Unit, property-based, regression and scientific review.
- **Limitations** — Tolerances depend on method, CRS and reference quality.

## NFR-002

**Reliable recovery and integrity** · P0 · Phase 1 · PROPOSED

Processing SHALL preserve immutable inputs, reject checksum mismatch, and distinguish incomplete, failed and completed runs. Retried or concurrent imports SHALL retain distinct valid records without duplicate publication.

- **Rationale** — Partial results can bias later research.
- **Source** — SKH §§6.12,10.10; G §5
- **Audience** — Engineers
- **Dependencies** — REP-001
- **Acceptance** — Interruption before publication leaves no successful partial output. Retry reproduces a complete manifest and preserves the failure reason.
- **Verification** — Failure injection, integration and concurrency tests.
- **Limitations** — Storage-specific transaction design is deferred.

## NFR-003

**Accessibility and explainability** · P0 · Phase 1 · PROPOSED

The UI SHALL support keyboard operation, text equivalents for map-only evidence, visible units, accessible labels and loading, error, empty and unknown states distinguishable without colour.

- **Rationale** — Users must interpret uncertainty regardless of interaction mode.
- **Source** — SKH §9.12; T §12
- **Audience** — All
- **Dependencies** — SAFE-001
- **Acceptance** — Keyboard-only users can select an observation, read uncertainty and export its evidence. Failed loads never appear as zero detections.
- **Verification** — Keyboard, screen-reader and error-state walkthroughs.
- **Limitations** — Accessibility conformance target awaits owner review.

## PERF-001

**Scalability and resource measurement** · P1 · Phase 5 · PROPOSED

Benchmarks SHALL report input size/density, candidate count, wall time, peak memory, throughput, hardware, software and exclusions for indexed and reference paths.

- **Rationale** — Dense candidate graphs can exhaust memory even with a spatial index.
- **Source** — HX §§31,39; T §12
- **Audience** — Engineers and researchers
- **Dependencies** — REP-001
- **Acceptance** — A size series and dense worst-case report include failure limits and candidate completeness. Exhaustion returns an explicit incomplete run.
- **Verification** — Resource profiles, stress and regression benchmarks.
- **Limitations** — Latency, memory and throughput targets TBD after representative measurements.

## NFR-004

**Portable offline operation and maintainability** · P0 · Phase 0 · PROPOSED

Local scientific processing SHALL run from versioned local assets without credentials or network. Document version compatibility, independent package boundaries, units and migration behavior. Keep new dependencies scoped and justified.

- **Rationale** — Portability and reproducibility depend on runtime and native drivers.
- **Source** — G §§6,11,17; HX §§35,38–40
- **Audience** — Engineers and researchers
- **Dependencies** — ARCH-001
- **Acceptance** — Target Linux x86-64 Codespaces, verify supported versions and run fixtures with networking disabled. Unsupported versions fail explicitly. Mac editing is supported as a workflow.
- **Verification** — Import-boundary checks, manifest compatibility and isolated-network replay.
- **Limitations** — Task 004 runtime evidence is limited to the verifier. Native Mac execution and offline isolation remain unverified.
