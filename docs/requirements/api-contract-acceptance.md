# Task 007 API contract review

**Accepted by the owner on 2026-12-08 for initial development.** Formal OpenAPI validation passed locally and in the [hosted verification](../../evidence/test_reports/task-008b-hosted-ci.md). HTTP and client integration remain pending. [OpenAPI](../../contracts/api/v1/openapi.json) is authoritative for requirement-to-operation traceability through x-requirement-ids, x-priority and x-implementation-milestone. The [readable inventory](../api/v1.md) mirrors those mappings. No requirement IDs or existing scientific decisions have been edited.

## Review checklist

- Check deployment capabilities, descriptor and method support, and warnings against the scientific decisions. An unavailable method cannot accept a run. The experimental thresholds use inclusive gates over reported acquisition timestamps. Plan separate scientific verification for geometry-first screening and product qualification.
- Confirm complete config identity checking and preset edits through one scientific validator. Confirm product and geometry eligibility precede submission. Local UI filters never change a run recipe.
- Confirm 202 submission replay, key conflicts, retry scope, terminal immutability and atomic publication. Distinct attempts may share a recipe. Associate and disposition results remain distinct and support many-to-many relationships.
- Confirm CRS84 bounding-box wrap, half-open query times, snapshot paging, repeated filters, invalid or expired cursors, HTTP problems versus scientific warnings, access and export authorization. Review the proposed limits separately from measured performance.
- Verify API samples and shared references. Confirm that Task 010 can mock all operations without claiming availability. Review authority and compatibility before adopting the draft.

## Executed offline verification

The existing Task 006B scripts were rerun. Draft 2020-12 validation passed with 38 local scientific references, 10 positive and 23 negative structural cases. Eight positive and seven rejection identity vectors passed in each language. The scientific graph checks passed with 13 negative mutations rejected. The Task 007 checker resolved 297 API and scientific reference occurrences, matched 16 unique operation IDs and requirement links, validated 26 synthetic exchanges and rejected eight corrupted exchanges. It checked UTC formats, transport schemas and scientific aliases, fixture identifiers and payload equality, run states, deterministic observation page ordering and null P0 probabilities. It does not exercise HTTP, scientific execution, topology, access, concurrent publication or a genuine cursor store.

Executed on Intel macOS with Python 3.12.16, jsonschema 4.26.0, referencing 0.37.0, rfc8785 0.1.4, Node 24.20.0 and canonicalize 2.1.0. The packages were already available from Task 006B and local tool installations. No dependency was installed for Task 007. From the repository root:

```sh
export PYTHONPATH=/Applications/QGIS.app/Contents/Resources/python3.11/site-packages
export SANYAM_CANONICALIZE=/Users/salonij/Documents/GitHub/OrbitForge/server/node_modules/canonicalize
CHECK_PYTHON=/private/tmp/sanyam-006b.eVnhz9/venv/bin/python
"$CHECK_PYTHON" -B validation/contracts/conformance.py
"$CHECK_PYTHON" -B validation/contracts/identity_vectors.py
"$CHECK_PYTHON" -B validation/contracts/scientific_invariants.py
node validation/contracts/identity_vectors.cjs
"$CHECK_PYTHON" -B contracts/api/v1/check_examples.py
python3 -m ruff check --isolated --no-cache contracts/api/v1/check_examples.py
git diff --check
```

## Historical Task 007 tooling gap

A dedicated OpenAPI validator was unavailable during Task 007. Task 008 closed formal OpenAPI conformance for the tested revision. Documentation/client generator behavior remains unverified. After approval, provision compatible development-only versions in an isolated Codespaces environment. Candidate `openapi-spec-validator==0.9.0` documents OpenAPI 3.1 support. Resolve the verifier and scientific test dependencies together and record exact versions in Task 008. From the root, run the CLI against the file path so relative refs use a file base:

```sh
python -m pip install 'openapi-spec-validator==0.9.0' 'rfc8785==0.1.4'
python -m openapi_spec_validator contracts/api/v1/openapi.json
python -B contracts/api/v1/check_examples.py
```

Run the whole Task 006B suite in the same approved isolated environment. Check any generated bundle or client artifact against the source fixtures, including the scientific schema's nested local references. Confirm no network fetches while validating. Before a production release, exercise actual HTTP parsing and status behavior, cursor tampering and expiry, auth/cross-scope isolation, retry races, publication atomicity and scientific metadata preservation. Product qualification and numerical geometry remain separate work.

[OpenAPI 3.1.2](https://spec.openapis.org/oas/v3.1.2.html) · [Validator capabilities and CLI](https://openapi-spec-validator.readthedocs.io/en/stable/)
