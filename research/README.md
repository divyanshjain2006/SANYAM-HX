# SANYAM-HX research blueprint

RES-DOC-01-F1 documents the research program at base `03b1a0ff9a4fc1a126692c5f9b3d6400008a2867` (tree `b639b2f1c178d77502392786b48d987090bce404`). The [38-requirement crosswalk](research_notes/requirements-crosswalk.md) maps the approved requirements inventory to existing evidence and remaining gates. The [decision register](../docs/decisions/scientific_decision_register.md) controls owner dispositions. The SKH and HX references are historical inputs with the claim-level qualifications in the [source audit](research_notes/research_audit.md).

## Research question and scope

How can two sensors with different spatial support, observation times, detection limits and retrieval procedures provide reproducible evidence about sampled active-fire activity? The first objective is to preserve each observation and quantify its cross-sensor candidate relationships. The second is to test whether qualified footprints, acquisition support and masks make those relationships more interpretable. The third is to evaluate conditional measurement comparisons and coverage-aware summaries on a common grid. The second and third objectives require qualification, implementation review and independent evaluation.

| Term | Meaning in this blueprint |
| --- | --- |
| Hotspot / detection | A sensor-product report about a sampled pixel or measurement support. The reported point is a location representative. Counts refer to records in the stated sample. |
| Footprint / support | The area sampled by a measurement under a declared geometry model. Detection and radiometric retrieval can have different support. Burned area requires its own measurements and method. |
| Candidate edge | A cross-instrument pair that satisfies a named method and configuration. Several edges may share either endpoint. A physical fire event is a separate inference target. |
| Observation opportunity | The evidence-backed state of a named overpass and target support. Unknown coverage and qualified non-detection both carry limits on interpretation. |
| Native confidence and QA | Product-specific diagnostics for the detection and processing conditions. A calibrated pair probability needs a defined hypothesis and separate validation. |
| BT, FRP and FRE | Band-specific brightness temperature in K, fire radiative power in MW, and time-integrated radiative energy in MJ. Sampled power requires a temporal model to infer energy. |

The planned workflows share one science engine under SD-009. Responders need a time-stamped monitoring view with product, latency and coverage context. Firefighters need inspectable locations, ambiguity and a clear map legend for situational awareness. Land managers need comparable strata, sampling denominators and historical summaries with missingness visible. Researchers need explicit method settings, evidence exports, reproducible comparisons and access to uncertain and excluded records. Operational views are supplementary to official incident, evacuation and professional assessments. The experimental reference settings carry no operational validation. [User requirements](../docs/requirements/user_requirements.md)

## Observation-to-output flow

| Stage | Capability at the base and next gate |
| --- | --- |
| 1. Discover and qualify sources | **DOCUMENTED** candidate products and capabilities. The pilot protocol separates stream/date eligibility, response completeness and scientific coverage. The acquisition code at `980dcb7` implements a bounded synthetic TLS path. Production activation and genuine sample admission remain blocked. [Product qualification](research_notes/task-011a-firms/qualification.md) · [DATA-02 transport](../docs/architecture/data02-https-transport.md) |
| 2. Preserve and normalize | **ACCEPTED** common observation schema v0.1.0 and immutable raw asset → source locator → observation identity. Preserve provider record ID where present, product/platform/collection/build/mode, raw checksum, original position and time lexemes, precision, native confidence/QA/measurements and missing reasons. Use separately versioned descriptor, QC and geometry records. Unverified projections stay quarantined. [ADR-0002](../docs/decisions/0002-common-observation-schema.md) · [Schema](../contracts/schemas/common_observation_0.1.0.schema.json) · [Source mappings](../docs/architecture/observation-source-mappings.md) |
| 3. Prepare and run the offline method | **IMPLEMENTED** at `24fe18d` with accepted ALG-01 corrections inherited by the base. The independent Python core admits a `ScientificBundle`, checks an applicable configuration and prepares the method-scoped input fingerprint. `run_baseline` emits the complete eligible graph and one disposition per admitted observation, with excluded and ambiguous outcomes retained. Geometry-first ALG-02 remains **PROPOSED**. [Scientific core entry points](../backend/scientific_core/matching/baseline/__init__.py) · [Method](mathematical_models/alg01-harmonization.md) · [Canonical handoff](../docs/algorithm/alg01-f-handoff.md) |
| 4. Publish and read back | **IMPLEMENTED** in `b3aa9c4` (BE-01) and `19a3911` (INT-01, merged in [PR #15](https://github.com/divyanshjain2006/SANYAM-HX/pull/15)). The trusted local synthetic composition pins inputs and QC, invokes the worker and publishes canonical records and checked artifacts atomically. The v1 API advertises capabilities, validates settings and exposes run state, candidate edges, dispositions, evidence and export metadata. The ordinary launcher does not install this numerical binding. `ALG01_COMPUTED`, `FIXTURE_SIMULATION` and missing execution origin have different evidence semantics. [BE-01 decision](../docs/decisions/0005-be01-durable-execution.md) · [INT-01 decision](../docs/decisions/int01-synthetic-binding.md) · [OpenAPI](../contracts/api/v1/openapi.json) |
| 5. Explore and export | **IMPLEMENTED** synthetic application views in `6a4325f`. The React client uses v1, renders observations and evidence and presents applicability and error states. UI rendering consumes scientific results from the shared contract. A computed-origin badge requires the INT-01 contract conditions and separate client integration review. Opportunity, native footprint, FRP and grid views remain gated. [UX-02 evidence](../evidence/test_reports/task-ux-02-scientific-application.md) · [Explorer](../frontend/src/pages/ExplorerPage.jsx) · [Research Studio](../frontend/src/pages/ResearchStudioPage.jsx) |
| 6. Evaluate and extend | **PROPOSED** per-overpass opportunity, support-qualified FRP differences and per-sensor equal-area summaries. Export recipes, evidence and exclusions with each research run. Promotion requires independent checks and an owner disposition on the exact scope. [Verification plan](research_notes/verification-plan.md) |

The evidence scope matters at each boundary. A successful network receipt establishes delivery of bytes. Sample qualification establishes how those bytes may be interpreted. A completed synthetic run establishes a checked publication on fixtures. Scientific validation requires separately registered data, independent references and reported limits.

## Proposed handoffs and gates

| Destination | Proposed work and dependency |
| --- | --- |
| `contracts/`, `docs/decisions/` | Review versioned native reader profiles and manifest provenance for matched geolocation, pixel timing, geometry quality, mask/QA and shared retrieval IDs. Decide which data belong in existing sidecars and which require compatible schema evolution. Specify typed opportunity, calibrated uncertainty, grid support/coverage and per-quantity applicability before exposing them in v1. Existing footprint parameter shapes alone do not advertise an executable method. |
| `backend/` | DATA-03-A-F1 remains an exact frozen source candidate. DATA-03-A-R2 approved that source for a separate controlled commit decision and verified offline integration. Installed Linux qualification remains blocked and production acquisition is unauthorized. DATA-04/05 would qualify standard native readers. INT-02 would admit only reproducible reviewed revisions, with immutable checksums and exclusion manifests. ALG-02 code and publication wait on approved design and qualification gates. |
| `frontend/` | UX-03 may consume the trusted synthetic computed origin after separate review. Future views require agreed semantics for uncertainty, support, coverage and unavailable values, including accessible text equivalents and explicit source latency. |
| `experiments/`, `validation/`, `datasets/`, `evidence/`, `results/` | Register each experiment and its predeclared comparators, eligibility and acceptance gates before opening the held-out results. Preserve authorized immutable data under the approved retention policy and write structured verification evidence to the declared locations. |
| `deployment/` | Complete independent installed Linux qualification for the DATA-03 production authority and restricted runtime. Installed-system test prerequisites remain blocked. Production activation, credential use and acquisition require a separate authorization decision. |

[Requirements crosswalk](research_notes/requirements-crosswalk.md) records all P2 and P3 items. Experimental forward operators, adaptive or learned association, calibrated probabilities and the two research laboratories depend on prior reproducible baselines and data gates. Physical event inference and FRE are deferred under SD-008.

The future comparison laboratory (RES-002) needs baseline, footprint and
a justified published comparator on the same frozen input manifest,
eligibility and reference population. A changed manifest prevents a
like-for-like label. Report gained and lost edges, exclusions, paired
failures and abstentions alongside task metrics and resource use. For the
sensitivity laboratory (RES-003), preserve a versioned run or recorded
failure per matrix cell, fixed controls and the metric for each module.
Evaluate remapping ablations using conservation and coverage metrics.

Responder notifications remain a proposed opt-in workflow. Record source,
acquisition and availability times, age and coverage, and use stable
identities for repeated delivery. Review access, log and export redaction,
and retention for private areas of interest, preferences and delivery
destinations before enabling notifications. Record the scope and test the
controls with artificial values. [USR-001](../docs/requirements/user_requirements.md#usr-001)
· [SEC-001](../docs/requirements/software_requirements.md#sec-001)

## Proposed experiment sequence

This schedule is dependency-based. Task labels are planning identifiers. Registration and approval precede execution.

| Order | Work and review gate |
| --- | --- |
| 1 | Freeze and independently review this documentation. Resolve evidence traceability and terminology at the recorded base. |
| 2 | ALG-02-PREP specifies analytical fixtures, geometry policy candidates, oracle tolerances and conservative search bounds. In parallel planning only, define native reader qualification. Any production pilot depends on installed Linux qualification, a separate owner decision, and exact verified standard-stream eligibility. |
| 3 | Under separately authorized studies, qualify DATA-04/05 platform/build samples and any bounded standard FIRMS point samples. Register distinct candidate and reference inputs. INT-02 admission requires reviewed eligibility and reconstructed raw-to-row lineage. |
| 4 | Evaluate ALG-02 against analytical and independent geometry checks, then against the registered genuine-data cohort with explicit abstention. Report the ALG-01 comparator on the same eligible scope as well as full-cohort availability. |
| 5 | After support and opportunity qualification, evaluate FRP comparability, uncertainty, coverage and grid sensitivity. Review the scope and residuals before deciding on further operators, calibration or historical applications. |

## Manuscript outline

1. Problem and observation units, with intended uses and limits.
2. Provider products, collection/version eligibility, study windows, reference selection and immutable provenance.
3. Accepted ALG-01 baseline, proposed alternatives, opportunity design and support-aware measurement and grid methods.
4. Preregistered validation, synthetic oracle, independent GIS checks, genuine-data sampling, holdouts, performance and uncertainty.
5. Results by evidence class, with denominators, exclusions, attrition, numerical residuals and uncertainty. Leave unevaluated cells explicitly pending.
6. Discussion of sensitivity, biases, coverage, transfer limits and interpretability. Include the decision and deferred-work history.
7. Reproduction appendix with versions, configuration, provenance, code entry points and authorized artifact access.
