# Task 011B1-F offline acquisition corrections

**Status** Corrected locally. Task 011B1-R2 independent review and hosted verification remain pending.

## Baseline and evidence

Workspace `/Users/salonij/Documents/GitHub/SANYAM-HX-Research` was on `research/task-011b1-acquisition-mechanism` at approved revision `9ea314d1a1e0b2a39ae9d6fb72a45f96a261da20`. This was also the merge base with `origin/main` at `1dbd400d108d2a466801cbd27a11e329873239ad`. The 11 unstaged files matched the Task 011B1-R hashes. The actual Git index SHA-256 before and after the correction was `6b3b7ae38964f509425ab2195b1f00e7be3a11cda1ac77092aad0c9aecd1b60c`.

The original independent probe script was recovered at `/private/tmp/sanyam-011b1-r.iDBhzS/probes.py`. Lines 289–307 reproduced all four findings on the unchanged mechanism. Lines 305–307 and the original review identified P2-02. The same unmodified script was rerun after the corrections. Captured output for both runs is in `/private/tmp/sanyam-011b1-f.ZlGv20/before.txt` and `/private/tmp/sanyam-011b1-f.ZlGv20/after.txt`. All response content and credentials used in these exercises were artificial. [Accepted Task 011A protocol](../../experiments/regional_studies/task-011a-firms-historical-acquisition.md) · [Acquisition architecture](../../docs/architecture/firms-historical-acquisition.md)

## Findings and regressions

### P1-01 · High · A malformed header overrides an authentication or quota stop

Original location `transport.py:272–281`. The probe returned HTTP 401 or 429 in slot 3 with an `X-Malformed` value containing the isolated surrogate U+DCFF. Encoding the header could raise outside the handler for typed response failures. Both refusals became `TRANSPORT_FAILURE`, and slots 4 and 5 dispatched.

The receiver now classifies status before header validation and preserves the recognized stop when metadata validation fails. The same probe returned `AUTHENTICATION_FAILURE` or `QUOTA_FAILURE`, with a sanitized `MALFORMED_RESPONSE` diagnostic. Slots 4 and 5 were unattempted with the corresponding stop reason. If credential material is detected alongside a known refusal, the primary reason becomes `CREDENTIAL_EXPOSURE`, the known refusal stays as the coded diagnostic, and no response metadata values or raw body are retained. The body is skipped when the status already requires stopping. The conservative classification of ambiguous refusals remains in place. Provider-specific status and body mappings still require evidence.

Regressions cover the original input, invalid and repeated length headers, non-identity encoding, partial-content metadata, simultaneous detected exposure, and ordinary malformed headers that preserve later eligible attempts. [Refusal regression](../../backend/tests/integration/test_firms_acquisition.py#L608)

### P1-02 · High · A cookie-bearing CSV is published as ordinary raw evidence

Original location `transport.py:17–21`. The probe returned a valid Area header and `27,77,2024-01-03,N,"Cookie: fixture_session=ARTIFICIAL_REVIEW_COOKIE"`. The marker was distinct from the injected MAP_KEY and outside the original detector. The response succeeded, the row was quarantined, the full body was published, and later slots dispatched.

Explicit cookie assignments in inspected text now trigger `CREDENTIAL_EXPOSURE`. Their body bytes are discarded unchanged before hashing or publication, and slots 4 and 5 are unattempted. Cookie and authorization metadata alone is discarded without disqualifying a clean body. The receiver checks up to 100 distinct simple literal header-derived values of at least eight printable ASCII bytes for reflection in other metadata or collected body bytes. It also checks explicit Basic or Bearer markers and existing key markers. Repeated credential headers are scanned case-insensitively and omitted from evidence. Credential-bearing errors and reflected redirect locations are excluded, and redirects are never followed. These checks cover the supported literal forms and markers. Transformed or unrecognized credential formats remain a limitation.

Regressions cover the original CSV, split reads, case-insensitive and repeated headers, unlabelled literal reflections, 500 response bodies, 302 locations, and unchanged publication of a clean CRLF body with metadata-only credentials. [Credential regression](../../backend/tests/integration/test_firms_acquisition.py#L797)

### P2-01 · Medium · An implicit CSV field limit discards a reliably framed response

Original location `csv_profiles.py:48–58`. The independent probe supplied a quoted version field of 131,073 ASCII characters. The complete 131,141-byte body fit the approved Area cap. Python's default 131,072-character CSV limit threw a parser error, and the body was classified `MALFORMED_RESPONSE` and discarded.

The decoded field ceiling follows from the complete admitted byte count. If needed, the parser temporarily widens the CPython CSV limit to that count, serializes this package's CSV reads, and restores the prior value even after a parser failure. The original probe now reports one `MODE_UNVERIFIED` quarantined row and retains the exact unchanged body and v1 identity. Broken framing, invalid encoding, and cap violations remain failures. Storage failure cannot create a receipt that claims the bytes were preserved. Unrelated CSV code in the same Python process can observe the temporary process-wide limit.

Regressions cover 131,071, 131,072 and 131,073 characters, a large field with an embedded CRLF at the exact Area byte cap, malformed quoting, invalid encoding, one-byte overflow and a storage conflict. The existing logical-record overflow cases remain. [Large-field regression](../../backend/tests/integration/test_firms_acquisition.py#L451)

### P2-02 · Medium · An excluded NRT row contradicts a standard-stream gap

Original location `manifest.py:84–90`. The recovered probe paired a Suomi NPP missing-day notice dated 2024-01-03 with an otherwise valid Area response containing only `27,77,2024-01-03,N,2.0NRT`. The row was correctly excluded as `NON_STANDARD_MODE`. The manifest nevertheless used any attributed dated row to infer `COVERAGE_EVIDENCE_CONFLICT`. The accepted protocol requires conflicting dated evidence applicable to the same platform and stream.

Only an accepted synthetic row for the same stream, platform and UTC date, or a competing applicable notice, can now conflict with a missing-day notice. The recovered input reports `KNOWN_MISSING_DAY` with the excluded row count, locator and original asset preserved. Synthetic accepted rows do not establish real observation opportunity. [Recovered-case regression](../../backend/tests/integration/test_firms_acquisition.py#L374)

## Local verification

The locked environment was CPython 3.12.16, Node.js 24.20.0 and npm 11.19.0. All seven scientific runtime and 31 development versions matched their locks. The scope, authorization boundary, scientific-core identity and offline archive selection were preserved. All eight acquisition modules use standard-library absolute imports and scientific-core relative imports. The existing committed-snapshot archive selection includes all eight modules and their integration test.

```sh
bash backend/scripts/verify.sh
.venv/bin/python -B -m coverage report --include='*/scientific_core/acquisition/*'
.venv/bin/python -B -m scientific_core.acquisition
.venv/bin/python -B -m scientific_core.acquisition --simulate --source-revision "$(git rev-parse HEAD)"
git diff --check HEAD
git diff --cached --check
```

The full suite passed **301 Python tests in 32.33 seconds**, including the 178 original baseline tests, 89 original acquisition tests and 34 new parameterized test cases. Branch-enabled coverage was 96% for acquisition, 93% for the scientific core and 84% for verification code. Ruff lint and formatting, formal OpenAPI validation, Python identity and scientific checks, and all 28 JavaScript identity and categorical-order vectors passed. Repository policy scanned 262 HEAD paths and 262 index paths with zero violations. All 12 unstaged candidate files passed direct policy and whitespace checks.

The unchanged independent script repeated the accepted scenarios, scope boundaries, exact aggregate byte accounting, and deadline and framing probes. The dry run showed five routes with sanitized placeholders and a disabled live path. The synthetic run completed five attempts, admitted 472 bytes, and exercised five artificial Area rows. Scientific coverage and observation opportunity remained unverified.

The macOS `sandbox-exec` probe returned `sandbox_apply: Operation not permitted`. Docker and Podman executables were unavailable. No separate OS-level network denial was established for this local run. Hosted network-isolated Linux verification remains pending.

## Candidate inventory

Five of the original 11 candidate files were modified. This evidence report is the sole new candidate path, bringing the total to 12. Its SHA-256 is recorded separately in the completion report. All candidate files remain unstaged.

| Path | Before SHA-256 | After SHA-256 |
|---|---|---|
| `backend/scientific_core/acquisition/__init__.py` | `4f099362490614c10ecca88e89a6653a4a30c8fffbb6d4b5d719b226a8a9e449` | Same |
| `backend/scientific_core/acquisition/__main__.py` | `864fe3b80833d9cd1df14d701be5eaed10440b638ab7a51b9957e930c26864fb` | Same |
| `backend/scientific_core/acquisition/csv_profiles.py` | `91c7f2dbb3598264111192cfd5656f1e0b5cc2a20369ae75205b7b3f76e4f49b` | `10c5202e505edda303f392498e69eb714d2f9e918557506b8887557016eb10c7` |
| `backend/scientific_core/acquisition/manifest.py` | `cb28a5ec1e3fdef9b7ddda956efcdc73b497a68aff6e118550668340e8e88fb7` | `4cd54b956a4462b244c726f0a1789de1f71045129e394fa0c802e21283d44782` |
| `backend/scientific_core/acquisition/runner.py` | `2bd2661328f2b87059943afeb51a212beb3d011b97280c9616991a475c331eea` | Same |
| `backend/scientific_core/acquisition/scope.py` | `37aa062d8c736af2b42e145f76b675ab829f82fce6ee665398c5318498144827` | Same |
| `backend/scientific_core/acquisition/storage.py` | `a7eb0580b2ab0e7f7ba5b9ae6f7036bc5f4138a6de10f6312e0d807b493b5558` | Same |
| `backend/scientific_core/acquisition/transport.py` | `41a549b102d90cbb8540508c68d8a263ef03cdabd53ba564284ce19311f9f8c9` | `ab7ba00ae086076e2a36e17f50bfd67b325e0cb001345109b8efdc77420359b4` |
| `backend/tests/integration/test_firms_acquisition.py` | `695980778daef0074184a963ee2ad438407c1e13ec6d82910dd0b1cc7807ab14` | `bcd3cdb5574e243aa8e5d64df8f0c5e05c3d581258f77713429581455e15b080` |
| `docs/architecture/firms-historical-acquisition.md` | `62a9807f34dfe06fc67a29dd8aa21c4359422ab101a99878072ee4e42d575852` | `3bd22f2a365b16bb26893da3a59ddd13745e35017b7e7e8956ca61c13960edb7` |
| `evidence/test_reports/task-011b1-a-firms-acquisition.md` | `71d69f9eb8d58654b985cf919ea3c4b769bba7946ce90b1b4dd718907fa66cbc` | Same |

## Remaining gates

Task 011B1-A remains open for independent Task 011B1-R2 acceptance and hosted verification. The injected transport detects late callbacks and cannot cancel a blocked callback. A production HTTPS adapter, independent DNS-through-EOF deadline and TLS verification, and explicit owner authorization are required before live acquisition. Actual samples are still needed to qualify provider error behavior, CSV header and encoding, native values and fills, and standard-processing lineage. NOAA-21 remains conditional on exact standard-stream bounds. A complete returned response set and empty CSV do not establish observation opportunity or absence of fire.
