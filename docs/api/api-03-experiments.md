# API-03 grouped synthetic experiments

API-03 adds two operations to the default-off `grouped-sensitivity` capability. The deployment uses a registered local synthetic store and the existing ALG-01 computation and single-run result contracts. The two routes use closed API v1 request and response schemas. [Advance contribution issue](https://github.com/divyanshjain2006/SANYAM-HX/issues/31) · [API contract](../../contracts/api/v1/openapi.json) · [Worked exchanges](../../contracts/examples/synthetic_api_v1_api03.json)

## Frontend handoff

1. Read `grouped-sensitivity` from `GET /api/v1/capabilities`. Offer group submission when the capability is AVAILABLE.
2. Obtain the exact dataset revision ref and digest from API-02 preset resolution. Submit them with preset `alg01-research-baseline` version `1` and grid `alg01-sensitivity-grid` version `1`. Keep the scoped idempotency key with the canonical submission.
3. Use the original 202 response and its relative Location to poll. A replay with the same body and key returns that same receipt. A changed body under an existing key gets 409. An unused key with an outdated visible revision gets 422. A temporary 503 can be retried with the original key and body.
4. Render all 16 members in ordinal order. A VERIFIED member supplies the exact scientific-result reference and ordinary run ID. PENDING and UNAVAILABLE entries carry a null result reference. Use the existing run endpoints to request result pages.
5. Treat experiment statuses as lifecycle information. An intact completed member can be viewed while other members are still running. A verified empty association result and an unavailable member are distinct. An integrity failure returns a whole-response 500 Problem.

The prepared experiment uses the experimental spherical ALG-01 method and reported timestamp eligibility. It compares distance-major thresholds of 500, 1,000, 2,000 and 5,000 m against time thresholds of 300, 900, 1,800 and 3,600 s. Cell 11 is the inclusive 2,000 m and 1,800 s baseline. The 84 nesting comparisons are validation evidence for the fixed grid. Group detail exposes membership and verified references.

## Storage and activation

Admission commits the immutable group, 16 runs, pins, member assignments and receipt together. Grouped lifecycle changes require the private writer reservation and durable generation. Publication uses the accepted result validation before committing projections and lifecycle state together. An uncertain transaction re-enters the SQLite writer barrier before outcome resolution.

The managed synthetic profile requires the reviewed Linux systemd, cgroup, user, mount and quota configuration. Exact-host acceptance and separate activation authorization precede deployment. [Managed profile template](../../deployment/api03/README.md)
