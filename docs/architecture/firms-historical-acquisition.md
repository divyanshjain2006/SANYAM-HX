# Bounded FIRMS historical acquisition

Task 011B1-A implements the acquisition and byte-preservation stages of the January 2024 pilot with artificial responses. The owner accepted the pilot protocol for documentation purposes. Independent mechanism review, separately authorized live execution and sample qualification remain distinct gates. [Accepted protocol](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md) · [Owner acceptance](../../evidence/test_reports/task-011a-firms-acceptance.md)

## Offline invocation

From the repository root with the scientific package registered in the locked virtual environment:

```sh
.venv/bin/python -B -m scientific_core.acquisition
.venv/bin/python -B -m scientific_core.acquisition --simulate --source-revision "$(git rev-parse HEAD)"
```

The first command prints the approved region, UTC dates, route templates, source identifiers, budgets and live authorization status. The second generates artificial CSV bodies and prints a synthetic manifest. Its temporary raw files are removed afterward, so their locators describe the demonstration receipt rather than a persistent evidence collection. For a test that needs to inspect retained bytes, pass an existing private directory to `SyntheticAssetStore` and call `run_pilot` with an injected `SyntheticTransport`, credential provider and explicit `Execution.SYNTHETIC`. The caller can record the source revision. It is unknown when omitted.

## Scope and authorization

`scope.py` defines the complete authorization comparison. The runner uses the fixed canonical scope after validation and gates before validating storage, calling a credential provider or dispatching. It rejects live execution even for the exact approved scope. The synthetic transport is single-use and accepts only the enumerated request objects in increasing slot order. The runner visits each slot once and records skipped slots. There is no executable request URL or HTTP adapter in this package.

The pilot uses only `firms.modaps.eosdis.nasa.gov` on HTTPS port 443, the CRS84 box `73,26,78,30` and 2024-01-01 through 2024-01-05 inclusive UTC. A validated availability response comes first. Its exact SP IDs and ordered date bounds determine eligibility for the four Area routes. An omitted stream is unavailable for the attempt. Duplicate, reversed or invalid bounds leave the affected stream unverified. Bounds outside the window result in an explicit skip. NOAA-21 availability is conditional on `VIIRS_NOAA21_SP`. NRT, native and archive availability dates cannot satisfy this gate.

| Budget | Ceiling |
|---|---|
| Metadata | One GET, 65,536 response-body bytes and 100 logical data rows |
| Area | Up to four GETs, each with 2,097,152 response-body bytes and 10,000 logical data rows |
| Batch | Five sequential attempts, 8,454,144 admitted response-body bytes and 40,100 logical data rows |
| Per request | 30 seconds total including establishment, headers, the response body and verified EOF |
| Follow-up behavior | Zero redirects, retries or substitutions |

FIRMS weighted transaction accounting is separate. The simulator reports it as unknown. No key-status, missing-data, archive or substitute route is available.

## Transport and credentials

`transport.py` passes the same absolute monotonic deadline to the exchange and every bounded body read. It checks that deadline before dispatch, after exchange and around each read, including the EOF probe. A reader returns empty bytes only at verified end of body and signals incomplete framing separately. It returns transfer-decoded body bytes without removing or changing content encoding. Identity encoding is required. The receiver accepts the exact byte limit only after verified EOF and reads at most one detection byte past a binding cap from a conforming reader. That byte is received and rejected. The receiver skips a declared oversized body and stops reading on overflow. Receipt accounting distinguishes received, admitted and rejected bytes. Only safely retained complete payloads contribute to the admitted total.

Synthetic timing checks detect a callback that returns late. They cannot interrupt a blocked callback. A live adapter would have to enforce the same total deadline across DNS resolution, connection establishment, TLS hostname and certificate verification, headers and slow or interrupted body streams. A socket per-read timeout and default blocking DNS alone do not supply that guarantee. Task 011B1-B would require a separately reviewed, deadline-enforcing adapter and an owner authorization bound to this exact scope. The adapter would also have to disable environment proxies, automatic authentication, redirects, retries and automatic response decompression, and send GET with `Accept-Encoding: identity`.

The injected provider accepts only visibly artificial byte tokens. Dry-run and simulation have no environment credential lookup. Trusted test callbacks receive the artificial token and implement the simulated exchange. They are in-process test code, outside the mechanism's network guarantees. Credentials, raw response objects and admitted payload data have redacted representations. Receipts have an explicit allowlist of fixed request fields, UTC and elapsed timings, HTTP status, recognized media/charset and encoding labels, declared length, parsed dates and retry delay, safe counts, disposition and retained hash/locator. They omit free-form headers, cookies, locations, expanded URLs and exception text. Key reflections and detectable credential markers stop the batch and are excluded from raw storage. These checks do not establish detection of arbitrary unknown credentials or of every transformed representation.

A recognized refusal status takes precedence over malformed, non-identity, or oversized response metadata and skips the body. The primary reason remains authentication failure, quota failure, or ambiguous refusal. The receipt carries a coded secondary diagnostic when available. Detected credential exposure takes priority for evidence exclusion and stops the batch. If a known refusal also applies, its code is retained as the diagnostic and the response metadata values are cleared. Redirects are never followed and their bodies are skipped.

Cookie and authorization headers are discarded case-insensitively, including repeated cookie headers. The receiver checks nonempty literal cookie and Basic or Bearer values of any length for exact, case-sensitive reflection in other wire-header values and collected body bytes. Arbitrary short strings do not become credential candidates without a declaration or an existing credential marker. A declared value may coincide with ordinary data. Exact reflection is treated as suspected exposure because publishing those bytes could disclose the credential. A supported declaration with no reflection leaves a clean body eligible for validation.

All normalized response fields share one containment boundary before raw or receipt publication. The pending fields include HTTP status, media type, charset, content-encoding classification, declared length, normalized Date and Last-Modified, and both Retry-After forms. Every field in that structure is checked as a string or integer scalar, with absent values skipped. The check runs after parsing even if a parser aborts partway through. The receiver snapshots the checked fields and withholds the entire response-derived group on exposure. New fields in that group are screened automatically, and unsupported value types fail closed. The manifest serializes only the checked snapshot and the explicit set of locally generated counters, flags and diagnostic codes. Those codes, schema keys, request scope, clocks, and derived content identities are independent of the declared credential text. Coincidental matches there do not trigger another scan of the failure receipt.

Unreadable or unsupported credential declarations and an excess of 100 distinct candidates fail closed as `CREDENTIAL_EXPOSURE`. Explicit cookie assignments and Basic or Bearer authorization markers in inspected text also trigger exclusion. The receiver checks across chunk boundaries before hashing or publication. It writes no redacted copy of an affected body.

## CSV, raw evidence and manifest

`csv_profiles.py` uses provisional `FIRMS_SYNTHETIC_CSV_V1`. The availability header is `data_id,min_date,max_date`, based on the documentation example. The artificial Area header is `latitude,longitude,acq_date,satellite,version`. Both rely on sample evidence before use with real responses. The profile uses UTF-8 or explicitly declared ASCII, comma delimiters, CSV quoting and no ignored blank data records. It excludes the header from counts. Embedded quoted line breaks form one logical record. Wrong-width or blank records with reliable boundaries are counted and quarantined. Unreliable framing reports only a countable prefix. A record beyond a cap is diagnostic evidence and is excluded from the row budget. Row ordinals are one-based from the first data record.

The complete, byte-capped body is the upper bound on decoded field characters. When Python's process-wide CSV limit is lower, the parser temporarily raises it to the admitted body length and restores the previous value on success or failure. A lock serializes this package's CSV readers. Unrelated CSV code in the same process can still observe the temporary setting. Row assessment treats an unrecognized long token as unresolved and preserves the original asset when the record is reliably framed.

An unchanged, complete body is hashed with the existing scientific identity v1 `asset_id` before decoding or parsing. The store checks that digest and publishes a fully written, synced, read-only file by exclusive atomic link in a private POSIX directory. It checks repeated identities against existing bytes and rejects conflicts, unsafe paths and symlinks. A write failure before publication removes temporary bytes. A post-publication sync error can leave a complete file without a successful receipt. Consumers rely on receipts for admission. Header-only CSV and complete credential-free CSV with quarantined or excluded rows can be retained. Malformed, incomplete, oversized and credential-bearing payloads receive diagnostic receipts without an admitted asset. The synthetic manifest locators are awaiting scientific row qualification. They do not mint source-record, product or observation identities.

`runner.py` and `manifest.py` record receipts for all five planned slots, distinct Terra and Aqua platform entries, all five requested UTC dates per platform, and partition each structurally valid retained Area payload into accepted, quarantined and excluded synthetic rows. Attributable date counts stay unknown where identities or dates are insufficient. Synthetic accepted rows exercise the scope rules only. Auth, quota, ambiguous refusal and suspected credential exposure stop the batch immediately and assign every remaining slot a reason. Unusable metadata also stops the batch. An ordinary Area transport, framing, content, format or storage failure leaves later eligible slots available. Status and body signal matching is conservative and provisional. The accepted documentation leaves the provider's exact failure mappings unverified.

| Manifest axis | Outcomes |
|---|---|
| Request execution | `COMPLETE_REQUEST_EXECUTION` when eligibility is resolved and every eligible Area request succeeds, with at least one success. `INCOMPLETE_REQUEST_EXECUTION` when some Area response succeeds and those conditions are unmet. `FAILED_REQUEST_EXECUTION` when none succeeds. |
| Response-set scope | `COMPLETE_RESPONSE_SET` when the full planned set is returned with required platform accounting and no dated gap or coverage conflict. `PARTIAL_ACQUISITION` when a structurally valid Area response exists and scope is incomplete. `FAILED_ACQUISITION` when no structurally valid, credential-free Area response exists. |
| Daily coverage | `UNVERIFIED_COVERAGE` by default. A dated applicable notice can establish `KNOWN_MISSING_DAY`. A competing applicable notice or an accepted synthetic row for the same standard stream, platform and date can establish `COVERAGE_EVIDENCE_CONFLICT`. Excluded or quarantined rows still appear in row accounting. |

Usable rows and their receipts survive partial acquisitions. A validated empty CSV counts as zero returned detections. Request success and response-set completeness cannot establish observation opportunity, full scientific coverage or absence of fire.

## Remaining verification

Live transport enforcement and provider error behavior require independent confirmation. Actual samples must establish the header, dialect, encoding, units, field validity, exact stream, platform, collection and mode, processing lineage and fill semantics. The mechanism keeps original tokens in immutable bytes and leaves scientific qualification pending Task 011B2. It performs no numerical scientific validation. Native-file, FRP and observation-opportunity gates stay within the accepted research scope. Reconcile `PLANS.md` later with the parallel backend roadmap. [Scientific qualification](../../research/research_notes/task-011a-firms/qualification.md)
