# Local computed ALG-01 demonstration

Use the approved six-observation synthetic bundle to compute one experimental
ALG-01 run with the existing API and SQLite store. The browser resolves the
configuration, submits the run and inspects publication. A separate terminal
explicitly executes the admitted run with the existing worker.

The preset uses reported timestamps and inclusive 2,000 m and 1,800 s gates.
For the defaults, expect four candidate associations and six observation
dispositions. Candidate associations describe compatibility between observations.
The fixture supports testing the workflow and provenance. See the
[experimental method decision](../decisions/alg01-spherical-comparator.md).

## Setup

Use Python 3.12 on Intel macOS or Linux x86-64 and Node.js 24. From the repository
root, install the approved runtime locks and register the checkout. Package
provisioning requires approved registry access or a pre-provisioned wheelhouse
and npm cache.

~~~sh
python3.12 -m venv .venv
.venv/bin/python -m pip --isolated install --only-binary=:all: --require-hashes -r backend/requirements/application.lock
.venv/bin/python -B backend/scripts/install_scientific_core.py
.venv/bin/python -I -B backend/scripts/install_scientific_core.py --check
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
~~~

Use one venv per checkout. Run registration again if the checkout moves.

## Start the demo

Create a private disposable directory and database. Keep the API running in the first terminal.

~~~sh
DEMO_DIR="$(mktemp -d)"
DEMO_DB="$DEMO_DIR/research.sqlite3"
printf '%s\n' "$DEMO_DB"
.venv/bin/python -B -m backend.scripts.demo_alg01 --database "$DEMO_DB" init
.venv/bin/python -B -m backend.scripts.demo_alg01 --database "$DEMO_DB" serve
~~~

From the same checkout in a second terminal, build and serve the frontend.

~~~sh
VITE_API_BASE_URL=http://127.0.0.1:8000 npm --prefix frontend run build
npm --prefix frontend run preview -- --host 127.0.0.1 --port 4173 --strictPort
~~~

## Rehearse in the browser

1. Open [Research Studio](http://127.0.0.1:4173/studio). In **Settings** choose
   **Backend API · HTTP** and apply `http://127.0.0.1:8000`. After **Backend
   connected**, close Settings and choose **Computed ALG-01 demo (synthetic)**.
2. Check **Resolve ALG-01 research preset v1**, leave the optional overrides
   blank and select **Resolve Configuration**. Look for **ADMISSIBLE** and
   **AVAILABLE (ALG-01 execution on synthetic inputs)**.
3. Select **Submit Run**. Save the run ID from the **HTTP 202** receipt. Open
   **Monitor Run in Processing-Run Explorer** and confirm **PLANNED**.
4. In a third terminal, set `DEMO_DB` to the printed database path and
   `RUN_ID` to the browser receipt’s run ID. Run the two commands below
   from the same checkout. Each command starts a fresh process.

~~~sh
.venv/bin/python -B -m backend.scripts.demo_alg01 --database "$DEMO_DB" execute "$RUN_ID"
.venv/bin/python -B -m backend.scripts.demo_alg01 --database "$DEMO_DB" inspect "$RUN_ID"
~~~

5. Confirm **COMPLETED** in Processing Runs. Use **Refresh Status** if polling
   has stopped. Review the four associations and six dispositions.
6. Open **Evidence Inspector** from the run. Check the input and output
   manifest references and the scientific result and method provenance
   references with their declared SHA-256 values. The inspector provides
   export metadata. This inspection does not authorize artifact delivery.

The second terminal command reopens SQLite and verifies the completed publication,
run identity, evidence, SQLite integrity and foreign keys. To confirm service
restart persistence, stop the API, run `serve` again with the same database, then
open the same run ID with **Backend API · HTTP** and select **Refresh Status**. Stop the preview and API with Ctrl-C when
the rehearsal is finished. Keep the private database if you want to inspect the
same attempt again. Start a new directory for a fresh demonstration.

## Receipt semantics

For a standalone run, an eligible replay returns HTTP 202 with the same JSON
receipt values and the same Location. The API contract and the existing
integration test compare the JSON object semantically. Object key order can
differ between first admission and replay. Clients comparing receipts should
parse the JSON and compare the header separately. Managed grouped API-03 has
a separate byte-exact receipt requirement. [Single-run contract](../api/v1.md#run-lifecycle) · [Grouped receipt contract](../api/api-03-experiments.md)

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `scientific_core` resolves outside the checkout | Use the checkout’s venv, rerun registration and repeat the `--check` step. |
| Studio lists only built-in fixtures | Verify **Backend API · HTTP**, the base URL `http://127.0.0.1:8000` and the server started by `demo_alg01 serve`. The standard launcher serves a different profile. |
| Configuration resolution is unavailable | Confirm you selected the registered synthetic dataset and that the browser opened the IPv4 loopback preview at port 4173. |
| The run stays PLANNED | Copy the exact run ID and explicitly run the worker command against the same database. Use **Refresh Status** to fetch the current state. |
| The API or preview reports a port conflict | Stop the other local development instance using the documented port, then retry. |
| A completed run is missing after restart | Check the database path, run ID and **Backend API · HTTP** mode. The built-in mock has a different dataset and attempt inventory. |

Managed grouped execution and installed-host qualification follow the
[existing deployment guide](../../deployment/api03/README.md).
