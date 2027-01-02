# SANYAM-HX

SANYAM-HX is a research prototype for comparing MODIS and VIIRS active-fire
observations. It preserves the source, sensor, acquisition time, quality flags
and processing lineage available for each observation. The research question is
when two sensors can be compared given their different sampling, geometry,
timing and measurement support.

The prototype provides a reproducible workflow for researchers and
contributors. It has no established operational wildfire alert or
emergency-response role.

## Explore the prototype

| Page | Available today |
| --- | --- |
| Overview | Dataset and product discovery, capabilities and interpretation limits. |
| Fire Explorer | Interactive offline-graticule map, filters, reset and observation provenance. |
| Research Studio | Experimental ALG-01 configuration validation and standalone synthetic submission to the local API. |
| Processing Runs | Run status and verified published candidate associations and dispositions. |
| Historical Activity | UTC planning calendar with explicit unavailable-data states. Published historical summaries and coverage remain gated. |
| Evidence Inspector | Applicable verified evidence references and SHA-256 digests, plain-text copying, and export metadata inspection. Artifact delivery remains gated. |

Settings provides transport and endpoint selection. The workspace supports
light and dark themes and responsive navigation. Grouped sensitivity stays
default-off.

![Fire Explorer displaying a clearly labeled synthetic observation beside the map](docs/images/research-prototype/explorer-desktop-selected.png)

[Completed synthetic run](docs/images/research-prototype/runs-desktop.png) · [Mobile Evidence Inspector in dark mode](docs/images/research-prototype/evidence-mobile-dark.png)

All screenshots come from the local HTTP demonstration on the approved
synthetic bundle. The browser's built-in offline mock serves separate static
contract fixtures. The HTTP demonstration computes a new run using the
scientific core and persists its publication in SQLite. Neither demonstration
uses genuine satellite observations.

## Reproduce a computed run

Use Python **3.12** on Intel macOS or Linux x86-64 and Node.js **24**. The
commands run from the repository root. Package provisioning requires access
to the approved registries or pre-provisioned package caches. The fixture and
the application require no satellite credentials or cloud resources.

```sh
git checkout --detach 31435ac82b5b914dfe1d2cc47d2b1e98c4cc8c0d
python3.12 -m venv .venv
.venv/bin/python -m pip --isolated install --only-binary=:all: --require-hashes -r backend/requirements/application.lock
.venv/bin/python -B backend/scripts/install_scientific_core.py
.venv/bin/python -I -B backend/scripts/install_scientific_core.py --check
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
```

In one terminal, initialize the approved six-observation bundle and start
the API. Save the printed database path for the worker and restart check.

```sh
DEMO_DIR="$(mktemp -d)"
DEMO_DB="$DEMO_DIR/research.sqlite3"
printf '%s\n' "$DEMO_DB"
.venv/bin/python -B -m backend.scripts.demo_alg01 --database "$DEMO_DB" init
.venv/bin/python -B -m backend.scripts.demo_alg01 --database "$DEMO_DB" serve
```

In a second terminal, serve the production build on loopback.

```sh
VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix frontend run build
npm --prefix frontend run preview -- --host 127.0.0.1 --port 4173 --strictPort
```

1. Open [Research Studio](http://127.0.0.1:4173/studio). In **Settings** choose
   **Backend API · HTTP**, apply `http://127.0.0.1:8000`, and select
   **Computed ALG-01 demo (synthetic)** in Studio.
2. Enable **Resolve ALG-01 research preset v1** and leave overrides blank.
   Select **Resolve Configuration**. After **ADMISSIBLE**, submit and save
   the run ID from the HTTP 202 receipt. Open the run monitor to see **PLANNED**.
3. In a third terminal, assign `DEMO_DB` to the printed path and `RUN_ID`
   to the exact receipt ID. Execute the worker and inspect the publication.

   ```sh
   .venv/bin/python -B -m backend.scripts.demo_alg01 --database "$DEMO_DB" execute "$RUN_ID"
   .venv/bin/python -B -m backend.scripts.demo_alg01 --database "$DEMO_DB" inspect "$RUN_ID"
   ```

4. Refresh Processing Runs and confirm **COMPLETED**, four candidate
   associations and six dispositions. Open Evidence Inspector and compare the
   input and output manifest references and SHA-256 values with the receipt
   from `inspect`. To check persistence, stop and restart only the API on
   the same database, reopen the same run ID, and refresh.

Use one virtual environment per checkout. If the checkout moves, register the
scientific core again. For an offline UI walkthrough after dependency
installation, run `npm --prefix frontend run dev` and retain the default
**Synthetic fixtures · Offline** transport.

[Complete demo and troubleshooting](docs/architecture/alg01-local-demo.md) · [Frontend guide](frontend/README.md) · [Scientific core guide](backend/scientific_core/README.md)

## Scientific modules

The seven modules have distinct evaluation scopes. Only the standalone
computed ALG-01 path is part of the browser demonstration.

| Module | Bounded verification |
| --- | --- |
| ALG-01 · Centre-distance candidate generation | Experimental spherical distance and reported-time gates. Exhaustive synthetic checks across 16 configurations and an independent QGIS comparison support the shared distance metric. |
| ALG-02 · Planar footprint overlap | Exact rational overlap and eligible edges under the registered Cartesian profile. Native production footprint support is unresolved. |
| ALG-03 · Geographic overlap | Bounds, contact and abstention checked on registered synthetic ellipsoidal cases, including polar cases. |
| ALG-04 · Fire radiative power (FRP) | Comparability, conservative allocation and accounting checked on declared synthetic cases and permutations. Cross-sensor native allocation is unresolved. |
| OBS-001 · Observation opportunity | Independent synthetic geometry and timing checks support bounded opportunity accounting. Detection-only records cannot establish valid non-detection. |
| AGG-002 · Common-grid aggregation | Independent per-visit accounting checks cover unique detections and in-grid and outside-grid residuals. |
| AGG-003 · Historical sampled activity | Independent visit enumeration verifies aggregation within a declared opportunity-qualified sampling frame. Native historical publication remains gated. |

The prototype preserves reported centres and many-to-many candidates. A
hotspot count is an observation count, and a candidate edge denotes
compatibility under declared parameters. Both are separate from confirmed
physical fire events. Coordinates and footprints do not establish exact
flame positions or burned area. Missing detections do not establish absence
or safety. Missing FRP stays unknown, and FRP and fire radiative energy
remain distinct.

[Scientific evidence and limits](docs/research-prototype-evidence.md) · [Method decisions](docs/decisions/scientific_decision_register.md)

## Native product investigations

| Platform | Evidence scope |
| --- | --- |
| Terra MODIS | DATA-04 Ubuntu reader qualification on two designated Collection 6.1 pairs. |
| Aqua MODIS | DATA-04 Ubuntu reader qualification on two designated Collection 6.1 pairs. |
| Suomi NPP VIIRS | DATA-05 Linux qualification on two Collection 2 pairs for the tested source and runtime. Restricted-runtime provenance limits apply. |
| NOAA-20 VIIRS | Original and expanded reader evidence exists. Expanded Linux qualification remains pending. |
| NOAA-21 VIIRS | Original and expanded reader evidence exists. Expanded Linux qualification remains pending. |

In one bounded SCI-INT-02 follow-up, independent calculations and QGIS
compared 494 cross-sensor distances from 249 retained endpoints. Seven
pairs met the inclusive 2 km reported-centre screen. Physical pixel timing,
shared measurement support, native association and valid non-detection
remain unresolved. These results establish scoped numerical agreement on
reported centres. They carry no institutional endorsement or operational
accuracy claim. [Evidence and qualification scope](docs/research-prototype-evidence.md)

## Architecture and verification

- `frontend/` uses React, Vite, JavaScript and Leaflet with a local CRS84
  graticule. Scientific values come from accepted API responses.
- `backend/app/` uses Python and FastAPI for configuration, API and execution
  services. The local demonstration uses durable SQLite.
- `backend/scientific_core/` implements the scientific methods independently
  of the web application. `contracts/` defines OpenAPI and JSON Schema.
- `research/`, `validation/` and `experiments/` hold methods, independent
  checks and experiment definitions.

Hosted verification on the exact integrated checkout passed **2,077 Foundation
tests**, **28 JavaScript vectors** and **341 Frontend tests**, with ESLint,
production build and OpenAPI validation. RES-FINAL-01 independently approved
a separate **922-test** scientific replay. See the evidence notes for scopes,
earlier failures and the local Chrome and SQLite rehearsal. [Foundation workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/53297198865) · [Frontend workflow](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/53297198793) · [Evidence and commands](docs/research-prototype-evidence.md)

## Collaborate

Research contributions are welcome in detector and geolocation validation,
pixel timing and uncertainty, opportunity-qualified controls and independent
open benchmarks. Engineering work includes the expanded NOAA-20/21 Linux
qualification, API-03 installed-host qualification, VoiceOver speech checks
and deployment validation. Native publication needs producer-qualified
measurement support and timing before it can advance.

Discuss substantial changes in a GitHub issue before implementation. Share
reproducible commands, exact revisions, provenance and validation limits.
Keep restricted originals and credentials outside Git.

[Contribution policy](CONTRIBUTING.md) · [Roadmap](PLANS.md) · [Security reporting](SECURITY.md)

## License and citation

Project-authored software and documentation are available under the
[Apache License 2.0](LICENSE) where the project holds the necessary rights.
Third-party software, data, publications and marks retain their respective
terms. Cite the exact Git revision and evidence used. [Citation metadata](CITATION.cff) · [Licensing scope](docs/oss-readiness.md)
