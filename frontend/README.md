# SANYAM-HX Frontend

Experimental React + Vite + JavaScript Baseline Explorer for SANYAM-HX.

## Requirements & Scope

- **Node.js**: `24.x LTS` (tested with Node `24.20.0`, npm `11.19.0`)
- **Transport modes**:
  - `SYNTHETIC_MOCK` (default offline development/testing mode backed by `contracts/examples/synthetic_api_v1.json`)
  - `LIVE_HTTP` (opt-in HTTP mode; never silently falls back to synthetic data on failure)
- **Offline mapping**: Uses Leaflet (`1.9.4`) with a local CRS84 coordinate graticule and zero remote tile, font, or API requests.
- **Authoritative boundaries**: Scientific matching, configuration canonicalization (`config_id`), and FRP harmonization remain in `backend/scientific_core/`.

## Exact Startup & Development Commands

From the repository root:

```sh
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
npm --prefix frontend run dev
```

To preview a production build locally:

```sh
npm --prefix frontend run build
npm --prefix frontend run preview -- --host 127.0.0.1 --port 4173
```

## Exact Testing, Lint & Build Commands

```sh
npm --prefix frontend run lint
npm --prefix frontend run test
npm --prefix frontend run test:coverage
npm --prefix frontend run build
```

## Contract & Fixture Boundaries

- Authoritative contracts and fixtures live in `contracts/` (`openapi.json`, `common_observation_0.1.0.schema.json`, `synthetic_api_v1.json`) and are read-only from `frontend/`.
- Frontend-only synthetic lifecycle scenarios (`RUNNING`, `FAILED`, `ABORTED`, `503`) are isolated in `frontend/mocks/frontendSyntheticScenarios.js`.
- Contract compatibility tests in `frontend/tests/contractCompatibility.test.js` validate request/response shapes against OpenAPI 3.1.2 and Draft 2020-12 JSON Schema using Ajv.

## HTTP execution and run retries

For browser-led computed ALG-01 on an approved local synthetic fixture, use the
[computed demo guide](../docs/architecture/alg01-local-demo.md).

Live HTTP describes the transport. Studio checks the deployment environment, the selected dataset's origin, the method version, and advertised execution availability. A synthetic HTTP deployment needs an explicit simulation selection in Studio. Unknown or conflicting execution metadata blocks submission. A startup endpoint that fails validation blocks HTTP requests until a valid endpoint is applied. Apply a blank value to select same-origin.

Run retry keys are held in memory for the current app session, scoped to the applied endpoint, transport, deployment environment, and complete validated submission. The lookup ignores JSON object-member order at every level and preserves array order and values. A retry sends the original payload with its original key. The key survives route navigation, draft edits, revalidation, and restoring the submitted payload. **Start New Attempt** uses a different key, which the server can accept as a distinct run. Reloading or closing the page clears the in-memory retry state, so reconcile an uncertain attempt before starting another after a reload. The frontend does not write the payload or key to browser storage.

Explorer overlays and the Evidence and Exports view label first pages as partial whenever the API supplies a continuation cursor. Their counts describe the records loaded in that view. Processing Runs continues association and disposition pages.
