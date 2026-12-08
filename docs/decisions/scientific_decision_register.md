# Scientific decision register

Draft at Task 005. ADR-0001 already identifies the development environment. SD identifiers are reserved for scientific decisions. Existing project constraints appear in AGENTS.md. A proposed implementation that satisfies a constraint still needs explicit owner disposition. The owner dispositions below record design approval separately from scientific maturity.

| ID and question | Status and proposed approach | Alternative, assumption and trade-off | Evidence, release gate and limitation |
|---|---|---|---|
| SD-001 · What is the initial comparison unit? | PROPOSED · Keep immutable sensor observations and separate derived candidate edges. | Event-first storage simplifies summaries but assumes identity before validation. | SKH §§5.5,7.4, HX §20. Task 006 schema preserves identity, provenance and ambiguous or unmatched observations. |
| SD-002 · What is the fixed comparator? | EXPERIMENTAL · Preserve Haversine 2 km and 30 minutes with inclusive configurable gates. | An ellipsoidal comparator can improve distance fidelity at added complexity. A spherical radius convention must be recorded. | SKH §7.2, HX §9, G §7. Approve radius, precision and boundary handling after analytical checks. Defaults have no operational validation. |
| SD-003 · What is the advanced deterministic association? | PROPOSED · Index feasible footprint envelopes, then apply time and multiple overlap/separation measures. | Centroid prefilter can lose elongated overlaps. IoU alone penalizes containment. Geolocation availability limits coverage. | SKH §7.3, HX §§16,18. Compare exhaustive candidate recall and independently labelled associations by geometry tier. The owner approved the future geometry-first direction. |
| SD-004 · Which products can support opportunity and geometry? | UNDER_RESEARCH · Require collection-specific L2 masks, matched geolocation and QA. | Detection-only rapid records provide a simpler point baseline. Daily composites change temporal support. | SKH §§3.8,13.5, HX §§7,17. Verify availability, field definitions, overpass identity and coverage against actual metadata. |
| SD-005 · How should FRP be compared? | REQUIRES_VALIDATION · Start with matched native MW and declared support. Gate sensor-specific forward operators separately. | Latent physical FRP needs identifiable priors and an independent reference. Allowing broad time windows gains pairs and increases evolution bias. | SKH §7.5, HX §21. Obtain authoritative coefficient tables, units, product scope, and held-out residuals. No 750 m to 375 m transfer is approved. |
| SD-006 · What does grid allocation mean? | PROPOSED · Allocate extensive quantities by fractional source area, per sensor and acquisition support; retain clipped residuals. | Centroid binning is simpler but discontinuous at cell boundaries. Uniform allocation is a spatial model. | SKH §7.6, HX §22. Verify conservation analytically and study grid origin/resolution. Owner to choose working grid after sensitivity review. |
| SD-007 · When may HX publish a probability? | EXPERIMENTAL · Defined pair hypothesis, independent calibration, evaluation of abstention and distribution shift. | Deterministic geometry or uncalibrated evidence may suffice. Additional predictors can share the same underlying evidence. | HX §§10–12,18–20,30–33. Pre-register split, uncertainty and risk–coverage gates. No weights, priors or universal accuracy target approved. |
| SD-008 · When may the system infer physical events or FRE? | DEFERRED · Require separate truth definition or time sampling model, suitable reference support and dedicated evaluation. | Preserve observation graph and sampled FRP summaries alone. Temporal interpolation adds model uncertainty. | SKH §§2.7,12.3, HX §§20–23. Return unavailable where identity or integration assumptions fail. |
| SD-009 · How should users access the science? | PROPOSED · Four audience workflows over one offline Python core, app adapters, versioned contracts and separate frontend. | Four engines risk inconsistent thresholds. Rich research controls increase complexity in operational views. | G §§6,9,12,21 and HX §§35–41. Review one-run parity and audience safety. API approval is recorded in ADR-0003. Names, database and operational presets await separate approval. |

Reviewers should record an owner disposition, dated evidence, validity scope and any superseding decision before changing these statuses.

## Owner dispositions — 2026-12-08

| Decision | Owner disposition | Scientific maturity or remaining gate |
|---|---|---|
| SD-001 | Accepted as the initial observation and association design | Physical event identity remains separate. |
| SD-002 | Accepted as a configurable comparator with inclusive defaults of 2,000 m and 1,800 s | Experimental. Verify the spherical radius, tolerances and numerical behavior before claiming correctness or operational applicability. |
| SD-003 | Accepted as a future design direction | Proposed method. Native footprint reconstruction, geometry correctness and scientific validation remain pending. |
| SD-004–006 | Research decisions remain open | Qualify products and collections, verify FIRMS mappings, validate FRP equations and coefficients, and review grid allocation assumptions and working resolution. |
| SD-007 | Accepted null probabilities for uncalibrated outputs | Adaptive, Bayesian and probabilistic methods and calibration remain experimental or pending. |
| SD-008 | Deferred | Event inference and FRE estimation need separate methods, independent reference evidence and validation. |
| SD-009 | Accepted four audience workflows on one independent core with a separate app/backend and React JavaScript frontend in a modular monolith | Operational safety and downstream integration need validation. |
