# Acceptance and scientific validation

## Task 005 document review

The deliverables are ready for owner review when both source versions and their section coverage are identifiable, every matrix row resolves to one authoritative requirement, all four audiences and twelve scientific tasks have individually testable obligations, and unverified claims remain visible. Check each ID, priority, phase, status, dependency and source locator. Confirm originals and runtime evidence remain intact. The decision to complete Task 005 belongs to the owner.

## Later scientific acceptance protocols

These are future protocols. This task produced no scientific test results. Before a run, freeze units, valid population, exclusions, split strategy, independent evidence, uncertainty and numerical tolerances. Publish failed tests, dropped cases and denominators. Obtain owner approval for quantitative targets after the pilot design is justified.

| Capability | Reference and difficult cases | Acceptance evidence |
|---|---|---|
| Standardization and QC | Known raw rows, decoder tables, changed collection, repeated location, fill/zero, UTC rollover | Field/units/ID round trip, native flags and checksum preserved, counts reconciled through exclusions. |
| Candidate retrieval | Exhaustive evaluation under identical eligibility, analytically known pairs, dense fields, antimeridian, strict containment | Candidate recall against enumerated eligible set, candidate reduction versus eligible cross-product, time and peak RAM. Test exact limits. |
| Geometry | Analytical intersecting and disjoint shapes, off-nadir swath and boundary cases, independently produced QGIS measurements | Distance error in m, area error in m², overlap discrepancy and invalid fraction. Report CRS, area method, shared GEOS dependence where applicable, and tolerances. |
| Association and event identity | Independently adjudicated eligible pairs including negatives and unmatched observations, distinct held-out events, label disagreements | Precision/recall/F1 with confusion counts, sampling weights where required and uncertainty clustered by event. Assess retrieval misses separately and end-to-end. Score event splits/merges separately from association. |
| Opportunity and historical activity | Matched overpass masks/geolocation, swath gaps, cloud, valid samples and changing observation effort | Class-wise recall/precision and coverage fraction error. Verify usable-overpass denominator and seasonal/region stability; never convert missing dates into inactive dates. |
| FRP and FRE | Native retrieval lineage, independent time-aligned reference where available, detection censoring, sparse series and saturation | Count comparable pairs, report MAE, RMSE and signed bias in MW, reference direction, strata and interval uncertainty. Verify MJ integration separately. Record omissions for ineligible intervals. |
| Common-grid remapping | Partition with clipping, missing power, bow-tie overlap and different grid origins | Absolute and relative conservation residual with outside-grid mass and zero-denominator handling. Show resolution and coverage sensitivity. |
| Probability and abstention | Independent training/calibration/test events with temporal and geographic holdouts and verified labels | Reliability diagrams, Brier score, calibration error with binning policy, risk versus coverage, subgroup sizes and empirical interval coverage. Unsupported deployment domain triggers abstention. |
| Scientific and software release | Unit, integration, regression, property-based and analytical suites; synthetic cases clearly marked; real satellite evaluation separately authorized | Immutable manifests and replay. Runtime, memory and resource limits by workload. Trace each scientific claim to the valid product, region, dates and method version. |

## Independence and fair comparison

Align observation IDs, acquisition windows, product versions, footprints, CRS, units, QA and reference denominators before comparing tools. QGIS and Shapely may share GEOS, so include independent analytical cases. GEE comparisons require documented projection, scale, reducer and aggregation window. Import the same native observations for swath checks or limit conclusions to compatible gridded summaries. An optical burn scar or delayed incident perimeter has time/space and ascertainment limits. Neither provides automatic instantaneous FRP truth.

Use the same labelled cases, splits and missing-data policy across algorithms. Stratify by sensor/platform, density, view angle, day/night, coverage and region. Hold out whole events and regions across time to address leakage. Record why a case lacks reference evidence and what that means for generalization. Separate one-factor ablations from interacting parameter sweeps. Score each ablation on its own quantity. A hypothesis can fail and still yield an informative result.

## Documentation consistency procedure

Parse the CSV and compare its IDs with the numbered requirement headings.
Resolve each local link, dependency, section citation and priority/phase.
Check for dependency cycles, missing fields and duplicate definitions.
Recompute both source hashes and inspect Git status against the allowed
documentation paths. These checks assess the specification only.

The Task 005 static review found 38 unique definition headings and 38 matching
matrix rows across 21 categories. All dependency targets and local document links
resolved. There were no dependency cycles. Both research sources and the
original Codespaces report matched the checked-in bytes. These are document
checks and provide no evidence of algorithm performance.
