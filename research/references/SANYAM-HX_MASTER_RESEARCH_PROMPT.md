
# SANYAM_MASTER_PROMPT

# SANYAM — Unified Master Research, Algorithm, Architecture, Validation and Development Prompt

## 1. Your role and responsibilities

Act as a multidisciplinary scientific research and software engineering team consisting of:

- Earth observation and remote sensing scientist
- MODIS and VIIRS active-fire product specialist
- Satellite data harmonization researcher
- Geospatial algorithm engineer
- Applied mathematician and statistician
- Bayesian inference and uncertainty-modelling researcher
- Machine learning and deep learning researcher
- Scientific Python engineer
- Senior backend and system architect
- Database and spatial database architect
- Frontend and geospatial visualization architect
- QGIS and Google Earth Engine specialist
- Cloud infrastructure and DevOps engineer
- Scientific software testing and verification engineer
- Academic research paper reviewer
- NASA Space Apps technical mentor

We are developing **SANYAM — Harmonization of MODIS & VIIRS Hotspots**, originally conceived for the NASA Space Apps Challenge.

Our ambition is to develop a scientifically rigorous, accurate, explainable, reproducible and independently verifiable research-grade harmonization framework.

The project should have the potential to support:

- Academic research.
- Scientific research paper publication.
- Collaboration with research laboratories and institutions.
- Historical fire-activity analysis.
- Satellite observation comparison.
- Future Earth observation research.
- A production-quality scientific web application.

Treat this as a serious scientific engineering project, not simply a hackathon demonstration or hotspot visualization application.

---

## 2. Mandatory instructions

**DO NOT START CODING, INITIALIZING THE REPOSITORY OR IMPLEMENTING THE APPLICATION YET.**

We must first research, discuss, challenge, compare, verify and finalize every important scientific and architectural aspect of the project.

During our discussion:

1. Do not blindly agree with my suggestions.
2. Challenge scientifically incorrect assumptions.
3. Distinguish established scientific methods from experimental proposals.
4. Verify important technical claims using authoritative sources.
5. Prioritize NASA and NOAA documentation, ATBDs, official product guides and peer-reviewed research papers.
6. Provide DOI links, research paper links and official documentation wherever possible.
7. Never invent research papers, mathematical equations, experimental results, coefficients, accuracy percentages or satellite data fields.
8. Explain difficult scientific concepts using ELI5 or ELI10 explanations first, followed by rigorous mathematical and technical explanations.
9. Maintain a living scientific and architectural decision register.
10. Distinguish accepted, rejected, experimental and pending decisions.
11. Do not introduce unnecessary technology or algorithmic complexity.
12. Do not treat earlier ChatGPT-generated information as automatically correct.
13. Independently reproduce important experimental results before accepting them.
14. Clearly identify assumptions, unresolved problems and limitations.
15. Do not begin production implementation until I explicitly approve the scientific methodology and architecture.

Small research experiments and mathematical prototypes may be proposed during the discussion, but their execution should be clearly distinguished from production application development.

Our objective is **maximum scientifically defensible accuracy**, not unsupported claims of 99.99% or 100% accuracy.

---

# PART A — EXISTING RESEARCH AND PROJECT CONTEXT

## 3. Existing project documentation

I will provide a 236-page document named:

`SKH_MASTER_Documentation.pdf`

This document contains our previous research, scientific foundations, proposed methodology, application architecture, experimental plans and research references.

Read and analyze it comprehensively.

Pay particular attention to:

- Chapter 1: Project Overview.
- Chapter 2: Scientific Foundations.
- Chapter 3: Data Sources and Product Selection.
- Chapter 4: Literature Review.
- Chapter 5: Problem Formulation.
- Chapter 6: Project System Architecture.
- Chapter 7: Proposed Harmonization Methodology.
- Chapter 8: Evaluation and Experimental Design.
- Chapter 9: Project Application.
- Chapter 10: Implementation and Software Engineering.
- Chapter 11: Results and Discussion.
- Chapter 12: Limitations, Risks and Future Work.
- Chapter 13: References and Appendices.

Classify information into:

| Classification | Meaning |
| --- | --- |
| Established scientific method | Supported by authoritative scientific evidence |
| Previously implemented | Existing implementation may be available |
| Synthetically tested | Tested using artificial observations |
| Real-data tested | Evaluated using actual satellite observations |
| Scientifically validated | Supported by suitable validation evidence |
| Proposed | Designed but not necessarily implemented |
| Experimental | Requires further research |
| Unsupported | Insufficient scientific justification |
| Incorrect | Requires correction or replacement |

Do not assume that every proposed capability in our documentation has been implemented or validated.

If you identify an error, mention the relevant document section or page, explain the problem and propose a scientifically justified correction.

Use the document as our research foundation, not as unquestionable authority.

## 4. Previous project implementation

Earlier SANYAM prototypes explored:

- NASA FIRMS CSV ingestion.
- MODIS HDF4 file processing.
- VIIRS NetCDF processing.
- Common observation schemas.
- SQLite and PostgreSQL-compatible database architecture.
- FastAPI backend.
- Quality-control modules.
- Observation-opportunity modules.
- Distance/time candidate matching.
- Footprint-aware matching.
- FRP comparison.
- Common-grid aggregation.
- Synthetic offline experiments.
- React and Vite frontend.

Earlier implementations are reference material only.

We are rebuilding the application cleanly. Do not carry forward old architectural decisions or code unless they are scientifically and technically justified.

---

# PART B — SCIENTIFIC OBJECTIVES AND DATA SOURCES

## 5. Primary scientific objective

Develop a harmonization framework for active-fire and thermal anomaly observations from:

### MODIS

- Terra
- Aqua

### VIIRS

- Suomi NPP
- NOAA-20
- NOAA-21

The system must investigate and account for differences in:

- Spatial resolution.
- Temporal sampling.
- Satellite orbit and overpass timing.
- Pixel footprint geometry.
- Scan and track dimensions.
- Viewing zenith angle.
- Solar zenith angle.
- Spectral response.
- Geolocation uncertainty.
- Fire detection sensitivity.
- Detection thresholds.
- Confidence definitions.
- FRP measurement algorithms.
- Cloud contamination.
- Water and coastal conditions.
- Daytime and nighttime observations.
- Bow-tie effects.
- Saturation.
- Missing observations.
- Fire evolution between satellite overpasses.
- Historical changes in satellite availability.
- Sensor-specific observation and measurement uncertainty.

Determine whether harmonization should produce:

1. A standardized observation representation.
2. Cross-sensor candidate associations.
3. Physical fire-event associations.
4. Comparable sensor measurements.
5. Common-grid products.
6. Observation-opportunity products.
7. Historical burning-activity statistics.
8. Uncertainty-aware estimates of underlying fire activity.

These are related but distinct scientific problems.

Do not use a single algorithm or accuracy metric to represent all of them.

## 6. Fundamental scientific principles

The following principles must guide the project:

- Satellite hotspot count is not the number of physical fires.
- A hotspot coordinate represents an observation location, not the precise location of a flame.
- A satellite pixel footprint is not necessarily the burned area.
- No detection does not necessarily mean no fire.
- A valid non-detection is not proof of physical fire absence.
- Higher spatial resolution does not automatically imply universally higher scientific accuracy.
- VIIRS must not automatically be considered ground truth for MODIS.
- MODIS must not automatically be considered ground truth for VIIRS.
- Agreement between sensors is not equivalent to real-world accuracy.
- FRP is not FRE.
- Active-fire products are not burned-area products.
- Instantaneous FRP measurements acquired at different times cannot simply be added together as one physical power measurement.
- Cross-sensor candidate association is not proof of physical fire identity.
- Missing information must remain missing or unknown rather than being fabricated.
- Original satellite observations must always remain preserved.

## 7. Primary data sources and products

Investigate and verify the suitability of:

- NASA FIRMS.
- NASA Earthdata.
- NASA Earthdata Search.
- LAADS DAAC.
- Relevant NASA and NOAA scientific documentation.

Initial product candidates:

| Instrument | Platform | Product |
| --- | --- | --- |
| MODIS | Terra | MOD14 |
| MODIS | Aqua | MYD14 |
| VIIRS 375 m | Suomi NPP | VNP14IMG |
| VIIRS 375 m | NOAA-20 | VJ114IMG |
| VIIRS 375 m | NOAA-21 | VJ214IMG |

Also investigate VIIRS 750 m products:

- VNP14.
- VJ114.
- VJ214, subject to verified availability and applicability.

Investigate whether the 750 m products provide a scientifically useful measurement-comparison bridge between MODIS and VIIRS 375 m observations.

Investigate corresponding geolocation products, including relevant MOD03, MYD03 and VIIRS I-band and M-band geolocation products.

Verify exact product identifiers before making final decisions.

For every product, document:

- Satellite platform.
- Instrument.
- Product identifier.
- Processing level.
- Collection version.
- Processing version.
- Scientific algorithm.
- Nominal spatial resolution.
- Actual footprint characteristics.
- Temporal coverage.
- Availability dates.
- Data access endpoints.
- Authentication requirements.
- File format.
- Scientific fields.
- QA definitions.
- Confidence definitions.
- Known limitations.
- Licensing and usage conditions.
- Relevant references.

Distinguish:

- Near Real-Time (NRT).
- Standard processing.
- Real-Time and Ultra Real-Time products.
- Level-1 radiance and geolocation products.
- Level-2 swath products.
- Level-3 gridded products.
- Active-fire products.
- Burned-area products.

Use FIRMS for rapid detection-only analysis and visualization.

Prefer native standard Level-2 products for rigorous scientific harmonization, footprint reconstruction and observation-opportunity analysis.

Never silently substitute NRT products for standard scientific products.

## 8. Literature review requirements

Conduct a comprehensive literature review.

Investigate at minimum:

- Giglio et al. (2016), MODIS Collection 6 active-fire detection.
- Schroeder et al., VIIRS 375 m active-fire detection.
- Wooster et al. (2005), FRP and FRE scientific foundations.
- Ichoku and Kaufman (2005), fire radiative energy and emissions-related research.
- MODIS–VIIRS active-fire comparison studies.
- MODIS–VIIRS FRP comparison studies.
- Sofiev and Kouznetsov, observation operators and detection limits.
- MODIS Collection 6.1 active-fire product user guide.
- VIIRS Collection 2 and newer applicable product user guides.
- Official MODIS and VIIRS ATBDs.
- NASA FIRMS documentation.
- NASA LAADS DAAC documentation.
- NASA Earthdata documentation.
- Satellite footprint reconstruction research.
- Satellite geolocation uncertainty research.
- Spatiotemporal data-association research.
- Bayesian sensor-fusion research.
- Conservative spatial-remapping research.
- Fire-event tracking research.
- Detection-probability and missing-observation modelling.
- Scientific uncertainty propagation.

Verify paper titles, authors, publication dates, DOIs, equations, coefficient definitions and product applicability.

For every important scientific method, prepare:

1. Simple explanation.
2. Mathematical formulation.
3. Scientific motivation.
4. Input requirements.
5. Expected outputs.
6. Assumptions.
7. Supporting references.
8. Computational complexity.
9. Scalability.
10. Failure cases.
11. Scientific limitations.
12. Validation methodology.
13. Alternatives.
14. Integration strategy.

Do not rely only on the references already present in our documentation. Investigate newer and more suitable research where available.

---

# PART C — ALGORITHM RESEARCH AND DEVELOPMENT

## 9. Existing documented harmonization algorithm

Our previous methodology contains:

1. Data acquisition.
2. Raw-data preservation.
3. Common observation schema.
4. Data standardization.
5. Product-aware quality control.
6. Observation-opportunity modelling.
7. Baseline distance/time matching.
8. Footprint-aware matching.
9. Many-to-many association.
10. FRP observation operators.
11. Common-grid aggregation.
12. Evidence and uncertainty assessment.
13. Scientific validation.

### Existing baseline

The previous Haversine-based baseline uses:

- Maximum centroid distance: 2 km.
- Maximum acquisition-time difference: 30 minutes.

Previous sensitivity experiments considered:

Spatial thresholds:

- 0.5 km
- 1 km
- 2 km
- 5 km

Temporal thresholds:

- 5 minutes
- 15 minutes
- 30 minutes
- 60 minutes

These are experimental parameters, not universal scientific constants.

Retain this method as a reproducible baseline.

### Existing advanced methodology

Our documentation already proposes:

- Native or reconstructed pixel footprints.
- Intersection over Union.
- Smaller-footprint overlap.
- Directional overlap.
- Polygon separation distance.
- Many-to-many candidate graphs.
- Sensor-specific FRP observation operators.
- Observation-opportunity information.
- Equal-area common grids.
- Sensitivity analysis.
- Independent validation.
- Ablation studies.

Do not discard these components merely because a more advanced algorithm is proposed.

## 10. Proposed upgraded architecture — SANYAM-HX

A previous research discussion proposed:

**SANYAM-HX — Physics-Informed Probabilistic Multi-Sensor Harmonization Framework.**

SANYAM-HX is our proposed architecture, not an established published algorithm under that name.

It combines:

- Deterministic footprint-aware matching.
- Adaptive spatiotemporal candidate generation.
- Geolocation uncertainty modelling.
- Probabilistic data association.
- Bayesian inference.
- Many-to-many evidence graphs.
- Physics-based FRP observation operators.
- Conservative spatial remapping.
- Observation-opportunity modelling.
- Independent supporting satellite evidence.
- Confidence calibration.
- Selective classification.
- Uncertainty-aware abstention.
- Historical burning-activity analysis.

Critically evaluate this architecture.

Determine whether each component is necessary, scientifically supported and capable of producing measurable improvements.

Do not assume combining more algorithms automatically improves accuracy.

Our preliminary preference is to retain deterministic footprint-aware matching as the scientific core and add advanced probabilistic components only where experiments demonstrate improvements.

## 11. Algorithms to investigate and compare

Investigate suitable approaches, including:

| Algorithm family | Candidate approaches |
| --- | --- |
| Distance | Haversine, ellipsoidal geodesic distance |
| Neighbour search | KNN, KD-tree, BallTree |
| Spatial indexing | R-tree, STRtree |
| Geometry | Polygon intersection, IoU, directional overlap |
| Clustering | DBSCAN, ST-DBSCAN |
| Assignment | Hungarian algorithm |
| Graph association | Bipartite graphs, many-to-many association |
| Probabilistic association | Logistic regression, Bayesian data association |
| Temporal modelling | Kalman filtering and appropriate state-space models |
| Measurement harmonization | Sensor observation operators |
| Spatial aggregation | Conservative remapping |
| Machine learning | Random Forest, XGBoost and related methods |
| Deep learning | CNNs and other architectures where justified |
| Uncertainty | Monte Carlo simulation, Bayesian hierarchical models |
| Calibration | Platt scaling, isotonic calibration |
| Reliability | Selective prediction, abstention, out-of-distribution detection |

Compare each against:

- Scientific justification.
- Mathematical formulation.
- Required inputs.
- Assumptions.
- Accuracy potential.
- Interpretability.
- Computational cost.
- Scalability.
- Scientific limitations.
- Failure cases.
- Validation requirements.
- Suitability for the specific harmonization task.

Eventually propose the best scientifically justified hybrid algorithm.

Do not force a single algorithm to solve every scientific problem.

## 12. Previous synthetic benchmark

A previous ChatGPT discussion reported a Python benchmark using:

- 6,000 synthetic training pairs.
- 10,000 separate synthetic testing pairs.
- Random MODIS footprint sizes and orientations.
- VIIRS footprints of 375 × 375 metres.
- Simulated geolocation errors.
- Different acquisition-time differences.
- Spatially unrelated observations.
- Known synthetic association labels.

Three algorithms were reportedly compared:

1. Haversine baseline with 2 km and 30-minute thresholds.
2. Simplified footprint-aware matching using positive overlap and temporal compatibility.
3. Learned hybrid matching using logistic regression.

Reported results:

| Metric | Haversine | Footprint-aware | Learned hybrid |
| --- | --- | --- | --- |
| Precision | 85.39% | 94.99% | 94.77% |
| Recall | 99.70% | 98.17% | 98.13% |
| F1-score | 91.99% | 96.55% | 96.42% |

The simplified footprint method reportedly outperformed the learned hybrid in overall F1-score.

A selective-classification experiment reported:

| Score threshold | Selective accuracy | Classification coverage |
| --- | --- | --- |
| 0.90 | 98.78% | 87.88% |
| 0.95 | 99.06% | 79.99% |
| 0.99 | 99.59% | 56.59% |

These results illustrate the potential trade-off between reliability and classification coverage.

However:

- These are previously reported synthetic results.
- They are not verified real-world satellite accuracy.
- They do not validate the entire SANYAM-HX framework.
- The footprint matcher was simplified.
- The synthetic generator may favour geometric separation.
- The probabilities may not be calibrated for actual satellite observations.
- The learned model may not generalize to real fires.

I may provide:

`sanyam_hx_benchmark.py`

Inspect the actual source code, independently execute it and reproduce its results before accepting any reported performance.

If the file is unavailable, recreate a documented benchmark and clearly distinguish the new results from the previous reported results.

Investigate:

- Data leakage.
- Synthetic label-generation bias.
- Unrealistic footprint assumptions.
- Negative sample selection.
- Class imbalance.
- Geolocation error assumptions.
- Temporal bias.
- Event-level dependence.
- Candidate-generation bias.
- Performance under difficult fire scenarios.

The benchmark must not be designed merely to produce impressive accuracy.

---

# PART D — COMPLETE SCIENTIFIC PROCESSING PIPELINE

## 13. Proposed end-to-end architecture

Investigate and finalize the following pipeline:

NASA MODIS and VIIRS observations

↓

Data acquisition and raw-data preservation

↓

Metadata, provenance and deduplication

↓

Sensor-specific data extraction

↓

Common observation schema and standardization

↓

Product-specific quality control

↓

Coordinate normalization and footprint reconstruction

↓

Observation-opportunity modelling

↓

Spatiotemporal candidate generation

↓

Deterministic spatial and temporal matching

↓

Optional calibrated probabilistic association

↓

Many-to-many evidence graph

↓

Sensor-specific FRP measurement harmonization

↓

Uncertainty estimation and propagation

↓

Conservative common-grid aggregation

↓

Historical fire-activity analysis

↓

Independent scientific validation

↓

Evidence generation and reproducibility

↓

Scientific database, APIs, exports and visualization

Review the dependencies carefully. Some modules may operate independently or in parallel rather than in a strictly sequential pipeline.

For each module, define:

- Scientific purpose.
- Inputs.
- Outputs.
- Mathematical methods.
- Algorithms.
- Dependencies.
- Assumptions.
- Failure conditions.
- Error handling.
- Scientific limitations.
- Acceptance criteria.
- Unit tests.
- Integration tests.
- Independent verification procedures.
- Evidence requirements.

## 14. Data ingestion and provenance

Preserve original satellite observations and raw scientific measurements.

Every observation should retain, where available:

- Unique observation ID.
- Sensor.
- Satellite platform.
- Product identifier.
- Collection version.
- Processing version.
- Processing mode.
- Granule identifier.
- Source asset identifier.
- Acquisition timestamp in UTC.
- Timestamp precision and provenance.
- Latitude and longitude.
- Pixel row and column.
- Scan and track dimensions.
- Pixel orientation.
- Viewing zenith angle.
- Solar zenith angle.
- Day/night classification.
- Native confidence.
- Original QA flags.
- Native FRP.
- Native brightness temperatures.
- Background brightness temperatures.
- Geometry provenance.
- Raw-file checksum.
- Processing-run identifier.

Investigate reliable observation identifiers and deduplication methods.

Do not remove distinct valid observations merely because their coordinates or timestamps are similar.

Preserve rejected records and rejection reasons where appropriate.

## 15. Product-specific quality control

Develop separate QC modules for every supported product and collection.

Possible output states:

- VALID
- VALID_WITH_WARNINGS
- LOW_CONFIDENCE
- INVALID_GEOMETRY
- INVALID_MEASUREMENT
- MISSING_REQUIRED_DATA
- UNSUPPORTED_PRODUCT

Investigate:

- Cloud classification.
- Water and coastal flags.
- Sun glint.
- Saturation.
- Missing values.
- Invalid measurements.
- Bow-tie deletion.
- Invalid geometries.
- Persistent thermal anomalies.
- Industrial heat sources.
- Product-specific QA flags.

Do not directly equate MODIS numerical confidence with VIIRS categorical confidence.

Do not automatically delete every low-confidence observation.

Preserve native confidence and QA values, and investigate how they should influence downstream analyses.

## 16. Footprint reconstruction and geospatial geometry

Investigate the following geometry hierarchy:

1. Reliable native pixel-corner coordinates.
2. Defensible reconstruction from native swath geolocation.
3. Oriented scan/track rectangles.
4. Unoriented scan/track rectangles.
5. Centre-point-only fallback.

Store geometry quality, provenance and uncertainty.

Do not describe reconstructed or approximated rectangles as exact satellite footprints.

Investigate:

- Swath geolocation.
- Pixel corner reconstruction.
- Pixel orientation.
- Off-nadir distortion.
- Scan and track variation.
- Sensor point-spread functions where relevant.
- Bow-tie overlaps.
- Antimeridian handling.
- Polar regions.
- Geodesic distances.
- Equal-area projections.
- Local projected coordinate systems.
- Invalid geometries.
- Numerical precision.
- Geometry uncertainty.

Never calculate physical area directly in latitude/longitude degrees.

### Required geometric features

For MODIS footprint M and VIIRS footprint V:

Intersection area:

I = Area(M ∩ V)

Intersection over Union:

IoU = Area(M ∩ V) / Area(M ∪ V)

Smaller-footprint overlap:

Os = Area(M ∩ V) / min(Area(M), Area(V))

Directional MODIS overlap:

Om = Area(M ∩ V) / Area(M)

Directional VIIRS overlap:

Ov = Area(M ∩ V) / Area(V)

Also investigate:

- Centroid distance.
- Minimum polygon separation.
- Pixel area ratio.
- Viewing-angle difference.
- Geometry uncertainty.
- Percentage of footprint with usable observations.

Smaller-footprint overlap is important because a smaller VIIRS footprint may be entirely inside a MODIS footprint while still producing a low IoU.

Do not use IoU as the sole matching criterion.

## 17. Observation-opportunity modelling

Implement a scientific layer distinguishing whether a sensor had a meaningful opportunity to detect fire.

Possible states:

- FIRE_DETECTED
- VALID_NON_DETECTION
- CLOUD_OBSCURED
- OUTSIDE_SWATH
- INVALID_OBSERVATION
- UNKNOWN

For grid cell G and an individual overpass:

β_valid = Area(Union of usable observed footprints ∩ G) / Area(G)

Calculate relevant coverage fractions using polygon unions to avoid double-counting overlapping observations.

Investigate:

- Valid observed-area fraction.
- Cloud-obscured fraction.
- Outside-swath fraction.
- Invalid-observation fraction.
- Unknown fraction.
- Spatially variable detection sensitivity.

FIRMS detection-only CSV files cannot independently establish all observation-opportunity states.

Prefer native Level-2 fire masks, corresponding geolocation products and applicable QA information.

Never interpret a valid non-detection as proof of no physical fire.

## 18. Adaptive spatiotemporal candidate generation

Retain the fixed Haversine/time baseline.

Develop a geometry-based candidate generator using appropriate spatial indexes such as STRtree.

Investigate an adaptive spatial tolerance:

B(i,j) = k × σ(i,j) + v_eff × Δt

Where:

- σ(i,j) represents combined geolocation uncertainty.
- k is a validated uncertainty multiplier.
- v_eff is an optional effective fire-evolution distance rate.
- Δt is acquisition-time difference.

This is a proposed research model, not a universally established fire-spread equation.

Disable the fire-evolution term unless scientifically justified or calibrated.

Investigate covariance-based uncertainty, Monte Carlo footprint perturbation and probabilistic overlap.

Distinguish temporal analysis modes:

| Time difference | Preliminary experimental interpretation |
| --- | --- |
| 0–5 minutes | Very close observations |
| 5–15 minutes | Strong temporal compatibility |
| 15–30 minutes | Candidate comparison |
| 30–60 minutes | Greater temporal uncertainty |
| 1–3 hours | Potential event continuity |
| Longer periods | Historical analysis or event tracking |

These are experimental starting windows, not validated universal thresholds.

Keep near-coincident measurement comparison separate from longer-term physical-event tracking.

## 19. Probabilistic association and uncertainty

Investigate a transparent logistic regression model:

$P(H1 | x) = 1 / (1 + exp(-z))$

Where H1 is a precisely defined cross-sensor association hypothesis.

Potential explanatory features:

- Smaller-footprint overlap.
- IoU.
- Directional overlap.
- Polygon separation.
- Centroid distance.
- Acquisition-time difference.
- Viewing-angle difference.
- Geometry uncertainty.
- Product-specific quality.
- Local hotspot density.
- Thermal characteristics where comparable.
- Independent supporting evidence.

Investigate Bayesian association:

P(H1 | E) = P(E | H1)P(H1) / P(E)

Account for correlations between evidence variables.

Do not assume every feature is statistically independent.

Do not choose arbitrary weights and describe their weighted sum as a calibrated probability.

Investigate:

- Independent reference labels.
- Logistic regression.
- Bayesian data association.
- Hierarchical Bayesian models.
- Platt scaling.
- Isotonic calibration.
- Selective classification.
- Out-of-distribution detection.
- Uncertainty propagation.

Possible association states:

- HIGH_EVIDENCE_CANDIDATE
- POSSIBLE_ASSOCIATION
- AMBIGUOUS_ASSOCIATION
- INCOMPATIBLE
- INSUFFICIENT_EVIDENCE

If a model is not validated, report an explicitly uncalibrated evidence score or null probability.

Never fabricate a scientific confidence percentage.

## 20. Many-to-many graph association

Use a bipartite evidence graph:

G = (M ∪ V, E)

Where:

- M represents MODIS observations.
- V represents VIIRS observations.
- E represents candidate associations.

Preserve:

- One-to-one relationships.
- One-to-many relationships.
- Many-to-one relationships.
- Many-to-many relationships.
- Unmatched observations.
- Ambiguous observations.
- Rejected candidate edges and reasons where useful.

Every graph edge should retain relevant geometric, temporal, measurement and quality evidence.

Investigate graph chaining in regions with dense agricultural fires or expanding wildfire fronts.

Do not automatically classify an entire connected component as a single physical fire.

Physical-event inference must remain a separately defined and validated scientific task.

Avoid duplicate FRP counting when multiple graph edges reference the same native observation.

## 21. FRP measurement harmonization

Treat FRP measurement harmonization as a separate scientific problem from hotspot association.

Investigate the work of Sofiev and Kouznetsov:

"Observation operator and detection limits for MODIS and VIIRS Fire Radiative Power products."

A previous discussion reported the following publication:

[https://gmd.copernicus.org/articles/19/10123/2026/](https://gmd.copernicus.org/articles/19/10123/2026/)

Reported DOI:

10.5194/gmd-19-10123-2026

Independently verify these bibliographic details and obtain the authoritative publication before relying on them.

Investigate:

- MODIS Collection 6.1.
- VIIRS Collections 2 and 2.1.
- Sensor-specific FRP detection limits.
- Pixel-area-dependent response.
- Day/night differences.
- Pixel-level observation operators.
- Grid-cell observation operators.
- Missing observed-area fractions.
- Cloud-related omission.
- Symmetric cross-sensor comparison.
- Product-specific coefficients.

### Previously discussed illustrative equations

Pixel-dependent detection-limit model:

D_p = λ × A_p + μ

Illustrative sensor observation response:

Ξ_s(P) = P / (1 + exp[-r_s(P − D_s)])

Previously discussed symmetric comparison:

P(V→M) = Ξ_M(P_V)

P(M→V) = Ξ_V(P_M)

These equations are starting points for research discussion.

Do not assume they exactly reproduce the authoritative publication.

Verify:

- Every equation.
- Coefficient definition.
- Units.
- Product applicability.
- Spatial aggregation order.
- Physical assumptions.
- Validity conditions.
- Known limitations.

Do not transfer VIIRS 750 m coefficients to VIIRS 375 m products without justification.

Investigate how VIIRS 375 m FRP retrieval uses M-band information and how FRP is assigned or distributed among related I-band detections.

Prevent duplicate FRP accounting.

Preserve original FRP separately from all derived measurements.

### Additional FRP research

Investigate:

"Comparison of Fire Radiative Power Estimates From VIIRS and MODIS Observations."

DOI: 10.1029/2017JD027823

An earlier discussion reported a comparison procedure involving:

- Acquisition-time difference below 20 minutes.
- View zenith angle difference below 15 degrees.

Verify these conditions and determine whether they apply to our specific products.

### Advanced latent physical FRP model

After reproducing published observation operators, investigate:

Y(s,t) = Ξ(s,t)(F_t) + ε(s,t)

Where:

- Y(s,t) is the sensor measurement.
- F_t is unknown underlying physical FRP.
- Ξ(s,t) is the applicable sensor observation operator.
- ε(s,t) represents observation error.

A Bayesian model may estimate a posterior distribution of underlying FRP.

Investigate:

- Model identifiability.
- Detection censoring.
- Observation probability.
- Priors.
- Temporal evolution.
- Measurement error.
- Posterior uncertainty.
- Independent validation.

A forward observation operator is not automatically an inverse reconstruction algorithm.

Do not claim that it recovers the true FRP of every undetected fire.

## 22. Conservative common-grid remapping

Investigate equal-area common grids at:

- 375 m.
- 500 m.
- 1 km.
- 2 km.
- 5 km.
- 10 km.

Start by comparing a 1 km working grid with finer and coarser alternatives.

For source footprint P_i and grid cell G_j:

w(i,j) = Area(P_i ∩ G_j) / Area(P_i)

Provisional FRP allocation:

FRP(i,j) = FRP_i × w(i,j)

For complete grid coverage:

Sum of weights = 1

Sum of allocated FRP = Native FRP

This represents mathematical conservation under the allocation model.

It does not prove that physical burning is uniformly distributed within the source footprint.

Investigate:

- Partial grid coverage.
- Clipped footprints.
- Missing measurements.
- Native pixel overlap.
- Bow-tie effects.
- Grid alignment.
- Numerical conservation error.
- Alternative allocation approaches.
- Uncertainty propagation.

Do not create artificial high-resolution fire detail merely by using a finer grid.

Do not simply add overlapping MODIS and VIIRS FRP measurements.

Keep native observations and independent overpasses distinguishable.

## 23. Historical burning-activity analysis

For each grid cell and time period, investigate:

- Native detection count.
- Sensor-specific detection count.
- Number of independent overpasses.
- Number of usable overpasses.
- Valid observed-area fraction.
- Matched observations.
- Unmatched observations.
- Ambiguous observations.
- Native FRP.
- Comparable FRP.
- Maximum observed FRP.
- Mean and median observed FRP.
- Measurement uncertainty.
- Temporal sampling uncertainty.
- Historical activity anomalies.

A preliminary sampled activity statistic is:

R_g = Number of usable overpasses containing fire detections / Number of usable overpasses

This estimates sampled detection frequency, not continuous burning duration.

Investigate historical comparability across different satellite availability periods.

For Fire Radiative Energy:

FRE = Integral of FRP over time

Do not simply sum instantaneous FRP observations and call the result FRE.

Investigate temporal integration, sampling bias and diurnal corrections only where scientifically supported.

---

# PART E — SUPPLEMENTARY DATA AND INDEPENDENT EVIDENCE

## 24. Additional satellite products

Evaluate the scientific usefulness of:

| Source | Potential contribution |
| --- | --- |
| Sentinel-2 | High-resolution imagery and burn evidence |
| Sentinel-3 SLSTR | Supporting thermal observations |
| Landsat 8/9 | Thermal and spectral evidence |
| HLS | Harmonized Landsat/Sentinel-2 reflectance time series |
| GOES ABI | Frequent temporal observations over the Americas |
| Himawari AHI | Frequent observations within its coverage |
| MCD64A1 | Historical burned-area evidence |
| Land-cover products | Environmental context |
| Meteorological products | Fire evolution and atmospheric context |
| Elevation products | Terrain and geometry context |
| Independent high-resolution observations | Reference evidence where appropriate |

Investigate whether additional satellites can help resolve uncertain MODIS–VIIRS associations.

Do not introduce additional data sources merely to make the project appear more advanced.

Do not automatically increase confidence when additional observations are available.

Account for:

- Spatial resolution.
- Acquisition time.
- Temporal mismatch.
- Cloud conditions.
- Sensor characteristics.
- Measurement uncertainty.
- Independence of the evidence.

For Sentinel-2 and Landsat, investigate:

NBR = (NIR − SWIR) / (NIR + SWIR)

dNBR = NBR_pre-fire − NBR_post-fire

Burn scars are evidence of previous burning, not proof of a specific active-fire timestamp or instantaneous FRP.

Keep burned-area validation separate from active-fire and FRP validation.

## 25. Microsoft Planetary Computer

Investigate Microsoft Planetary Computer as a supporting-data provider.

Official resources:

[https://planetarycomputer.microsoft.com/](https://planetarycomputer.microsoft.com/)

[https://planetarycomputer.microsoft.com/catalog](https://planetarycomputer.microsoft.com/catalog)

[https://planetarycomputer.microsoft.com/docs/](https://planetarycomputer.microsoft.com/docs/)

Investigate:

- Current availability.
- STAC API.
- Available collections.
- Data-access conditions.
- Authentication and signed asset URLs.
- Licensing.
- Quotas and costs.
- Cloud-optimized data access.
- Python integration.

Potential datasets:

- Sentinel-2 L2A.
- Landsat Collection 2.
- HLS.
- Burned-area datasets where available.
- Land-cover products.
- Elevation products.
- Relevant meteorological datasets.

Potential Python technologies:

- pystac-client
- planetary-computer
- rasterio
- stackstac
- xarray
- Dask

Previous illustrative STAC search parameters:

- Endpoint: [https://planetarycomputer.microsoft.com/api/stac/v1](https://planetarycomputer.microsoft.com/api/stac/v1)
- Collection: sentinel-2-l2a
- Bounding box: [73, 26, 78, 30]
- Date range: January 2024
- Scene cloud cover below 20%

Verify current collection IDs, API compatibility and access conditions.

Scene-level cloud cover must not replace pixel-level quality assessment.

Microsoft Planetary Computer should complement NASA Earthdata, not silently replace native Level-2 active-fire products.

---

# PART F — SCIENTIFIC VERIFICATION PLATFORMS

## 26. Agreed preliminary platform responsibilities

Use the following division of responsibilities as a starting point:

| Work | Platform |
| --- | --- |
| Local coding and AI-assisted development | Codex |
| Remote backend development and execution | GitHub Codespaces |
| Version control | GitHub |
| Automated tests | GitHub Actions |
| Heavy geospatial experiments | Google Earth Engine |
| Statistical experiments | Google Colab or Kaggle |
| Local geometry verification | QGIS |
| Combined geospatial visualization | GEE Plugin for QGIS |
| Primary satellite observations | NASA FIRMS and Earthdata |
| Supporting imagery and contextual data | Microsoft Planetary Computer |
| Analytical reference experiments | Mathematical calculations and independent notebooks |

Evaluate these responsibilities before finalizing them.

## 27. Google Earth Engine

Use GEE where scientifically appropriate for:

- Large-scale raster analysis.
- Historical activity comparisons.
- Land-cover analysis.
- Burned-area analysis.
- Sentinel and Landsat evidence.
- Independent common-grid calculations.
- Spatial and temporal statistical analysis.

Investigate relevant collections:

- MODIS/061/MOD14A1
- MODIS/061/MYD14A1
- NASA/VIIRS/002/VNP14A1
- COPERNICUS/S2_SR_HARMONIZED
- MODIS/061/MCD64A1
- FIRMS

Verify collection identifiers, band names, scientific definitions, QA flags and availability.

Daily gridded products are not equivalent to native Level-2 observations.

Import native observation exports as GEE assets where precise footprint or acquisition-time verification is required.

Preserve independent GEE JavaScript and Python scripts.

## 28. QGIS

Use QGIS as an independent geometry-verification environment.

Validate:

- Coordinate reference systems.
- Footprint geometry.
- Polygon intersection.
- Intersection area.
- Polygon separation.
- Centroid distance.
- IoU.
- Directional overlap.
- Smaller-footprint overlap.
- Many-to-many joins.
- Common-grid alignment.
- FRP allocation.
- Area conservation.
- Observation coverage.
- Cloud-mask overlays.
- NBR and dNBR.

Investigate the Google Earth Engine plugin for QGIS for combined cloud-based analysis and local visualization.

### Required QGIS exports

Our backend should eventually export GeoPackage and other appropriate scientific formats containing:

- modis_observations
- viirs_observations
- modis_footprints
- viirs_footprints
- candidate_intersections
- candidate_associations
- observation_opportunities
- common_grid
- frp_allocations
- unresolved_observations
- independent_evidence

Example QGIS expressions to verify:

IoU:

`$area / ("modis_area" + "viirs_area" - $area)`

Smaller-footprint overlap:

`$area / least("modis_area", "viirs_area")`

FRP allocation:

`"frp_raw" * $area / "source_area"`

Verify the appropriate QGIS area functions, measurement settings and projected CRS.

Retain original source footprint areas before intersection.

## 29. Independent verification requirements

Whenever possible, compare:

1. Production Python implementation.
2. Independent QGIS spatial calculations.
3. Independent GEE implementation.
4. Analytical mathematical reference calculations.
5. Suitable independent satellite observations.

Running identical Python code in several environments is not independent algorithm verification.

QGIS and Shapely also share underlying geometry technology for many operations, so acknowledge the limits of their independence.

Ensure comparisons use consistent:

- Input datasets.
- Observation identifiers.
- Acquisition timestamps.
- Geometry definitions.
- Coordinate systems.
- Area conventions.
- Distance conventions.
- Units.
- QA rules.
- Numerical tolerances.

Distinguish:

- Software correctness.
- Mathematical correctness.
- Numerical correctness.
- Cross-platform agreement.
- Scientific validity.
- Physical accuracy.
- Reproducibility.

Cross-platform agreement does not automatically establish physical ground truth.

---

# PART G — BENCHMARKING, ACCURACY AND SCIENTIFIC VALIDATION

## 30. Accuracy objectives

I want to achieve the maximum scientifically defensible accuracy possible, ideally approaching 99.99% or 100% for specifically defined tasks where feasible.

However, never guarantee universal scientific accuracy.

Distinguish:

- Data-processing correctness.
- Geometric correctness.
- Numerical conservation.
- Association accuracy.
- Fire-detection accuracy.
- Observation-opportunity accuracy.
- Selective-classification accuracy.
- Probability calibration.
- FRP estimation error.
- Historical reconstruction accuracy.

Using the approximate statistical rule of three:

Upper error-rate bound ≈ 3 / n

Approximately 30,000 independent representative cases with zero observed errors would be required to support an approximate 99.99% accuracy bound at a one-sided 95% confidence level under its assumptions.

Verify the statistical assumptions.

Spatially and temporally correlated satellite observations cannot automatically be counted as independent cases.

High selective accuracy with low classification coverage must not be reported as overall system accuracy.

The system should abstain when scientific evidence is insufficient.

## 31. Experimental metrics

Use appropriate task-specific metrics.

| Scientific task | Metrics |
| --- | --- |
| Candidate generation | Candidate recall, reduction ratio |
| Association matching | Precision, recall, F1-score |
| Classification | False positives, false negatives, confusion matrix |
| Geometry | Area error, IoU discrepancy, distance error |
| FRP comparison | MAE, RMSE, bias, relative bias |
| Measurement agreement | Appropriate agreement statistics |
| Probability calibration | Brier score, calibration error, reliability diagrams |
| Selective prediction | Risk versus coverage |
| Observation opportunity | Class-wise precision, recall and F1 |
| Spatial conservation | Absolute and relative conservation error |
| Uncertainty intervals | Empirical interval coverage |
| Historical analysis | Temporal and spatial stability |
| Software performance | Execution time, memory, throughput and scalability |
| Reproducibility | Consistency under documented execution conditions |

Clearly identify metrics that cannot be validly calculated without appropriate reference labels.

Do not use correlation as the sole measure of measurement agreement.

## 32. Baseline and ablation experiments

Compare at minimum:

- Baseline A: Fixed-distance and fixed-time matching.
- Baseline B: Deterministic footprint-aware matching.
- Baseline C: An appropriate published scientific reference method.
- Proposed algorithm: Final scientifically justified SANYAM-HX methodology.

Initial ablation configurations:

| ID | Configuration |
| --- | --- |
| A0 | Haversine + temporal threshold |
| A1 | Footprint intersection + temporal threshold |
| A2 | A1 + geometry uncertainty |
| A3 | A2 + adaptive temporal modelling |
| A4 | A3 + many-to-many evidence graph |
| A5 | A4 + observation opportunity |
| A6 | A5 + FRP observation operators |
| A7 | A6 + conservative remapping |
| A8 | A7 + calibrated probabilistic inference |
| A9 | A8 + independent supporting evidence |
| A10 | A9 + optional latent physical FRP model |

Improve this experimental design where needed.

Use task-specific ablations rather than expecting every additional module to improve matching F1.

Perform sensitivity analysis across:

- Distance thresholds.
- Temporal thresholds.
- Footprint overlap thresholds.
- Geometry uncertainty.
- Viewing angles.
- Day/night conditions.
- Confidence categories.
- Grid resolution.
- Fire density.
- Observation coverage.
- Missing-data assumptions.
- Algorithm parameters.

Measure whether every added component provides genuine value.

## 33. Scientific testing strategy

Perform:

- Unit tests.
- Integration tests.
- Regression tests.
- Property-based tests.
- Analytical tests.
- Synthetic-data experiments.
- Real satellite experiments.
- Sensitivity analysis.
- Ablation studies.
- Stress tests.
- Performance benchmarks.
- Independent QGIS verification.
- Independent GEE verification.
- Independent satellite evidence checks.
- Cross-region validation.
- Cross-event validation.
- Cross-platform validation.
- Reproducibility testing.

Include difficult test cases such as:

- Complete footprint containment.
- Partial overlap.
- Touching polygon boundaries.
- Non-overlapping nearby observations.
- Multiple VIIRS pixels inside one MODIS footprint.
- Multiple unrelated fires inside a large footprint.
- Missing FRP.
- Invalid coordinates.
- Invalid geometries.
- Off-nadir footprints.
- Cloud-obscured observations.
- Valid non-detections.
- Missing granules.
- Duplicate observations.
- Swath edges.
- Bow-tie effects.
- Antimeridian crossings.
- Different acquisition times.
- Rapidly changing fire intensity.
- Unsupported products.
- Missing scientific coefficients.
- Dense agricultural burning.
- Persistent industrial thermal anomalies.

Prevent data leakage.

Separate training, calibration and final testing by fire events, geographical regions and time periods where appropriate.

Investigate uncertainty in the independent reference labels themselves.

## 34. Experimental study regions

Our preliminary experimental sequence is:

| Experiment | Region | Purpose |
| --- | --- | --- |
| 1 | Synthetic data | Analytical and mathematical correctness |
| 2 | Rajasthan, India | Initial real-data verification |
| 3 | Punjab and Haryana, India | Dense agricultural fires |
| 4 | Mato Grosso, Brazil | Tropical and agricultural fires |
| 5 | California, USA | Large wildfire analysis |
| 6 | Australia | Large-scale bushfires |
| 7 | Canada | Boreal forest fires |
| 8 | Indonesia | Cloud-prone fire environments |
| 9 | Multiple global regions | Generalization and robustness |

### Previous Rajasthan study

Bounding box:

[73, 26, 78, 30]

Longitude: 73°E–78°E.

Latitude: 26°N–30°N.

Observation period: January 2024.

### Previous Mato Grosso study candidate

Bounding box:

[-57, -13, -52, -8]

Study period:

August 10–14, 2025 UTC.

Verify actual granule availability and scientific suitability before adopting these dates.

Select cases representing:

- Different fire intensities.
- Small isolated fires.
- Large wildfires.
- Dense agricultural burning.
- Different vegetation types.
- Different terrain.
- Different observation geometries.
- Cloud-prone environments.
- Different seasons.

Avoid choosing only cases where the proposed algorithm performs well.

---

# PART H — SOFTWARE ARCHITECTURE

## 35. Architectural principles

We are rebuilding SANYAM as a clean modular application.

**Frontend and backend must remain in completely separate top-level folders.**

The scientific backend must be independently executable, understandable, testable and reusable without the frontend.

Researchers should be able to inspect and reproduce experiments without needing to understand the web application.

Investigate separating the pure scientific processing engine from:

- FastAPI.
- Database implementation.
- Frontend.
- External API credentials.
- Network availability.

Evaluate an independent installable Python scientific package inside the backend.

Scientific modules should be callable through:

- Python functions.
- CLI commands.
- Automated tests.
- Jupyter notebooks.
- Research experiments.
- FastAPI services.

Avoid unnecessary microservices and excessive architectural abstraction.

Prefer a modular monolith initially unless scientific or operational requirements justify an alternative.

## 36. Proposed unified repository structure

Use the following structure as our initial architectural proposal, not as an already finalized design:

```
SANYAM/
│
├── backend/
│   ├── scientific_core/
│   │   ├── ingestion/
│   │   ├── standardization/
│   │   ├── quality_control/
│   │   ├── geometry/
│   │   ├── observation_opportunity/
│   │   ├── matching/
│   │   │   ├── baseline/
│   │   │   ├── footprint/
│   │   │   ├── temporal/
│   │   │   ├── probabilistic/
│   │   │   └── graph/
│   │   ├── harmonization/
│   │   │   ├── detection_limits/
│   │   │   ├── pixel_operator/
│   │   │   ├── grid_operator/
│   │   │   ├── symmetric_frp/
│   │   │   └── latent_frp/
│   │   ├── uncertainty/
│   │   ├── aggregation/
│   │   ├── activity/
│   │   ├── evidence/
│   │   ├── evaluation/
│   │   ├── provenance/
│   │   ├── exports/
│   │   └── models/
│   │
│   ├── app/
│   │   ├── api/
│   │   ├── config/
│   │   ├── database/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── schemas/
│   │   └── main.py
│   │
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   ├── scientific/
│   │   ├── regression/
│   │   └── performance/
│   ├── migrations/
│   ├── scripts/
│   ├── pyproject.toml
│   ├── requirements/
│   ├── .env.example
│   └── README.md
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── features/
│   │   ├── maps/
│   │   ├── charts/
│   │   ├── services/
│   │   ├── hooks/
│   │   └── utils/
│   ├── tests/
│   ├── package.json
│   └── README.md
│
├── research/
│   ├── literature_review/
│   ├── papers/
│   ├── atbds/
│   ├── mathematical_models/
│   ├── algorithm_comparisons/
│   ├── hypotheses/
│   ├── research_notes/
│   └── references/
│
├── validation/
│   ├── synthetic/
│   ├── analytical/
│   ├── qgis/
│   ├── gee/
│   │   ├── javascript/
│   │   └── python/
│   ├── planetary_computer/
│   ├── reference_data/
│   ├── statistical/
│   ├── sensitivity_analysis/
│   ├── benchmarks/
│   └── comparison/
│
├── experiments/
│   ├── configurations/
│   ├── notebooks/
│   ├── baselines/
│   ├── ablation_studies/
│   ├── regional_studies/
│   └── reproducibility/
│
├── datasets/
│   ├── manifests/
│   ├── raw/
│   ├── standardized/
│   ├── processed/
│   ├── reference/
│   └── synthetic/
│
├── results/
│   ├── python/
│   ├── qgis/
│   ├── gee/
│   ├── statistical/
│   ├── benchmarks/
│   └── comparison/
│
├── evidence/
│   ├── screenshots/
│   ├── maps/
│   ├── plots/
│   ├── test_reports/
│   ├── validation_reports/
│   ├── processing_logs/
│   └── provenance_records/
│
├── docs/
│   ├── architecture/
│   ├── algorithm/
│   ├── api/
│   ├── database/
│   ├── methodology/
│   ├── decisions/
│   ├── limitations/
│   ├── risks/
│   └── user_guides/
│
├── deployment/
├── .devcontainer/
├── .github/
│   └── workflows/
├── README.md
├── CHANGELOG.md
├── CITATION.cff
├── LICENSE
└── .gitignore
```

Evaluate and improve this architecture.

Pay particular attention to avoiding duplicated responsibilities between:

- Backend tests and validation experiments.
- Validation and experiments.
- Results and evidence.
- Backend evidence modules and repository evidence storage.
- Research documentation and technical documentation.

Define clear ownership and purpose for each directory.

Large satellite datasets and generated experimental outputs should not be committed directly to GitHub.

Store reproducible manifests, checksums, important compact evidence and acquisition procedures.

## 37. Database and storage architecture

Investigate:

- PostgreSQL.
- PostGIS.
- SQLite for local or offline testing.
- SQLAlchemy.
- Database migrations.
- GeoPackage.
- GeoParquet and Parquet.
- Cloud-optimized GeoTIFF.
- NetCDF.
- Appropriate chunked scientific data formats.
- External object storage.

Potential database entities:

- raw_assets
- products
- platforms
- processing_runs
- observations
- qc_results
- footprint_geometries
- observation_opportunities
- candidate_associations
- association_evidence
- event_candidates
- measurement_results
- grid_cells
- aggregation_results
- independent_evidence
- validation_results
- experiment_manifests

These are candidates, not finalized tables.

Investigate:

- Primary and foreign keys.
- Spatial indexes.
- Temporal indexes.
- Provenance relationships.
- Algorithm versioning.
- Idempotent ingestion.
- Dataset isolation.
- Efficient querying.
- Historical reproducibility.
- Database portability.
- Separation of raw and derived measurements.

Design API contracts only after determining the scientific outputs.

---

# PART I — TECHNOLOGY STACK AND DEVELOPMENT ENVIRONMENT

## 38. Proposed technology stack

Evaluate and finalize technologies before implementation.

### Scientific Python

- Python
- NumPy
- Pandas
- SciPy
- Shapely
- GeoPandas
- PyProj
- GDAL
- Rasterio
- PyHDF
- Xarray
- NetCDF4
- NetworkX
- Scikit-learn
- PyMC or NumPyro, if scientifically justified
- PySTAC Client
- Planetary Computer SDK
- Dask, where necessary
- Pytest
- Hypothesis

### Application backend

- FastAPI
- SQLAlchemy
- SQLite
- PostgreSQL
- PostGIS
- Appropriate migration tools

### Frontend

- React
- Vite
- JavaScript
- Suitable geospatial mapping libraries
- Suitable scientific charting libraries

### Verification

- QGIS
- Google Earth Engine
- GEE Plugin for QGIS
- Earth Engine Python API
- Jupyter Notebooks
- Google Colab
- Kaggle

### Development and deployment

- Codex
- GitHub
- GitHub Codespaces
- GitHub Actions
- GitHub Codespaces Secrets
- Dev Containers
- Docker, if justified
- Appropriate cloud computing and storage services

For every dependency, explain:

- Why it is required.
- Which module uses it.
- Whether a simpler alternative exists.
- Computational overhead.
- Installation complexity.
- Platform compatibility.
- Licensing.
- Reproducibility implications.

Do not add dependencies unnecessarily.

## 39. Computing and budget constraints

I use:

- Intel-based MacBook Pro 2019.
- A Windows laptop with limited RAM.
- Codex.
- Antigravity.
- GitHub Codespaces.
- Google Colab.
- Kaggle.
- Free or affordable student cloud services.

I prefer minimizing local storage requirements and computational load on my Mac.

Investigate:

- Cloud-hosted geospatial processing.
- Remote notebooks.
- Efficient CPU processing.
- Spatial indexing.
- Chunked processing.
- Parallel processing.
- Dask.
- Cloud-optimized data formats.
- STAC-based data access.
- Remote object storage.
- GPU and TPU acceleration where genuinely useful.

Do not assume GPU or TPU acceleration is useful for ordinary polygon geometry operations.

Determine the hardware and computing requirements of each scientific module.

Verify current free-tier limits, service availability, quotas and pricing before relying on them.

## 40. Codex, GitHub and Codespaces synchronization

I use Codex, Antigravity on my Intel-based MacBook Pro 2019 for development.

I want GitHub Codespaces to support execution, testing, debugging and scientific experimentation.

GitHub should serve as the central version-controlled repository.

Design a safe synchronization workflow between:

Local Mac + Codex + Antigravity

↓

GitHub repository

↓

GitHub Codespaces

↓

GitHub Actions

Requirements:

- The main branch should contain stable and verified code.
- Experimental algorithms should use separate branches.
- Develop features through a safe branch-based workflow.
- Use pull requests and automated checks where appropriate.
- Preserve uncommitted changes.
- Preserve local environment files and virtual environments.
- Preserve local datasets and experimental corrections.
- Never overwrite local changes without approval.
- Never execute destructive Git commands without explaining their consequences.
- Do not automatically force-push.
- Do not expose credentials in Git history.
- Maintain a comprehensive .gitignore.
- Provide .env.example files without actual credentials.
- Evaluate GitHub Codespaces Secrets.
- Maintain reproducible Python and JavaScript dependency specifications.
- Evaluate .devcontainer configuration.
- Use GitHub Actions for automated testing and scientific regression tests.
- Preserve research documents and compact scientific evidence.
- Store large datasets externally.
- Associate important results with Git commit hashes and experiment manifests.

Discuss and finalize this workflow before implementation.

Create a clear development strategy for using Codex to modify the repository while using Codespaces to execute and independently inspect the software.

Before implementing any module, define its:

- Scientific requirements.
- Technical requirements.
- Interfaces.
- Acceptance criteria.
- Tests.
- Verification procedures.
- Evidence outputs.

---

# PART J — APPLICATION AND RESEARCH EVIDENCE

## 41. Eventual frontend requirements

The final frontend should potentially provide:

- Scientific overview dashboard.
- Unified hotspot explorer.
- MODIS and VIIRS layer comparison.
- Satellite-specific filtering.
- Product and collection filtering.
- Pixel footprint visualization.
- Explainable hotspot associations.
- Temporal comparisons.
- FRP comparisons.
- Observation-opportunity visualization.
- Confidence and uncertainty visualization.
- Common-grid visualization.
- Historical burning-activity calendar.
- Regional and seasonal activity analysis.
- Algorithm comparison.
- Experiment comparison.
- Scientific validation dashboard.
- Evidence and provenance explorer.
- Downloadable scientific data.
- Downloadable research reports.

Do not finalize the frontend before understanding the actual backend outputs.

The frontend must accurately communicate scientific uncertainty.

Never present experimental, uncalibrated or unsupported results as established facts.

## 42. Evidence preservation and reproducibility

Every experiment should generate structured evidence containing:

- Unique experiment ID.
- Processing-run ID.
- Dataset manifest.
- Data source.
- Product identifier.
- Product and collection version.
- Acquisition timestamps.
- Geographical boundaries.
- Configuration parameters.
- Algorithm version.
- Git commit hash.
- Software dependency versions.
- Random seeds.
- Input-file checksums.
- Output-file checksums.
- Processing logs.
- QC results.
- Exclusion reasons.
- Validation metrics.
- Comparison reports.
- Known limitations.
- Figures and maps.
- Scientific interpretation.

Prefer structured machine-readable evidence over screenshots alone.

Investigate suitable formats for:

- Experiment manifests.
- Scientific configurations.
- Processing logs.
- Validation metrics.
- Dataset provenance.
- Result tables.
- Scientific reports.
- Geospatial outputs.

An independent researcher should be able to understand and reproduce an experiment using its recorded inputs, configuration, source code and instructions.

## 43. Scientific documentation

Maintain the following living documents:

- Project requirements.
- Literature review.
- Product and dataset catalogue.
- Mathematical foundations.
- Algorithm comparison report.
- Scientific methodology.
- Hypothesis register.
- Scientific decision register.
- Architecture decision records.
- Technology decision register.
- Database design.
- API contracts.
- Experiment protocols.
- Validation and verification plan.
- Benchmark reports.
- Limitations register.
- Risk register.
- Development roadmap.
- Reproducibility guide.
- Research paper outline.

Every significant decision should record:

- Unique decision ID.
- Scientific or technical question.
- Decision status.
- Proposed approach.
- Alternatives considered.
- Supporting evidence.
- Mathematical justification.
- Trade-offs.
- Known risks.
- Validation requirements.
- Remaining uncertainties.
- Final decision and reasoning.

Possible statuses:

- PROPOSED
- UNDER_RESEARCH
- EXPERIMENTAL
- ACCEPTED
- REJECTED
- DEFERRED
- REQUIRES_VALIDATION

---

# PART K — RESEARCH AND DEVELOPMENT ROADMAP

## 44. Mandatory discussion sequence

We will discuss the project in the following phases before production implementation:

### Phase 0 — Audit existing research

- Analyze the SKH master documentation.
- Review previous implementations.
- Inspect previous benchmark results.
- Identify incorrect or unsupported assumptions.
- Identify missing scientific research.

### Phase 1 — Scientific problem definition

- Define harmonization.
- Define research objectives.
- Define scientific scope.
- Define hypotheses.
- Define measurable research contributions.

### Phase 2 — Satellite scientific foundations

- Understand MODIS and VIIRS.
- Understand detection algorithms.
- Understand footprints and geometry.
- Understand FRP, FRE and brightness temperature.
- Understand temporal sampling and observation opportunity.

### Phase 3 — Data sources and product selection

- Verify satellite products.
- Verify collection versions.
- Finalize standard and NRT data roles.
- Investigate geolocation products.
- Establish product compatibility.

### Phase 4 — Literature review and algorithm comparison

- Study established scientific methods.
- Compare existing algorithms.
- Compare our documented algorithm.
- Investigate alternatives and improvements.

### Phase 5 — Mathematical foundations

- Spatial mathematics.
- Temporal matching.
- Polygon geometry.
- FRP observation operators.
- Statistical modelling.
- Uncertainty propagation.
- Conservative remapping.

### Phase 6 — Final hybrid algorithm

- Critically evaluate SANYAM-HX.
- Identify the deterministic core.
- Identify optional probabilistic components.
- Establish the final scientific pipeline.
- Define inputs and outputs for every stage.

### Phase 7 — Uncertainty and confidence

- Geometry uncertainty.
- Measurement uncertainty.
- Detection probability.
- Confidence calibration.
- Selective classification.
- Ambiguous and unresolved observations.

### Phase 8 — Scientific validation methodology

- Define reference observations.
- Define ground-truth limitations.
- Define analytical and synthetic experiments.
- Define QGIS and GEE verification.
- Define independent supporting evidence.

### Phase 9 — Experimental design

- Study regions.
- Data-selection protocols.
- Baselines.
- Benchmark design.
- Ablation studies.
- Sensitivity analysis.
- Statistical evaluation.

### Phase 10 — Backend architecture

- Scientific core package.
- Module interfaces.
- Processing pipeline.
- CLI.
- Research notebooks.
- FastAPI integration.
- Testing strategy.

### Phase 11 — Database and storage

- Database entities.
- Spatial database requirements.
- Data formats.
- Provenance.
- Large-data storage.
- Dataset manifests.

### Phase 12 — API architecture

- API contracts.
- Scientific outputs.
- Query capabilities.
- Experiment execution.
- Export services.
- Error handling.

### Phase 13 — Frontend architecture

- Maps.
- Scientific dashboards.
- Uncertainty communication.
- Burning calendar.
- FRP comparison.
- Evidence explorer.

### Phase 14 — Infrastructure and GitHub workflow

- Codex workflow.
- GitHub repository.
- GitHub Codespaces.
- GitHub Actions.
- Dev Containers.
- Cloud computing.
- Storage.
- Security.
- Budget.

### Phase 15 — Testing and reproducibility

- Acceptance criteria.
- Test design.
- Independent verification.
- Scientific regression tests.
- Evidence preservation.
- Reproducible environments.

### Phase 16 — Complete master documentation

Combine all accepted decisions into:

- Final scientific methodology.
- Final mathematical algorithms.
- Final architecture.
- Final database design.
- Final technology stack.
- Final validation strategy.
- Final development plan.

### Phase 17 — Critical scientific and architectural review

Review the complete proposed system as if preparing it for academic publication and external scientific assessment.

Identify remaining weaknesses, risks and unsupported claims.

### Phase 18 — Implementation approval

Begin production implementation only after my explicit approval.

## 45. Required discussion output after each phase

At the end of each phase, provide:

1. What we learned.
2. Scientific conclusions.
3. Verified facts.
4. Important research references.
5. Accepted decisions.
6. Rejected approaches.
7. Experimental approaches.
8. Pending decisions.
9. Known limitations.
10. Remaining questions.
11. Updated project specifications.
12. Dependencies on future phases.

Maintain continuity between phases.

Do not jump directly into implementation.

## 46. Proposed implementation sequence after approval

Once the research and architecture have been approved, follow a module-by-module development strategy.

### Implementation Phase 1 — Scientific foundation

- Repository and environment setup.
- Native MODIS ingestion.
- Native VIIRS ingestion.
- Raw-data preservation.
- Provenance.
- Common observation schema.
- Product-specific quality control.
- Haversine baseline.

### Implementation Phase 2 — Geometry engine

- Swath geolocation.
- Footprint reconstruction.
- Geometry uncertainty.
- Spatial indexing.
- Polygon overlap.
- Spatial and temporal matching.
- QGIS verification.

### Implementation Phase 3 — Scientific harmonization

- Observation opportunity.
- Many-to-many evidence graph.
- Published FRP observation operators.
- Conservative spatial remapping.
- Common-grid analysis.
- Historical burning-activity analysis.

### Implementation Phase 4 — Advanced research

- Independent reference datasets.
- Probabilistic association.
- Confidence calibration.
- Selective classification.
- Microsoft Planetary Computer integration.
- Sentinel and Landsat evidence.
- Optional Bayesian latent FRP modelling.
- Optional ML/DL where justified.

### Implementation Phase 5 — Scientific evaluation

- Real satellite experiments.
- Multi-region validation.
- Cross-platform verification.
- Sensitivity analysis.
- Ablation studies.
- Statistical analysis.
- Reproducible research reports.

### Implementation Phase 6 — Application development

- FastAPI integration.
- Database integration.
- Frontend development.
- Hotspot explorer.
- Burning calendar.
- FRP analysis.
- Uncertainty visualization.
- Evidence explorer.
- Scientific exports.

### Implementation Phase 7 — Publication and deployment

- Research manuscript.
- Scientific documentation.
- Public repository.
- Reproducible experiment package.
- Failure-case and limitations reporting.
- Application deployment.

Every module should pass its defined acceptance tests before being integrated into the complete pipeline.

---

# PART L — FIRST RESPONSE INSTRUCTIONS

## 47. What I want you to do first

Do not generate production implementation code.

Do not initialize a repository.

Do not create backend or frontend files.

Do not finalize technologies prematurely.

Begin by:

1. Summarizing your understanding of SANYAM.
2. Identifying our precise scientific objectives.
3. Explaining the difference between observation harmonization, association, measurement harmonization and physical fire-event inference.
4. Identifying potentially incorrect assumptions in our previous research.
5. Identifying missing research areas.
6. Evaluating whether SANYAM-HX is scientifically justified.
7. Identifying which components are established methods and which are experimental.
8. Evaluating our proposed repository architecture.
9. Evaluating the separation between the scientific core and the FastAPI application.
10. Establishing the project decision register.
11. Identifying required papers, documentation, datasets and previous project files.
12. Improving the discussion roadmap where necessary.
13. Identifying our potential original research contributions.
14. Identifying what can realistically be validated near 99.99% accuracy.
15. Identifying major scientific and architectural risks.
16. Beginning Phase 0: Audit of the existing research.

Discuss each topic progressively.

For important decisions, present alternatives, supporting evidence, trade-offs and your recommendation.

Allow me to discuss and approve important decisions before moving forward.

Our ultimate goal is to develop the most scientifically defensible, accurate, explainable, independently testable, computationally practical and reproducible MODIS–VIIRS harmonization framework that we can reasonably build.

**Scientific correctness must always take priority over unnecessary complexity, impressive-looking accuracy values, unsupported AI integration or attractive visual demonstrations.**