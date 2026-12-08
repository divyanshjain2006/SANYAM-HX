# ADR-0001 — Development environment

**Decision ID** ADR-0001  
**Status** Proposed. Configuration prepared for Task 004. Project-owner
acceptance and Codespaces execution evidence are pending.

## Question

Which initial toolchain should SANYAM-HX use for reproducible development and
offline verification?

## Proposed environment

Use GitHub Codespaces on Linux x86-64 for execution and testing. Use the Intel
Mac for source editing and coding agents. Target Python 3.12.x with
repository-local `.venv` and pip, Node.js 24.x LTS with npm, and Git. Start with
the Debian Bookworm Python Dev Container image and the Dev Containers Node
feature. Use the image's expected non-root `vscode` account, default repository
workspace, and the VS Code Python extension.

The configuration selects
`mcr.microsoft.com/devcontainers/python:1-3.12-bookworm` and
`ghcr.io/devcontainers/features/node:1` with `version` set to `24`. These
selectors constrain runtime release lines. Image and feature registry
availability, Git in the base image, the `vscode` account, and option
resolution remain unverified until an authorized build. The selectors can
change at the patch and image revision level. Record exact resolved versions
and digests after a successful build before considering immutable pins.
[Upstream Python image](https://github.com/devcontainers/images/tree/main/src/python) ·
[Upstream Node feature](https://github.com/devcontainers/features/tree/main/src/node)

## Rationale, alternatives, and trade-offs

- A shared Linux execution target narrows OS and native-library variation and
  provides a common basis for later scientific reproducibility. Scientific
  runs will still require input checksums, configuration, and exact dependency
  and native-library versions.
- Direct installation on the Mac could reduce startup overhead. It would
  require a separate compatibility matrix and a Python 3.12 setup alongside
  the observed Python 3.14 installation. Mac execution remains untested.
- Conda, micromamba, or a custom container build could help once native
  readers require a coordinated binary stack. They would add setup and
  maintenance work before any such reader is approved.
- Provisioning can require registry access. Once provisioned, local verification
  uses the standard library and installed version commands. GitHub Codespaces
  use requires an authorized account and available included capacity. Task
  004 does not provision paid infrastructure.

## Validation requirements and limitations

Build from a clean revision in an authorized Linux x86-64 Codespace. Confirm
the expected user and workspace, record the resolved image and feature
identifiers where available, and retain the verifier's exact runtime versions
and successful exit status. Repeat the verifier after provisioning with network
access disabled. Treat the observed Mac inventory and offline static checks as
separate evidence. Establish HDF4, NetCDF, GDAL, and geospatial compatibility
in later tasks against approved local fixtures and explicit tolerances.
