# Proposed FIRMS detection-only qualification decision

**Decision ID** `TASK-011A-FIRMS` · **Status** PROPOSED for owner review · **Date** 2026-12-09

**Question**

Which FIRMS representations should enter the first historical sample evaluation, and how should existing contracts express missing upstream version and support evidence?

**Proposed approach**

Use Standard Processing Area CSV with a per-stream availability gate and a per-payload qualification gate. Account for each expected platform, each requested date and each row, including separate Terra and Aqua entries for the mixed MODIS response. Treat NOAA-21 January 1–5 as conditional pending the exact standard stream dates. Report request execution and acquisition scope separately, with explicit dispositions and reasons. Retain usable partial samples with their limited scope. The existence of a complete response set does not establish daily coverage or observation opportunity.

Use detection-only descriptors with reported centers and minute UTC labels. Preserve raw tokens, actual mode, observed version evidence, exact byte digests and provenance. Hash the unchanged, complete identity-encoded body before interpretation, and retain only credential-free source material. Store sanitized receipts, distribution and supersession claims as separate manifest evidence using the current schemas. Keep unproven retrieval lineage and orientations absent. [Protocol outcomes](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md#acquisition-manifest-outcomes)

**Alternatives and trade-offs**

FIRMS Archive Download can provide a historical distribution through a different authorized workflow with separate header/revision qualification. Qualified monthly sources can expose more science fields and larger geographical scope. Native Level-2 swaths can support later mask and geometry research and require different formats, matched geolocation and more storage and verification. A sample restricted to documented standard CSV minimizes these dependencies and leaves opportunity and native FRP support unresolved.

**Supporting evidence and assumptions**

This proposal assumes the exact study box and UTC dates from the owner brief. NASA publishes combined MODIS and separate VIIRS selectors, different NOAA-21 start dates across interfaces, and archive replacements plus a VIIRS monthly Type correction. Source-backed IDs remain stable within the approved byte, locator and product recipe. A stable cross-stream provider row ID is unverified. Published acquisition labels, nominal resolutions and file collection codes carry only the scope documented by the provider. [Task 011A evidence and sources](../../research/research_notes/task-011a-firms/qualification.md)

**Validation requirements**

Obtain separate owner approval for the five-request maximum after focused independent acceptance. Verify the availability and response gates, credential redaction, logical row reconciliation and complete-versus-partial manifest outcomes. Confirm actual standard mode, profile and independently inspect the samples, and validate approved contract and identity behavior before considering any decoder. Native mask and QA paths, shared VIIRS retrieval support, monthly-release inheritance and physical comparability each require separate evidence in their stated scope. [Bounded proposal and acceptance criteria](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md)

**Possible contract changes for later review**

Evaluate whether an external receipt/lineage manifest is sufficient for package members and FIRMS export context, including row version, source selection, asset snapshots and inferred supersession scope. Consider typed revision or receipt lineage and a more expressive acquisition-support or geometry-capability model only after collecting examples that the existing provenance and `GeometryRecord` cannot express. Revisit explicit shared FRP retrieval provenance if matched I/M-band samples expose the relationship. Any proposed migration and identity implications require owner review. A changed or corrected product record cannot be patched into published v0.1.0 bytes.

**Limitation**

The documentary assessment concerns the named sources and collections as reviewed on the access date. Sample behavior, operational readiness and scientific validation remain outside this decision's evidence.
