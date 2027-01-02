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

## Start the demo

Open a terminal in this checkout. Use [Python 3.12](https://www.python.org/downloads/)
and [Node.js 24 with npm](https://nodejs.org/en/download). Run
`python3.12 --version`, `node --version` and `npm --version` to check your
terminal sees them. Installation uses the existing dependency locks and needs
approved package registry access or a prepared package cache.

### Explore offline fixtures

Use this mode to explore the interface with built-in synthetic records.

```sh
python3.12 backend/scripts/start_demo.py install offline
python3.12 backend/scripts/start_demo.py run offline
```

After **Frontend ready**, open [Research Studio](http://127.0.0.1:4173/studio)
and leave **Synthetic fixtures · Offline** selected in Settings. Once the
dependencies are installed, repeat only the `run` command. This mode starts
just the frontend and uses the browser's bundled fixtures.

### Compute a new synthetic ALG-01 run

The computed mode uses the approved x86-64 CPython 3.12 wheel lock on Intel
macOS and Linux x86-64 (glibc 2.28+). On other architectures, use the offline
fixtures or an x86-64 Codespace for the computed demo.

```sh
python3.12 backend/scripts/start_demo.py install computed
python3.12 backend/scripts/start_demo.py run computed
```

Setup installs the backend in this checkout's `.venv` and registers the
scientific core. Each launch verifies that registration and creates a fresh
private SQLite database. Keep the launch terminal open and save its printed
database path. Once both services are ready:

1. Open [Research Studio](http://127.0.0.1:4173/studio). In **Settings** choose
   **Backend API · HTTP** and apply `http://127.0.0.1:8000`. After **Backend
   connected**, select **Computed ALG-01 demo (synthetic)** in Studio.
2. Enable **Resolve ALG-01 research preset v1**, leave overrides blank and
   select **Resolve Configuration**. After **ADMISSIBLE**, submit the run.
   Copy its run ID from the HTTP 202 receipt. The run monitor shows **PLANNED**.
3. In a second terminal in this checkout, assign the actual run ID, for
   example `RUN_ID='run:…'` with the ellipsis replaced. Use the launcher's
   printed `execute` command to compute the result and its `inspect` command
   to reopen SQLite and check the published records and evidence.
4. In **Processing Runs**, refresh if needed. The preset produces four
   candidate associations and six observation dispositions. Open **Evidence
   Inspector** to compare the manifest and output digests with `inspect`.

Press **Ctrl+C** in the launch terminal to stop the services. The computed
database remains at the printed path for inspection. Each new launch uses a
separate database. The [manual computed walkthrough](docs/architecture/alg01-local-demo.md)
covers reopening the same run after a server restart and standalone receipt
semantics. The [v0.1.0 release](https://github.com/divyanshjain2006/SANYAM-HX/tree/v0.1.0)
preserves the original manual workflow.

### GitHub Codespaces

Open a Codespace on the branch containing these instructions. Its dev
container provides Python 3.12 and Node.js 24. Run the install and launch
commands above **inside the Codespace**. Keep ports private and use one of
these methods from your computer:

- **GitHub CLI**. From a local terminal signed in to GitHub, forward the
  frontend with `gh codespace ports forward 4173:4173 -c YOUR_CODESPACE`.
  For computed mode use
  `gh codespace ports forward 4173:4173 8000:8000 -c YOUR_CODESPACE`.
  Keep that terminal open.
- **VS Code desktop**. Connect to the Codespace and use its **Ports** panel
  to forward 4173 and, for computed mode, 8000. Keep visibility **Private**.
  Confirm the local ports match 4173 and 8000 before opening the demo.

Open `http://127.0.0.1:4173/studio` in your computer's browser. The web editor
alone does not create these local tunnels. The computed flow requires the
existing loopback origin and backend URL, so a forwarded `*.app.github.dev`
URL, a remapped local port or a public backend is outside this workflow.
Stop the local tunnel or remove the desktop forwards after stopping the
demo. [GitHub port forwarding](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace) ·
[GitHub CLI command](https://cli.github.com/manual/gh_codespace_ports_forward)

### If startup fails

| Message or symptom | What to do |
| --- | --- |
| Python, Node.js or npm is missing | Install the versions above and open a new terminal. On Linux, install the Python 3.12 venv component if your distribution packages it separately. |
| Dependencies or scientific-core registration failed | Run the corresponding `install` command in this checkout. If `.venv` belongs to a different checkout or Python version, move it aside first. For a resolved import origin error after moving a checkout, rerun `install computed`. |
| Port 4173 or 8000 is occupied | Stop the local process or tunnel that owns it and retry. In a Codespace, check port availability both inside the Codespace and on your computer. |
| Studio shows built-in fixtures | Check the selected mode. A computed launch reports **Backend ready**. Apply the backend URL in Settings and wait for **Backend connected**. |
| The computed run stays PLANNED | Set `RUN_ID` from the receipt and run the printed worker command against that launch's database. Then refresh the run monitor. |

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
