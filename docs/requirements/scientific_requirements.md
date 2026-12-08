# Scientific requirements

Draft for owner review. Source keys and section headings resolve through the [source inventory](../../research/research_notes/source_inventory.md). Priority and phase identify the planned delivery gate. Dependencies name other requirements, independent of implementation order within a phase.

## DAT-001

**Immutable observation standardization** · P0 · Phase 1 · PROPOSED

The engine SHALL map source assets into individually addressable observations, retaining original IDs, coordinates, units, acquisition time and precision, platform, product/collection/build/mode, native QA, confidence, FRP and source checksum. Every derived row SHALL reference its run and original asset.

- **Rationale** — Rounding coordinates or times can collapse distinct observations.
- **Source** — SKH §6.4–6.5; HX §14
- **Audience** — All
- **Dependencies** — —
- **Acceptance** — Two records sharing position and time survive. Reimport of the identical identified record is idempotent. Unavailable fields remain null with reason.
- **Verification** — Round-trip fixture, checksum and identity regression.
- **Limitations** — Unknown units or time basis block dependent comparisons.

## DAT-002

**Product capability register** · P0 · Phase 1 · PROPOSED

Each adapter SHALL declare supported platform, level, product, collection, processor, mode, fields, units, QA definitions, geolocation partner, format, availability, access terms and attribution. Select standard, NRT, RT or URT explicitly.

- **Rationale** — Native swaths and detection feeds support different inferences.
- **Source** — SKH §§3.7–3.13, 13.5; HX §7
- **Audience** — Engineers and scientists
- **Dependencies** — —
- **Acceptance** — An unsupported collection or mode fails explicitly. A request for standard data never resolves to NRT by fallback.
- **Verification** — Review catalogue entries against authoritative metadata and sample granule headers.
- **Limitations** — Candidate identifiers and endpoints pending verification.

## QC-001

**Product-specific quality control** · P0 · Phase 1 · PROPOSED

The engine SHALL decode product-specific flags, saturation, fill, confidence and units into derived QC with reasons and original values. Exclusion SHALL affect derived eligibility only.

- **Rationale** — Native confidence meanings differ across sensors.
- **Source** — SKH §6.6; HX §15
- **Audience** — All
- **Dependencies** — DAT-001,DAT-002
- **Acceptance** — A fill value, valid zero, numeric confidence and categorical confidence survive distinctly. Unknown QA coding is quarantined.
- **Verification** — Product guide truth tables and invalid-value fixtures.
- **Limitations** — No cross-sensor probability scale is established.

## GEO-001

**Reconstruct measurement support** · P1 · Phase 3 · PROPOSED

The engine SHALL use verified corners or reconstruct footprints from paired swath geolocation and label oriented and unoriented scan/track approximations and centroid-only fallback, CRS, method and uncertainty.

- **Rationale** — Nominal resolution cannot determine off-nadir support.
- **Source** — SKH §§2.6,7.3; HX §16
- **Audience** — Scientists and map users
- **Dependencies** — QC-001
- **Acceptance** — Swath edge, bow-tie and antimeridian fixtures retain provenance. Missing or invalid input yields a documented fallback or no polygon.
- **Verification** — Compare projected/geodesic area and position with analytical shapes and native corner evidence.
- **Limitations** — Reconstruction depends on orientation and scan metadata. Never infer burned area.

## OBS-001

**Observation opportunity per overpass** · P1 · Phase 4 · PROPOSED

The engine SHALL use fire masks, swath coverage and QA to distinguish FIRE_DETECTED, VALID_NON_DETECTION, CLOUD_OBSCURED, OUTSIDE_SWATH, INVALID_OBSERVATION and UNKNOWN. Compute usable area from the clipped union per overpass.

- **Rationale** — Overlapping pixels and absent records otherwise bias denominators.
- **Source** — SKH §§6.7,8.6; HX §17
- **Audience** — All
- **Dependencies** — DAT-002,QC-001,GEO-001
- **Acceptance** — Detection-only input can support a detection but cannot establish an unseen cell’s coverage. Missing swath evidence yields UNKNOWN. Duplicate usable footprints leave coverage invariant.
- **Verification** — Mask truth table, union-area example and class-wise validation against independently decoded masks.
- **Limitations** — Valid non-detection is conditional on sensor sensitivity.

## ALG-001

**Reproducible centroid candidates** · P0 · Phase 1 · PROPOSED

The engine SHALL emit every eligible cross-sensor pair satisfying inclusive configurable Haversine distance and absolute acquisition-time limits. Defaults are 2 km and 30 min. Record radius, spherical convention, UTC precision and thresholds.

- **Rationale** — A fixed comparator makes later methods interpretable.
- **Source** — SKH §7.2; HX §9; G §7
- **Audience** — All
- **Dependencies** — DAT-001,QC-001
- **Acceptance** — Exact and just-outside limits, date-line crossing, repeated centroids and multiple qualifying neighbours give the specified inclusion. Unsupported precision has an explicit eligibility rule.
- **Verification** — Analytical distance/time pairs and exhaustive enumeration.
- **Limitations** — Thresholds are experimental. Abstain on invalid position or unusable time.

## ALG-002

**Deterministic footprint associations** · P1 · Phase 3 · PROPOSED

The engine SHALL generate candidates from geometry and time using a spatial index with bounds sufficient for the chosen separation tolerance. Evaluate intersection area, IoU, smaller-footprint and both directional overlap fractions, polygon-set separation and time. Export policy and individual evidence.

- **Rationale** — A distant centroid can belong to an intersecting footprint.
- **Source** — SKH §§7.3–7.4; HX §§16,18,20
- **Audience** — Scientists and map users
- **Dependencies** — GEO-001
- **Acceptance** — A contained polygon and an elongated intersecting footprint beyond 2 km remain candidates. Indexed eligibility agrees with exhaustive geometry under the same policy. Zero-area inputs abstain.
- **Verification** — Analytical containment, touch, disjoint, antimeridian and index-recall regression.
- **Limitations** — Area requires common equal-area or geodesic convention. No universal overlap cutoff.

## ALG-003

**Many-to-many evidence graph** · P0 · Phase 1 · PROPOSED

The engine SHALL retain eligible pairs as edges with observation IDs, geometry/time/quality evidence and reasons. Report ambiguous, rejected and unmatched outcomes under the selected policy.

- **Rationale** — Forcing a single assignment erases genuine alternatives.
- **Source** — SKH §7.4; HX §20
- **Audience** — All
- **Dependencies** — ALG-001
- **Acceptance** — A chain with multiple neighbours preserves every qualifying edge and isolated vertex. Output order is deterministic. No physical event ID is assigned by connectivity.
- **Verification** — Graph fixtures and permutation tests.
- **Limitations** — An edge expresses an observation association hypothesis.

## SCI-001

**Physical event inference** · P3 · Phase 6 · DEFERRED

If approved, event inference SHALL take time-ordered edges, observation opportunities and independent reference histories and return separate event hypotheses with uncertainty and membership provenance.

- **Rationale** — A connected component can span unrelated nearby fires.
- **Source** — SKH §§9.15,12.3; HX §20
- **Audience** — Researchers
- **Dependencies** — ALG-003,OBS-001
- **Acceptance** — On an ambiguous chain preserve alternative histories or abstain. Splits and merges are explicit and never overwrite the observation graph.
- **Verification** — Event-level split/merge review against independently adjudicated histories.
- **Limitations** — Requires a defined event identity and temporal evolution model.

## FRP-001

**Comparable FRP measurements** · P1 · Phase 4 · PROPOSED

The engine SHALL retain native MW and compare measurements only over documented spatial and temporal support, angle, day/night and QA strata. Keep separate FRP time gates, source-pixel lineage and raw versus derived outputs.

- **Rationale** — I-band detections can share M-band measurement support. Repeated edges can replicate power.
- **Source** — SKH §§7.5,8.5; HX §21
- **Audience** — Researchers and land managers
- **Dependencies** — QC-001,ALG-003
- **Acceptance** — Repeated edges do not multiply one native retrieval. Missing FRP stays missing. Ineligible pairs receive explicit reasons.
- **Verification** — Paired residuals, signed bias, MAE and RMSE in MW by stratum against an appropriate comparator.
- **Limitations** — Pair agreement alone cannot measure error against physical power.

## FRP-002

**Product-specific forward operators** · P2 · Phase 4 · EXPERIMENTAL

An enabled operator SHALL require a verified equation, coefficient version, units, calibrated product domain and order of spatial aggregation. Emit predicted sensor-space measurements with input lineage.

- **Rationale** — A response curve models a sensor and can be noninvertible.
- **Source** — SKH §7.5; HX §21
- **Audience** — Researchers
- **Dependencies** — FRP-001,OBS-001
- **Acceptance** — Unknown coefficient, mismatched 750 m/375 m product or singular parameter domain disables the estimate. Report raw and both supported comparison directions separately.
- **Verification** — Reproduce published worked examples and compare held-out residuals to raw baseline.
- **Limitations** — Censoring, cloud and identifiability constrain inference. Latent FRP remains optional research.

## FRP-003

**Time-integrated energy** · P3 · Phase 6 · DEFERRED

If justified, FRE estimation SHALL integrate a time-resolved power series over declared intervals and expose sampling gaps, time units, integration model and uncertainty.

- **Rationale** — MW integrated over seconds gives MJ.
- **Source** — SKH §2.7; HX §23
- **Audience** — Researchers
- **Dependencies** — FRP-001
- **Acceptance** — A constant-power analytical series yields power times duration. An isolated snapshot or unsupported gap yields unavailable energy.
- **Verification** — Dimensional analysis and independently integrated reference series.
- **Limitations** — Sparse overpasses do not establish the intervening diurnal curve.

## AGG-001

**Conservative remapping** · P1 · Phase 4 · PROPOSED

The engine SHALL allocate an extensive native quantity using intersection area divided by full source area on a documented grid. Preserve sensor, source, overpass and outside-grid residual.

- **Rationale** — Conservation checks allocation arithmetic under a uniform-support assumption.
- **Source** — SKH §7.6; HX §22
- **Audience** — Scientists and land managers
- **Dependencies** — GEO-001,FRP-001
- **Acceptance** — Full-coverage weights sum to one within declared numerical tolerance. For clipping, allocations plus unallocated residual recover the source. Missing quantities remain missing.
- **Verification** — Analytical partition and conservation residual in MW, absolute and relative when defined.
- **Limitations** — Allocation cannot recover subpixel flame locations.

## AGG-002

**Common-grid summaries** · P1 · Phase 4 · PROPOSED

The engine SHALL group derived measurements by cell, sensor, overpass and declared support, keeping extensive totals, densities, native counts and valid-area fractions separate.

- **Rationale** — Combining times or sensors as simultaneous power double counts observations.
- **Source** — SKH §§7.6,11.3; HX §§22–23
- **Audience** — All
- **Dependencies** — AGG-001,OBS-001
- **Acceptance** — Repeated edges leave totals unchanged. Zero valid area yields undefined density. Export CRS, grid origin, period, resolution and units.
- **Verification** — Partition, denominator and alignment tests.
- **Limitations** — Coarsening changes support and comparisons.

## AGG-003

**Historical sampled activity** · P1 · Phase 4 · PROPOSED

The engine SHALL summarize usable overpasses with detections divided by usable overpasses, alongside numerator, denominator, platform availability and seasonal window.

- **Rationale** — Changing coverage can mimic a burning trend.
- **Source** — SKH §9.7; HX §23
- **Audience** — Land managers and researchers
- **Dependencies** — AGG-002
- **Acceptance** — An unobserved month has unknown activity. Repeated observations in one overpass do not create additional usable visits.
- **Verification** — Compare against independently enumerated overpasses and stratify temporal stability by coverage.
- **Limitations** — Frequency describes sampled detections. Crop attribution, duration and causation need separate evidence.

## UNC-001

**Uncertainty and abstention** · P1 · Phase 3 · PROPOSED

Every scientific result SHALL distinguish source confidence, geometry/time uncertainty, association evidence, FRP uncertainty and reference uncertainty. Record unavailable components and abstention reasons.

- **Rationale** — These quantities have different units and reference populations.
- **Source** — SKH §§7.7,12.4; HX §§16–21
- **Audience** — All
- **Dependencies** — DAT-001
- **Acceptance** — When error distributions are unknown show qualitative limitations or null intervals. Keep ambiguous edges available for inspection.
- **Verification** — Perturb geometry/time with justified uncertainty models and measure interval coverage against held-out reference where available.
- **Limitations** — Propagation requires justified distributions and dependence assumptions.

## ALG-004

**Adaptive and hybrid research** · P2 · Phase 6 · EXPERIMENTAL

If approved, hybrid matching SHALL expose the deterministic comparator, selectable geodesic convention, adaptive uncertainty buffer, likelihood or evidence model and optional supporting observations. Record priors, feature dependence and model version.

- **Rationale** — Greater complexity may reduce precision or generalize poorly.
- **Source** — HX §§10–12,18–20
- **Audience** — Researchers
- **Dependencies** — ALG-002,UNC-001
- **Acceptance** — Disable unsupported evolution terms. Reject incompatible units. Compare on identical event-disjoint inputs with and without each component.
- **Verification** — Held-out ablation, candidate recall and risk–coverage comparison.
- **Limitations** — Learned, Bayesian and uncertainty-perturbed associations are experimental.

## UNC-002

**Calibrated probabilities and selective prediction** · P2 · Phase 6 · EXPERIMENTAL

A model SHALL expose probabilities only for a defined hypothesis and population with independent calibration and held-out evaluation. Otherwise expose uncalibrated evidence or null. Export decisions and abstentions.

- **Rationale** — A logistic transform does not establish calibration.
- **Source** — HX §§19,30–33
- **Audience** — Researchers
- **Dependencies** — ALG-004
- **Acceptance** — Use disjoint training, calibration and test events. Report reliability curve, Brier score, calibration error, risk and retained fraction at each threshold.
- **Verification** — Stratify by region, event and sensor geometry, assess shift and reference uncertainty.
- **Limitations** — Abstained cases remain in total coverage denominators.

## VAL-001

**Independent scientific validation** · P0 · Phase 1 · PROPOSED

Each method SHALL have a predeclared target quantity, reference, units, tolerance, support, exclusions and evaluation population. Preserve analytical, synthetic, real-data and external-tool evidence separately.

- **Rationale** — Verification independence depends on both data and algorithms.
- **Source** — SKH §§8.4–8.11; HX §§26–34
- **Audience** — Researchers
- **Dependencies** — DAT-001
- **Acceptance** — A report without suitable labels omits physical accuracy metrics. Reused source observations or shared geometry kernels are disclosed.
- **Verification** — Review analytical calculations, independent QGIS geometry and GEE aligned products, with held-out region/event evidence where applicable.
- **Limitations** — Cross-platform agreement tests implementation consistency only.

## Product capabilities under DAT-002

All names below are research candidates from SKH §§2.3–2.5, 3.3–3.10 and 13.5, and HX §7. Confirm each against authoritative metadata before adapter approval. Nominal pixel size gives a scale, not corner coordinates.

| Platform | Candidate fire product and support | Required companion or unresolved question |
|---|---|---|
| Terra MODIS | MOD14, nominal 1 km L2 swath | Investigate MOD03 pairing by acquisition, orbit, dimensions and collection. Decode native mask, QA and MW fields. |
| Aqua MODIS | MYD14, nominal 1 km L2 swath | Investigate MYD03 independently. A Terra pairing cannot validate Aqua. |
| Suomi NPP VIIRS | VNP14IMG, nominal 375 m, and candidate VNP14 at 750 m | Match I-band and M-band swath geolocation separately. Verify M-band FRP support and attribution among IMG detections. |
| NOAA-20 VIIRS | VJ114IMG and candidate VJ114 at 750 m | Verify availability period, collection, QA, geolocation and retrieval support for this platform. |
| NOAA-21 VIIRS | VJ214IMG and candidate VJ214 at 750 m | Verify archive availability and fields before inclusion. Preserve unavailable intervals. |

FIRMS detection rows can supply rapid centroid/time candidates when the fields support them. Confidence categories, acquisition precision, scan/track dimensions and processing labels must follow each feed. Earthdata is a discovery/access system and LAADS DAAC a candidate archive for native assets. Distinguish archive, distributor and actual product. Native L2 swaths with masks, time, compatible geolocation and QA can support opportunity and geometry. L3 daily or multi-day gridded products support time-window summaries within their defined support. Burned-area products can provide retrospective context. Document format, scale/offset, fill, axes, timestamps, licenses, authentication needs, checksum, citation and access date for each accepted asset. Unknown or incompatible elements disable the affected capability. No collection, endpoint or product-wide coefficient is approved here.

## Scientific problem boundaries

The linked IDs supply the governing assumption, acceptance test and validation method for each task. Physical units and support travel with the outputs.

| Task | Required input → expected output | Dependency or reason to abstain |
|---|---|---|
| Standardization · DAT-001 | Original file + decoder identity → reversible normalized records and lineage | Unknown units or ambiguous timestamps remain unresolved fields. |
| Quality control · QC-001 | Native flags, confidence and fill definitions → qualified records and reason codes | Unknown collection mapping prevents QC-dependent selection. |
| Footprints · GEO-001 | Corners, swath geolocation, or dimensions/orientation → geometry, quality tier and CRS | Centroid-only input supports point methods only. |
| Opportunity · OBS-001 | Swath/mask, time and QA → state and observed fractions per overpass | Unknown, cloud, invalid and outside-swath require distinct evidence. |
| Candidate generation · ALG-001/002 | Coordinates or envelope index plus eligible acquisition windows → candidate pair IDs | A geometry method requires a candidate search complete for its tolerance. |
| Association · ALG-002/003 | Candidates and geometric, temporal and quality evidence → explainable many-to-many edges | Missing evidence may leave pairs ambiguous or unmatched. |
| Physical event inference · SCI-001 | Evidence graph + independent histories → optional event hypotheses | No event truth definition or contradictory evidence implies abstention. |
| FRP harmonization · FRP-001/002 | Native MW, retrieval support, time, QA, angles and applicable operator → paired diagnostics and derived sensor-space predictions | No coefficients or comparable support means no operator output. |
| Common-grid remapping · AGG-001/002 | Footprints, valid area, extensive quantities, target grid → allocations, residuals and per-overpass summaries | Zero source area or incompatible grid units invalidate weights. |
| Historical activity · AGG-003 | Timestamped opportunities and sampled detections → conditional frequencies and denominators | No usable visit gives an undefined frequency. |
| Uncertainty · UNC-001/002 | Product uncertainties, geometry, measurement model and independent labels → uncertainty budget, calibrated output or abstention | No calibrated population implies no probability. |
| Independent validation · VAL-001 | Frozen runs + independently qualified reference, evaluation units and tolerances → scoped evidence and failure register | Without adequate reference, report agreement or numerical verification only. |

### Metric conventions for review

For two valid footprints M and V, measure all areas on a common physical basis. Let I be their intersection area. Report IoU as I divided by union area, smaller-footprint overlap as I divided by the smaller area, and directional overlap as I divided by the area of M and by the area of V separately. Store numerator, denominator, units and geometry version. Polygon separation is the minimum distance between the two closed sets, zero for touching or intersecting sets. For strict containment the distance between their boundaries can be positive. Record centroid distance separately. SKH §7.3.4 and HX §16 give the relevant source definitions.

For per-overpass opportunity, clip the union of usable footprints to the cell before dividing by cell area. Document precedence when masks conflict and how mixed states are reported within one cell. For extensive remapping the denominator is instead the full source footprint. A zero or unknown denominator yields an unavailable ratio with a reason. Relative error likewise requires a nonzero reference. Scientific acceptance requires the numerical tolerance and method for handling floating-point boundary cases to be declared before evaluation.

For the Task 006 handoff, DAT-001 also covers source field names and units, granule ID, scan/sample index, scan/track dimensions, orientation, viewing/solar zenith, day/night, native brightness temperatures and background temperatures when provided (HX §14). Preserve the precision and provenance of derived time or geometry. QC-001 applies capability-specific checks for glint, water/coast, cloud, saturation, fill, bow-tie deletion and plausible non-fire thermal sources (HX §15). A possible industrial anomaly is a flagged observation with lineage. It remains available for analyses whose eligibility rules admit it.
