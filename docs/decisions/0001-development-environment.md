# ADR-0001 — Development environment

**Decision ID** ADR-0001  
**Status** Accepted for initial development.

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

## Historical Task 005 evidence addendum

The [Codespaces report](../../evidence/test_reports/task-004-codespaces.txt)
for commit `2a9dddff81ad3d1061e3e0e49fbe31c39d6e9ca0` records Linux x86-64,
vscode UID 1000, Python 3.12.11, Node 24.23.0, npm 11.21.3, Git 2.50.1,
pip 25.0.1, an isolated repository venv and verifier exit 0. This supersedes
the earlier pending-runtime observation. The owner authorized deferring the
blocked network-namespace check to Task 008. The report identifies the Git
revision but omits an exact resolved image version/digest and clean-worktree
attestation. The configuration contains a mutable tag. Task 004 closure is
conditional on supplying the remaining evidence or an explicit owner waiver.

## Historical Task 008 verification addendum

The original Codespaces report remains evidence of Linux x86-64, user
`vscode` UID 1000, Python 3.12.11, Node 24.23.0, npm 11.21.3, Git 2.50.1,
an isolated repository venv and verifier exit 0 for commit `2a9dddf`.
The attempted namespace isolation was denied by permissions. The Task 008
Mac had no Docker daemon, so local OS isolation remains blocked. The new
hosted workflow prepares a clean committed Linux snapshot and disables
networking at container execution. Its result is pending.

At the time of Task 008, Task 004 remained open. The original report still lacks contemporaneous clean
checkout evidence and resolved Codespaces image/feature revisions. The
owner may waive the missing historical metadata explicitly or attach
original evidence. A later clean CI snapshot is new evidence and cannot
prove the historical checkout or image identity. The earlier approved
network-isolation deferral is recorded separately. [Task 008 execution record](../../evidence/test_reports/task-008.md)

## Owner acceptance — 2026-12-08

The owner approved Codespaces as the primary Linux environment, Intel Mac for local development, Python 3.12.x and Node.js 24.x. The owner explicitly waived unavailable historical Codespaces image/feature revisions and the contemporaneous clean-checkout attestation. The original report is retained. The later clean Codespaces pass and hosted Linux isolation pass are separate records. The hosted pass satisfies the isolation gate for the tested revision. [Verification evidence](../../evidence/test_reports/task-008b-hosted-ci.md)
