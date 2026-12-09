# Task 011A FIRMS scientific qualification acceptance

## Owner acceptance

The project owner accepted Task 011A on **2026-12-09** within its documented scientific scope. Acceptance covers the product and field documentation and the proposed bounded historical sample protocol. Live NASA requests require offline verification of the acquisition implementation and separate explicit owner authorization. No live request, sample qualification or numerical scientific validation was performed for this acceptance.

### Reviewed revision

| Item | Verified value |
|---|---|
| Workspace | `/Users/salonij/Documents/GitHub/SANYAM-HX-Research` |
| Branch | `research/task-011a-firms-qualification` |
| Controlled research commit | `1bc4c5d540d11433294254a636b17a92920433b4` |
| Direct parent and approved foundation | `a0354426f55c5e0964176fd4103edc5953df43b3` |
| Commit subject | `docs: qualify FIRMS products and bound historical sample acquisition` |

The branch, committed revision and clean worktree and index were verified before adding this record. The controlled commit adds exactly the five files listed below. It includes no production or authoritative contract changes. Their original review status text is preserved as part of the reviewed artifact. This record documents subsequent owner acceptance.

## Original scientific qualification scope

Task 011A assessed NASA FIRMS historical Standard Processing active-fire detection exports, source-specific field semantics, immutable provenance and compatibility with common observation schema v0.1.0 and identity recipe v1 for a detection-only pilot. Product identification and documentary eligibility were established for the stated pilot scope. Each stream and actual response still needs sample-level verification. [Qualification report](../../research/research_notes/task-011a-firms/qualification.md) · [NASA source register](../../research/research_notes/task-011a-firms/sources.md) · [Decision record](../../docs/decisions/task-011a-firms-qualification.md)

| Platform | Native scientific product | FIRMS standard stream |
|---|---|---|
| Terra | MOD14 V061 | `MODIS_SP` |
| Aqua | MYD14 V061 | `MODIS_SP` |
| Suomi NPP | VNP14IMG V002 | `VIIRS_SNPP_SP` |
| NOAA-20 | VJ114IMG V002 | `VIIRS_NOAA20_SP` |
| NOAA-21 | VJ214IMG V002 | `VIIRS_NOAA21_SP`, conditional for the pilot |

## Independent review and resolutions

Task 011AR raised four findings. Task 011AF corrected them and Task 011AR2 independently marked all four **RESOLVED**, approving the five-file candidate for controlled commit and hosted verification.

| Finding | Severity | Accepted resolution |
|---|---|---|
| 1. Partial-acquisition accounting | High | Record dispositions and reasons for every planned request, expected platform, requested UTC date and sample row. Account for Terra and Aqua separately inside the combined response. Draw separate conclusions about request execution, response-set scope, row eligibility and observation opportunity. Keep usable rows from a partial acquisition with its exclusions and limitations. A validated header-only CSV establishes zero returned detection rows. |
| 2. Credential and response-body protection | Medium | Use exact sequential HTTPS routes, verify the TLS certificate and hostname, enforce the total deadline and streaming byte caps, and require identity content encoding. Hash complete, unchanged and credential-free body bytes after transfer framing is removed and before decoding or parsing. Retain a safe complete body even if some rows are quarantined. Keep incomplete, oversized or credential-bearing bodies out of ordinary raw evidence. Retain only allowlisted receipt metadata and coded diagnostics. Authentication, quota or suspected credential exposure stops the batch and gives remaining slots explicit unattempted reasons. |
| 3. Native VIIRS names | Medium | The VIIRS Collection 2 Active Fire 375 m User Guide v1.2, section 5, Example 1, documents `fire_mask` as a reader name. Exact mask and algorithm QA dataset paths, including platform applicability, require native-file inspection. The algorithm QA label is descriptive. |
| 4. MODIS monthly FRP and Type | Medium | The MODIS Collection 6 and 6.1 Fire User Guide v1.0, section 5.5.2, documents `dn` beginning in v02 and improved hotspot typing in v03 for MCD14ML. MODIS validation uses MODIS evidence. The shared M13 retrieval and the Collection 2 VIIRS monthly v01/v02 Type defect and v03 correction have their documented VIIRS scope. Applicability of monthly-release behavior to a FIRMS CSV export requires release-specific or sample-specific evidence. |

The final independent review checked 102 field dictionary entries, 140 schema-target references, 43 source IDs, 62 local links and two retained research-reference checksums. It reproduced six illustrative acquisition scenarios and three additional scope-boundary cases and checked a mid-batch quota stop and CSV logical-record counting. The approved locked local verification passed 178 Python tests, Ruff, formal OpenAPI validation and 28 JavaScript vectors (21 identity and seven categorical order). The before-and-after review hashes matched. [Field dictionary](../../research/research_notes/task-011a-firms/field-dictionary.csv) · [Manifest and scenarios](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md#acquisition-manifest-outcomes)

### SHA-256 of the five independently reviewed files

The hashes below match the controlled revision's bytes and the final independent review.

| Path from repository root | SHA-256 |
|---|---|
| `docs/decisions/task-011a-firms-qualification.md` | `25d240c699c391321808bf56a498a7d8500d0152428842a388b9de14ff3884ec` |
| `experiments/regional_studies/task-011a-firms-historical-acquisition.md` | `fcc49d65f76e44c9ccd415f9b61dfca93c76afbc143b69fce32681799438ac0c` |
| `research/research_notes/task-011a-firms/field-dictionary.csv` | `970f48f896d747e5c71e5d53fa6517a8511751b438597cdf1fdd071da9e3c0c7` |
| `research/research_notes/task-011a-firms/qualification.md` | `cbe11076e695f70b2589c9b906281e375b4bdfef823461fcdb8700d67c2dd286` |
| `research/research_notes/task-011a-firms/sources.md` | `8b754974d11dbb99a448749f12d3f62ded5758cf2a4fcc34fff61a11591836e4` |

## Hosted verification

The GitHub Actions job completed successfully, and its checkout and verification logs identify the controlled revision. This evidence covers the five-file research commit. [Hosted run 48312086652, job 148331618237](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48312086652/job/148331618237)

| Check | Hosted result |
|---|---|
| Verified revision | `1bc4c5d540d11433294254a636b17a92920433b4` |
| Python tests | 178 passed in 12.06 seconds |
| Branch-enabled coverage | 91% scientific production code and 84% verification code |
| Repository policy | 261 committed paths audited, zero violations |
| JavaScript | 21 identity vectors and seven categorical-order vectors passed |
| Container | Hosted Linux amd64, non-root `verifier`, Docker network `none`, pull policy `never`, read-only root and no host mounts |
| Verification image | `sha256:7a00034b416476686b698ad776222b91d6de777dbae85d28c8a2f872cfd4e020` |

## Conditions and scientific limits

- **Merge.** Review the acceptance-record delta and confirm the required pull-request and hosted checks on the final candidate before an explicitly owner-authorized merge. The hosted result above applies to the controlled research commit. Reconcile `PLANS.md` in a later documentation action after the parallel backend roadmap updates are integrated, preserving both streams of work.
- **NOAA-21.** Native V002 catalog coverage begins 2023-02-10, FIRMS Archive Download lists 2023-03-01, and the VIIRS active-fire description lists 2024-01-17. The June 2025 tutorial example lists 2024-01-17 for NRT and omits the standard stream. The Area and availability API documentation lists `VIIRS_NOAA21_SP`. NOAA-21 remains conditional on the exact standard stream's reported bounds spanning all five pilot dates. Bounds establish request eligibility only. Daily delivery and observation opportunity remain unverified. The dynamic missing-data table could not be retrieved in the prior review, and the protocol budgets no additional request for it. [NOAA-21 source evidence](../../research/research_notes/task-011a-firms/sources.md)
- **Sample qualification.** Independently inspect actual bytes and verify the exact source ID, platform, collection, mode and available build lineage, CSV header and dialect, encoding, units, missing-value semantics and scientific field ranges. Record explicit unknowns. Preserve credential-free raw bytes and SHA-256, sanitized retrieval metadata, the separate source product and asset identities, and the logical record locator. Reconcile accepted, quarantined and excluded rows and give failures and unattempted requests explicit reasons. Review sample suitability before any promotion into ingestion or scientific comparison. [Sample acceptance criteria](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md#ingestion-acceptance-criteria-for-later-implementation)
- **Native-file verification.** Inspect actual collection- and platform-specific files before treating mask or algorithm QA dataset paths, value and fill rules, scan geometry, exact acquisition support, or shared VIIRS M/I-band FRP retrieval lineage as verified. Qualify native and CSV representations separately and establish monthly correction linkage with specific release or sample evidence. [Native field evidence](../../research/research_notes/task-011a-firms/field-dictionary.csv)
- **Interpretation.** Preserve numeric MODIS and categorical VIIRS source confidence. Neither provides a calibrated probability by default. Retain UTC minute precision, sensor-specific brightness temperatures, native FRP and explicit missing-value reasons. Minute labels cannot establish exact seconds, and scan and track dimensions cannot establish exact footprint orientation or corners. FRP comparability and FRP-to-energy interpretation require separate evidence. Detection counts, absence of detections and proximity associations cannot establish physical fire counts, burned area, absence of fire or shared physical fire identity. Independent numerical validation and real-world accuracy remain outside this acceptance. [Scientific qualifications](../../research/research_notes/task-011a-firms/qualification.md)

## Exact bounded acquisition proposal

The proposed `FIRMS-JAN2024-PILOT` covers the OGC:CRS84 box `73,26,78,30` in west, south, east, north order for **2024-01-01 through 2024-01-05 inclusive UTC**. The sole host is `firms.modaps.eosdis.nasa.gov` on HTTPS port 443. An owner authorization after offline implementation verification would allow up to five sequential GETs, one attempt per route, in the order shown. All routes below use a placeholder.

| Order | Route | Maximum response |
|---|---|---|
| 1 | `/api/data_availability/csv/{MAP_KEY}/ALL` | 64 KiB and 100 logical data rows |
| 2 | `/api/area/csv/{MAP_KEY}/MODIS_SP/73,26,78,30/5/2024-01-01` | 2 MiB and 10,000 logical data rows |
| 3 | `/api/area/csv/{MAP_KEY}/VIIRS_SNPP_SP/73,26,78,30/5/2024-01-01` | 2 MiB and 10,000 logical data rows |
| 4 | `/api/area/csv/{MAP_KEY}/VIIRS_NOAA20_SP/73,26,78,30/5/2024-01-01` | 2 MiB and 10,000 logical data rows |
| 5 | `/api/area/csv/{MAP_KEY}/VIIRS_NOAA21_SP/73,26,78,30/5/2024-01-01` | 2 MiB and 10,000 logical data rows, conditional |

Validate the availability response first and stop if it is unusable. Each Area request requires one unambiguous pair of valid bounds for its exact SP identifier spanning the full pilot window. Enforce a 30-second total deadline per request, including connection, TLS, headers and complete body retrieval. Verify the TLS hostname and certificate. Allow zero redirects, zero retries and zero substitutions. Send `Accept-Encoding: identity`, reject unexpected content encoding and enforce the ceilings while streaming. The aggregate cap is 8 MiB plus 64 KiB (8,454,144 bytes) and 40,100 logical data rows. FIRMS weighted transactions are counted separately from the HTTP attempt limit.

Count logical CSV records in provider order under the reviewed dialect. Exclude the recognized header and include reliably framed rows later quarantined or excluded. Record allowed skipped blanks separately. An unparseable remainder yields a failed response and only a diagnostic prefix count. A verified header-only response is a valid zero-row response. Preserve and hash complete, unchanged, credential-free response bytes before transformation, with HTTP transfer framing excluded. Keep credentials, key-bearing paths, secret headers, cookies and unsanitized exceptions out of all retained evidence. Stop on authentication or quota failure or suspected credential exposure and record unattempted reasons.

Record request execution, acquisition scope and per-platform, per-date and per-row outcomes separately. A complete response set provides no finding of complete scientific coverage. Preserve any usable partial results with their scope and exclusions. Additional calls, dates, regions, products, processing modes, archive requests, native-file requests or month-scale expansion fall outside this proposal. [Full bounded protocol and receipt allowlist](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md#proposed-bounded-authorization-for-task-011b)
