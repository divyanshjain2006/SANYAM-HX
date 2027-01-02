# SANYAM-HX

SANYAM-HX is a research framework for harmonizing MODIS and VIIRS active-fire
observations with documented provenance and uncertainty. It is intended to
support scientific analysis, independent validation, and situational awareness.

## Project status

Research software in active development; not an operational wildfire alert system.
The roadmap records accepted repository, scientific-core and frontend foundations
and scientific FIRMS qualification. The application backend foundation has been
merged (PR #6); consult the roadmap and revision-specific evidence for remaining
integrated and post-merge acceptance gates.

Synthetic fixtures and contract checks demonstrate behavior within defined test
scopes, not real-world fire detection accuracy. Live acquisition, native product
readers, advanced footprint matching and independent scientific validation remain
subject to their respective approval and evidence gates.

Hotspot detections are not physical fire counts or exact flame locations. Missing
detections do not establish safety. No NASA or NOAA endorsement is claimed.

- [Development roadmap](PLANS.md)
- [Scientific decision register](docs/decisions/scientific_decision_register.md)
- [Testing and quality policy](docs/requirements/testing-and-quality.md)
- [Contribution guidance](CONTRIBUTING.md)
- [Security reporting](SECURITY.md)
- [Citation metadata](CITATION.cff)

## Development architecture

`backend/scientific_core/` owns scientific processing and can run independently
of services and the network for local-data workflows. `backend/app/` hosts
the FastAPI application and persistence adapters. `frontend/` contains the
React and Vite interface. Shared data and API definitions belong in
`contracts/`. [Directory responsibilities](docs/architecture/directory-responsibilities.md)

## Quick start: synthetic explorer

For a local UI demonstration, use Node.js 24.x and run from the checkout root:

```sh
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
npm --prefix frontend run dev
```

Open the local URL printed by Vite. The default synthetic transport is a
development fixture, not real satellite observations or a validated wildfire
alert. Package installation requires approved registry access; the default
synthetic UI requires no live satellite credentials. See the
[frontend guide](frontend/README.md) for exact testing and preview commands.

To compute a new ALG-01 run on the six-observation synthetic fixture, use the
[local computed demo](docs/architecture/alg01-local-demo.md).

For independent Python contract validation, follow the
[scientific core guide](backend/scientific_core/README.md), including the
checkout-backed installation and `validate-synthetic` command. The project
does not yet claim a standalone PyPI distribution.

## GitHub Codespaces

The configured execution target is Linux x86-64 with Python **3.12.x**,
Node.js **24.x LTS**, npm, and Git. Use the `vscode` development user and the
repository-local `.venv` with pip. The Task 004 report records a passing Codespaces runtime check.
Historical Task 004 image provenance remains incomplete; subsequent hosted OS-level isolation evidence is documented in the [Task 008B record](evidence/test_reports/task-008b-hosted-ci.md). The container selectors track compatible releases, so
record the exact versions and image digest when verifying a build.

1. Once provisioning is authorized, open the GitHub branch containing the
   Task 004 configuration in Codespaces. Use the repository's default
   `.devcontainer/devcontainer.json` configuration. For an existing Codespace on
   that branch, use **Codespaces: Rebuild Container**.
2. After provisioning, run the following from the repository root. The
   container creates `.venv` automatically. The commands below need no
   credentials, satellite data, or network access.

   ```sh
   id -un
   test "$(id -u)" -ne 0
   .venv/bin/python -B backend/scripts/verify_environment.py
   ```

   The checker exits 0 when all required checks pass, and 1 if any required
   check fails. It reports the resolved tool versions and identifies optional
   development tools separately. Preserve the output and record the exact
   image digest and feature release from provisioning if available. To verify
   the offline claim, repeat the check with network access disabled after
   provisioning.

## Local Mac development

Use the existing Mac environment for editing, Git, Codex, and Antigravity.
Run execution and validation commands in Codespaces. The verifier can be run
locally with `python3 -B backend/scripts/verify_environment.py` for an inventory.
It reports a nonzero status when the host or runtime falls outside the Linux
execution target, including the observed Mac Python 3.14 installation. Native
macOS execution compatibility has not been tested.

## Data and credentials

- Use `datasets/downloads/` and `datasets/cache/` for local downloads and
  caches, and `datasets/raw/` for immutable source observations.
  `datasets/standardized/`, `datasets/processed/`, and `datasets/reference/`
  are also ignored. Store local verification inputs under `datasets/reference/`
  and refer to them by manifest. The existing `validation/reference_data/`
  placeholder is also protected against accidental staging.
- Keep run outputs under `results/generated/` and raw processing logs under
  `evidence/processing_logs/`. Track small manifests, approved synthetic
  fixtures, experiment configurations, and selected reviewed evidence without
  secrets. Use an explicit path exception for a reviewed small binary fixture
  when its format is globally ignored.
- Use GitHub Codespaces Secrets for future NASA FIRMS and Earthdata credentials.
  [`.env.example`](.env.example) records proposed variable names with blank,
  commented values. Setup and verification require no credentials and do not
  load a dotenv file.

## Dependency management and current limits

Use the approved Python and npm lockfiles for the relevant component.
Task 004 introduced the initial environment; subsequent tasks added scoped
runtime and verification dependencies. Resolve and lock approved packages when
they enter scope. [Python dependency policy](backend/requirements/README.md)

The project has progressed beyond the initial repository scaffold. Real-data
ingestion and later scientific methods remain gated; see the roadmap and
accepted evidence rather than assuming all proposed capabilities are available. [Roadmap](PLANS.md) · [Environment decision](docs/decisions/0001-development-environment.md)

## Foundation verification

On the configured Python 3.12 and Node.js 24 runtimes, install the isolated
development locks and run the offline-capable suite from the repository root:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip --isolated install --only-binary=:all: --require-hashes -r backend/requirements/development.lock
.venv/bin/python -B backend/scripts/install_scientific_core.py
.venv/bin/python -I -B backend/scripts/install_scientific_core.py --check
npm --prefix validation/contracts ci --include=dev --ignore-scripts --no-audit --no-fund
bash backend/scripts/verify.sh
```

Use one virtual environment per checkout. After moving the checkout, rerun
scientific-core registration. Provisioning requires approved package access.
The suite uses local synthetic fixtures and Git objects. Some tests need
ephemeral IPv4 loopback sockets for local fixtures. On a reviewed committed revision and a host with an
ordinary Docker daemon, `bash backend/scripts/verify_offline.sh` provisions
a Linux image and then tests it with OS-level network isolation. See the
[verification policy](docs/requirements/testing-and-quality.md) and
[Task 008 execution record](evidence/test_reports/task-008.md).

## Licensing and citation

Original SANYAM-HX software and project-authored documentation are licensed
under the [Apache License, Version 2.0](LICENSE) to the extent the project
copyright holders have rights to license them. Third-party software, data,
research publications, imagery and trademarks retain their respective terms;
they are not relicensed by this project. Preserve existing copyright and
attribution notices. See the [licensing and readiness review](docs/oss-readiness.md).

When citing the project, identify the exact Git revision and relevant evidence;
see [CITATION.cff](CITATION.cff). No release DOI or validated operational status
is claimed.
