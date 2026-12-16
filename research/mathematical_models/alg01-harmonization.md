# SANYAM-HX mathematical specification

## ALG-01 coordinate and time conventions

Coordinates are two-dimensional WGS 84 geographic positions in OGC:CRS84
order `[longitude, latitude]`, in decimal degrees. Admitted longitudes are
in `[-180, 180)` and latitudes in `[-90, 90]`. The numerical distance
helper also accepts +180° as equivalent to −180°. Preserve original axes,
coordinates and CRS in source evidence. Transform projected coordinates into
CRS84 before applying the point model. Convert angular differences to radians
for trigonometry. At the poles longitude has no effect. Use the shorter
longitude gap across the antimeridian. No reprojection or implicit coordinate
repair happens during association.

Compare the stored Gregorian UTC Z acquisition representatives through
microseconds. The parser rejects malformed dates, non-Z offsets and leap
second labels. Preserve the declared precision, from minute through
microsecond, and any independent half-open acquisition interval. A minute
label anchored to the start of its minute still has minute precision. Coarse
day, unknown precision, missing representative, and granule-support times
are ineligible. Time is measured from acquisition, with neither
availability nor ingestion time used as a substitute. The baseline tests
representatives even when their uncertainty intervals straddle a threshold.
An interval-aware alternative requires a separate method.

## Spherical centroid comparator

**ESTABLISHED** mathematics, **EXPERIMENTAL** application. Let φ be latitude,
δ the shorter longitude difference, and R the configured spherical radius
in metres. Use

```text
a = sin²((φ₂ − φ₁)/2) + cos φ₁ cos φ₂ sin²(δ/2)
b = sin²((φ₂ + φ₁)/2) + cos φ₁ cos φ₂ sin²((π − δ)/2)
θ = 2 atan2(√a, √b)
d = R θ
Δt = |t₂ − t₁| in seconds
```

Computing the complementary haversine *b* directly preserves information
near antipodes that cancellation in `1−a` would lose. Compute the square
roots as hypotenuses and the longitude complement from a compensated sum.
This also preserves small longitude gaps at the date line and avoids
squaring a tiny arc component before taking its square root. Set the cosine
weight to zero at an exact pole. Return the minor arc in metres. Identical
coordinates and equivalent pole or date-line representations yield zero.
The 6,371,000 m reference radius comes from the provisional checked-in
fixture and SKH §7.2.3. It remains an explicit configurable spherical
convention pending reviewer disposition. A WGS 84 ellipsoidal geodesic
uses an oblate Earth model and will yield geographically varying residuals.
A projected Euclidean distance has a different, CRS-dependent scale error.

Require both `d <= D` and `Δt <= T` on the computed binary64 values, without a
scientific epsilon or rounding for display. Values at the exact
representable boundary are included. Last-bit differences in platform
math libraries may affect arbitrarily close spatial boundary cases.
Report the threshold margin and compare boundary cases to a higher-precision
reference when adjudication matters. Verification tolerances apply to
comparing implementations. The temporal index widens its search bound
by one floating-point step and floors that bound in integer microseconds
before binary search. Recheck the actual reported delta under the original
inclusive gate. This padding only protects search completeness.

## Candidate graph and dispositions

Let eligible vertices be a subset of the immutable input observation IDs.
The graph is bipartite by descriptor instrument. Its edges are the qualifying
MODIS–VIIRS endpoint pairs for the specified scope. Distinct source
IDs survive even if the position, time, or measurements coincide.
Candidate identity uses contract v1 SHA-256 over the RFC 8785 canonical
array of edge namespace, identity version, run ID, configuration ID, MODIS
ID and VIIRS ID. Disposition identity uses its corresponding run and
observation recipe. Edges sort by MODIS and VIIRS ID and dispositions by
observation ID. Reusing the same unregistered attempt ID for an identical
local input reproduces the same output. A new attempt generates
new edge and disposition IDs. Compare candidate sets across runs using
ordered endpoint pairs.

Eligibility checks include product scope, descriptor verification,
declared source non-detection, selected blocking QC failures, configured
native confidence, usable centroid and usable acquisition representative.
Missing information is represented in the source record and in exclusion
reason codes. Degree zero with a complete eligible search is
`UNMATCHED`. A single eligible edge gives `HAS_ELIGIBLE_EDGE`. Several give
`AMBIGUOUS` under ALG-01's degree rule and all edges remain `ELIGIBLE`.
`NOT_EVALUATED` denotes an excluded observation. Each input observation
has one disposition. Edges carry null association probabilities.
Graph connectivity and graph degree describe candidate evidence.
Physical event inference requires separate hypotheses and validation.

## Sensitivity and complexity

Cross thresholds 500, 1,000, 2,000 and 5,000 m with 300, 900, 1,800
and 3,600 s. The 2,000 m / 1,800 s setting is the experimental reference
preset from SD-002. For fixed eligible vertices, distance model and time
model, both gates are monotone. If `D₁ ≤ D₂` and `T₁ ≤ T₂`, then
`E(D₁,T₁) ⊆ E(D₂,T₂)` in endpoint space. Computing the widest set
once and applying the original metric gates to that set is exact under
those conditions. Different QC or confidence policies invalidate that
comparison.

For N admitted observations, M eligible MODIS, V eligible VIIRS, K pairs
inside the conservative temporal window, and E accepted edges, the index
takes `O(N log N + M log(V+1) + K + E log(E+1))` time plus linear
work in the canonical input record bytes used for fingerprinting.
Working memory is `O(N + E)` beyond the admitted bundle, plus transient
canonicalization of a single touched record. The scan stores no full
Cartesian product and makes no per-window copy. K can reach M×V and the
output itself can also be quadratic. The grid reuses the widest edge
metrics and streams one result at a time. Beyond the widest search, for
16 settings it scans at most `16 E_max` cached pairs and materializes
each run's dispositions, sorted edges and output IDs. A consumer that
retains every returned graph incurs the sum of those output sizes.
A dense-time spatial index and partitioned output remain research options.
Require exact recall against exhaustive evaluation before adopting either.

## ALG-02 footprint and opportunity proposal

**PROPOSED** under SD-003/004. Define each physical support S as the
valid footprint of the exact qualified observation, with recorded CRS,
position/shape uncertainty and edge model. Prefer native corners or
traceably reconstructed support from matched geolocation. An oriented
approximation needs justified dimensions and orientation, plus versioned
construction evidence and a separate quality tier. If orientation or
corners are unavailable, retain the point and dimensions where supported.
An unoriented approximation requires an explicit separate model and
validation.

Validate finite positions, rings, topology, positive area and geometry
ownership before overlay. Record any versioned repair and area impact
separately. Abstain when a geometry remains invalid or cannot be
reconstructed. Split or unwrap at the date line consistently with edge
interpolation, use a polar-safe construction where applicable, and test
coverage, topology and overlay conservation at seams. Measure area in an
appropriate common equal-area CRS or with a validated ellipsoidal
algorithm. Record CRS, units, segmentation and tolerances. Index
envelopes that enclose the actual support and any allowed separation
buffer, with no unrelated centroid cutoff. Test conservativeness against
exhaustive geometry.

For positive-area footprints A and B, report intersection area I in m²,
IoU `I/(area(A)+area(B)−I)`, smaller-support fraction
`I/min(area(A),area(B))`, and directional fractions `I/area(A)` and
`I/area(B)`. Report minimum polygon-set separation in metres using a
declared metric. Touching or overlapping polygons have zero separation.
Closed-set touching can have zero area. Positive intersection and optional
separation criteria, directional evidence, geometry quality, uncertainty
and UTC compatibility play separate roles. The same interval-compatibility
policy must hold in the index and exhaustive comparator. Uncertainty should
report the geometry tier and known positional limits, with perturbation
and sensitivity checks before any statistical interpretation.

Opportunity is defined for a named sensor, overpass and spatial support,
using qualified masks, geolocation, QA and collection-specific sensitivity.
Use an explicit evidence hierarchy. A qualified source detection supports
`FIRE_DETECTED`. Usable observed support with qualified non-detection
supports `VALID_NON_DETECTION`. Verified cloud impairment supports
`CLOUD_OBSCURED`. Known swath exterior supports `OUTSIDE_SWATH`.
Known unusable measurements or QA failures support `INVALID_OBSERVATION`.
A missing granule, unavailable coverage evidence or unresolved class yields
`UNKNOWN` with a reason differentiating missing coverage from other unknowns.
`OUTSIDE_SWATH` requires positive evidence about the swath boundary.
Qualified non-detection has a sensor- and context-dependent detection
limit. A detection-only FIRMS record provides no independent evidence for
an unseen location.

### Geometry tiers and qualification

These are **PROPOSED** eligibility tiers for geometry evaluation. The
authoritative contract vocabulary and tier admission policy need separate
review. A synthetic geometry check verifies the overlay calculation on the
fixtures and tolerances exercised. Product-specific measurement support requires the separate
[native reader and geolocation gates](../research_notes/task-011a-firms/qualification.md#native-profile-qualification-handoff).

| Tier | Required evidence | Proposed use |
| --- | --- | --- |
| Provider corners | Verified native vertex source, order, measurement identity, edge convention and positional metadata. | Eligible after matching actual observation and checking coverage and independent geometry residuals. |
| Traceable reconstruction | Matched native geolocation, a validated sampling/edge model accounting for scan aggregation and scan position, plus versioned reconstruction and residual evidence. | Evaluate separately from provider corners. Preserve reconstruction and uncertainty provenance. |
| Oriented approximation | Independently supported dimensions and orientation, declared construction, validity domain and error bounds. | Study as an approximation stratum. Compare with qualified geometry before enabling it. FIRMS scan/track gives dimensions only. |
| Unoriented approximation | Supported dimensions, explicit orientation assumption and independently assessed error bounds. | Evaluate as a separate proposed model with its own validity domain and validation. Preserve point-only support when orientation evidence is insufficient for the requested use. |
| Point only / unusable | Only a centroid is supported, or geometry is absent, invalid, conflicting or out of domain. | Retain the original observation and reason. Apply a separately identified ALG-01 comparator if eligible. Abstain from ALG-02 footprint claims. |

Select and version one UTC policy per experiment. An analyst can compare
a representative-time gate with a separately proposed interval-aware
gate using independently supported bounds. Treat a justified interval as
half-open and compute the infimum of feasible separations with endpoint
semantics recorded. Where an uncertain time can cross a gate, report the
boundary ambiguity and evaluate alternate admissible timings. Granule
coverage and missing time precision alone cannot locate a pixel in time.
Thresholds and equality/touch semantics for ALG-02 need approval. The 1,800 s
ALG-01 default applies to its existing reported-time method.

For candidate generation, bound spatial envelopes and permitted temporal
ranges conservatively under the chosen final predicates, including seam
splits and any allowed polygon separation. Deduplicate index hits by the
fixed-polarity endpoint pair and apply the exact final spatial and temporal
gates. Verify complete recall for containment, thin elongation, just-in and
just-out thresholds, polarity reversal of directional overlap, touching,
multiple parts and longitude/polar seams. Positive area and polygon-set
separation answer different questions. Track centroid distance separately.
Require exhaustive candidate equality before using a new spatial index.
A projected separation policy must document distortion independently of
the equal-area area policy. Record the ellipsoid, coordinate transforms,
axis order, edge interpolation/densification, and numeric tie policy.

Preserve the observed geometry apart from any repair. Require a reviewed
repair policy and record before/after topology, part counts and area change
when applicable. Capture product-specific positional, timing and orientation
bounds or an explicit unknown. Report perturbation-induced changes to
candidate membership, metric intervals and associated abstention. Keep
many-to-many candidates when several remain eligible. A complete eligible
search with no edge differs from abstention for cases with insufficient
evidence. Probability fields remain null for uncalibrated evidence.
Use the [validation matrix](../research_notes/verification-plan.md#proposed-validation-matrix)
to select exact fixture invariants and review tolerance before experiments.

### Opportunity boundaries

Require independently qualified evidence for the target location, acquisition
support, mask and QA. Assess flanking times and clouds only under their own
acquisition and coverage context. The mapping from native classes to the six
opportunity states needs per-platform rules and reproducible mask/geolocation
alignment. Specify conflict handling in the reader/profile review. If two
claims conflict and the reviewed precedence cannot resolve them, return
`UNKNOWN` with the original evidence. Record unknown, excluded and usable
support in the experiment denominators. A qualified non-detection only
characterizes the stated sensor, acquisition and context-dependent
detection limit.

## ALG-03 FRP and grid proposal

**REQUIRES_VALIDATION** under SD-005/006. FRP is an instantaneous or
acquisition-supported power in MW (MJ/s). Keep source tokens, units,
scaling, saturation/quality status, window, sensor/product/version,
spatial support and retrieval lineage. Shared retrieval support needs a
single attributable contribution under a documented deduplication rule.
Repeated detection points and repeated edges cannot each claim the same
retrieval. Compare like measurement support and time after eligibility
checks. With latent radiative power density `P(x,t)`, a sensor-specific
forward model is `yᵢ = Hᵢ[P] + εᵢ`. Model H may express spatial response,
temporal response, detection/censoring, retrieval scaling and context.
Unknown, saturated and censoring cases need separate handling. Estimating
latent power or a cross-sensor response requires identifiable parameters,
validity bounds and independently tested residuals. Preserve per-sensor
measurements and use no unverified coefficient.

For a comparable difference, propagate variance
`Var(A−B)=Var(A)+Var(B)−2 Cov(A,B)` where those terms are justified.
Retain covariance from shared retrieval or auxiliary inputs and separate
representativeness uncertainty. For nonlinear operators use an evaluated
propagation scheme and report input assumptions and sensitivity. Estimate
sensor bias on comparable reference supports and report which sensor
or independent reference defines the sign. A time integral of power
yields FRE in MJ when seconds and MW are used. That calculation needs an
explicit sampling/interpolation model, coverage treatment and uncertainty.
Summing instantaneous FRP across overpass times does not evaluate it.

Define an equal-area metre CRS for the domain, fixed origin, extent and
configurable cell size. A 1,000 m grid is an experimental option.
Apply half-open cells `[x₀+i h, x₀+(i+1)h) × [y₀+j h, y₀+(j+1)h)`
for point membership and UTC days `[00:00Z, next 00:00Z)` for assigned
acquisition representatives. Footprints are clipped to cells. When a
qualified extensive quantity has support S, a uniform-support model
allocates to a cell C with weight `area(S∩C)/area(S)`, retaining outside
and any unusable fractions explicitly. Deduplicate verified shared
retrievals before allocation. Record mask coverage separately and leave
unavailable FRP null. Keep single-acquisition or separately interpretable
daily sample statistics. Check nonnegative weights, partition area,
and input = allocated + accounted residual for each measurement, support,
and aggregate. Report absolute and relative conservation error with a
declared absolute floor for near-zero totals.

### Measurement comparability and uncertainty

**REQUIRES_VALIDATION.** First report native BT by band with calibration
collection, view conditions, quality/saturation flags and missingness.
MODIS channel 21/22 and channel 31 BT and VIIRS I4/I5 BT have distinct
spectral response and sampling support. Sharing kelvin units establishes
no retrieval equivalence. Study any transformation with a declared
radiometric reference, relevant bandpasses and independently assessed
context and uncertainty. The documented product fields and limitations are
in the [qualification register](../research_notes/task-011a-firms/qualification.md#scientific-interpretation-and-comparability).

For FRP, require applicable calibration, spatial and temporal alignment
of the measurement support, valid QA and attributable raw retrieval lineage.
Preserve MODIS contextual MIR power and the reported VIIRS FRP fractions in
MW, with links to their shared M13 retrieval and the provider's assignment
to I-band detections. The I-band polygon describes detection support. A
fraction assigned to that detection does not establish independently
qualified 375 m radiometric support or a spatial distribution of power within
the M13 observation. Reconcile attributable fractions and partial coverage
under the applicable product release. Preserve distinct valid fractions and
prevent counting the full retrieval again for each fraction or graph edge.

Conservative remapping requires independently qualified support for the
quantity being allocated, including verified retrieval ownership and
applicable residual bow-tie QA. Use a detection polygon for an FRP
allocation only when independent qualification establishes it as applicable
measurement support under a reviewed model. When attribution or
measurement support is unresolved, retain the native reports and mark
support-based FRP allocations unavailable with the reason. Saturation,
censoring, insufficient background and unknown calibration require explicit
dispositions. Retain raw encodings and evidence-backed null reasons.
[VIIRS Collection 2 guide, §§3.1.2–3.1.3](../research_notes/task-011a-firms/sources.md#supplemental-verification-and-literature-locators)

The proposed first comparison is paired native MW differences on
comparable measurement support. Register an FRP-specific acquisition-time
gate and applicable view-angle, day/night and product-QA strata separately
from association eligibility. Report units, provenance and exclusion reasons
when a pair fails the measurement gate. Changing the FRP gate recomputes
measurement eligibility and dependent results while preserving the stored
association graph. If the measurement window requires pairs outside that
graph, generate the required measurement candidates separately with their
own provenance. Record detection selection, overlap and losses due to
eligibility. [FRP-001](../../docs/requirements/scientific_requirements.md#frp-001)
· [RES-001 recomputation](../../docs/requirements/software_requirements.md#applicability-and-recomputation-for-res-001)
Alternatively report each sensor's distribution and coverage when pairing
fails. A forward operator from latent power, band-normalization model or
calibration fit requires its own data and identified parameters. Defer
transfer across platforms, bands or scales until residual distributions and
transfer bounds have independent held-out evidence. No numerical coefficient
is needed for the proposed initial comparison. Separate calibration,
retrieval, geolocation, evolution, representativeness and sampling
uncertainty. Preserve unknown covariance and test sensitivity to plausible
dependencies where justified. Marginal intervals alone do not determine the
uncertainty of a difference.

### Daily grid and coverage sensitivity

**PROPOSED.** Use declared equal-area CRS, grid origin/extent, resolution and
UTC acquisition assignments per sensor and acquisition group. Mark seam,
domain and polar handling. Sensitivity should vary resolution, grid origin,
allocation geometry, clipping and the usable observation-opportunity
denominator. Prefer accumulation by fully attributed extensive measurement
within one independently qualified measurement support. Keep per-overpass
MW totals, native detection-row counts and valid-area fractions separate.
Report an area-normalized density only for a declared quantity and a
positive usable area, with units such as MW/km² for a qualified same-overpass
FRP total. Zero usable area yields unavailable density. Publish daily
available-sample counts, eligible/unknown coverage and any predeclared
descriptive statistic with its units. Preserve missing FRP as unavailable.
A cross-overpass sum of instantaneous MW has no interpretation as observed
energy. The separate FRE gate is [deferred under SD-008](../../docs/decisions/scientific_decision_register.md#owner-dispositions--2026-12-08).

Use a conservation ledger for each qualified retrieval. Account for
within-domain allocations, beyond-domain residual and any unevaluable
support relative to the original support area. Confirm that overlap between
support pieces or repeated assets does not replicate one retrieval or
inflate per-overpass usable area. Calculate observed area from the union
under the registered mask/coverage policy with known data eligibility.
Keep known, obscured and unknown denominators visible. Compare
uniform-area allocation with centroid binning as a sensitivity case and
report the effect of unresolved subpixel power distribution. Grid stability
and conservation do not certify local FRP or physical burned area.

### Historical sampled activity

**PROPOSED** under [AGG-003](../../docs/requirements/scientific_requirements.md#agg-003).
For a declared region or grid cell, seasonal window and platform scope,
report the number of unique usable overpasses with at least one qualifying
detection divided by the number of unique applicable usable overpasses.
Register the platform/product and acquisition grouping, overpass key,
coverage eligibility, and detection policy. Record platform availability,
the numerator, denominator, and excluded or unknown opportunity support.
Several detection rows in one usable overpass contribute at most one visit
and one detected visit. A zero usable-overpass denominator, including an
unobserved month, yields unknown sampled activity. Keep the visit-based
fraction separate from detection-row counts and area-normalized densities.
Interpret it as conditional on the usable sample and count coverage limits
and platform changes when comparing seasons. Agricultural attribution and
persistent anomaly interpretation require independent support. Verify counts
against independently enumerated usable visits.

## ALG-04 and ALG-05 research gates

**EXPERIMENTAL / REQUIRES_VALIDATION**. Compare adaptive buffers driven
by measured geometry, viewing support, temporal precision and justified
evolution limits. Declare an operational domain and compare candidate recall
against exhaustive support bounds. Evaluate score components under
perturbation and ablation, with correlated evidence explicitly handled.
A heuristic score is uncalibrated. For probabilities define a precise
pair hypothesis and valid sampling population, treat uncertain labels
explicitly, and evaluate on event-disjoint training, calibration and held-out test
splits. Report a held-out reliability curve, Brier score, calibration error
with its binning policy, and risk and retained fraction at each evaluated
threshold. [UNC-002](../../docs/requirements/scientific_requirements.md#unc-002)
Explore robust residuals, errors-in-variables and context-specific
measurement response if references support them. Graph degree,
components or clusters can diagnose ambiguities. A physical event model
has a separate target, truth protocol and holdout evaluation.
Machine learning requires evidence of a research benefit over interpretable
methods.

ALG-02 needs qualified geolocation, geometry and opportunity masks,
analytical intersections, and index recall checks. ALG-03 needs qualified
retrieval lineage, measurement support, uncertainty and independent
conservation and FRP checks. ALG-04 needs an uncertainty model, reference
labels, calibration and held-out comparison. ALG-05 needs a preregistered
study, qualified records, independent reference coverage and cross-platform
reproduction. The current execution remains ALG-01.

## Evidence and source boundaries

The project starting sources are [SKH §§6–8 and 13](../references/SKH_MASTER_Documentation.md),
[HX §§9, 16–23 and 30–34](../references/SANYAM-HX_MASTER_RESEARCH_PROMPT.md),
the [research audit](../research_notes/research_audit.md), and
[scientific decisions SD-001–009](../../docs/decisions/scientific_decision_register.md).
The local [Task 011A register, M02, M06 and V04, V11–V12](../research_notes/task-011a-firms/sources.md)
records the verified-scope product guides and ATBD/peer-reviewed algorithm
sources. M06 is Giglio, Schroeder and Justice's 2016 Collection 6 paper.
V12 is Schroeder et al.'s 2014 VIIRS 375 m heritage paper.
Product guides, collection compatibility and archive fields have
different evidentiary scope. Current Track B work relies on the accepted
local register and the mathematical derivation. Manuscript-reported
accuracy, regional conversion factors, operator coefficients and GEE
catalog mappings were not adopted. The Wooster et al. power/energy paper,
Ichoku and Kaufman FRP research, the candidate MODIS/VIIRS comparison and
operator literature remain in the previously recorded original-source
verification queue. External source checks were deferred for offline work.
