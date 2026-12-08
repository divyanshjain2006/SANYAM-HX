# SANYAM-HX

SANYAM-HX is a research framework for harmonizing MODIS and VIIRS active-fire
observations with documented provenance and uncertainty. It is intended to
support scientific analysis, independent validation, and situational awareness.

## Development architecture

`backend/scientific_core/` owns scientific processing and can run independently
of services and the network for local-data workflows. `backend/app/` will host
the FastAPI application and persistence adapters. `frontend/` will contain the
React and Vite interface. Shared data and API definitions belong in
`contracts/`. [Directory responsibilities](docs/architecture/directory-responsibilities.md)

## GitHub Codespaces

The configured execution target is Linux x86-64 with Python **3.12.x**,
Node.js **24.x LTS**, npm, and Git. Use the `vscode` development user and the
repository-local `.venv` with pip. Task 004 is pending a build and verification
in GitHub Codespaces. The container selectors track compatible releases, so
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

The initial toolchain uses `venv` and its bundled pip, with npm reserved for
future frontend dependencies. Task 004 introduces no third-party application,
scientific, or development packages. Resolve and lock approved packages when
they first enter scope. [Python dependency policy](backend/requirements/README.md)

The repository is at the foundation stage. Ingestion, scientific processing,
API and UI functionality, automated CI, and native scientific readers are
pending later tasks. [Roadmap](PLANS.md) · [Environment decision](docs/decisions/0001-development-environment.md)
