# Hosted network-isolated foundation verification

Accepted by the project owner on 2026-12-08 for initial development.
The [public Actions summary](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48103612190)
shows **Success** on feature/repository-foundation at `1b7d134`. Detailed
job results below are from the owner's report of independently inspected
Actions logs. The public summary requires sign-in for logs.

| Item | Recorded evidence |
|---|---|
| Workflow / job | Foundation verification, run 48103612190, job 147610832964 |
| Tested revision | `1b7d1340910326e36f16b76909956f67ae3df28f` |
| Earlier failed run | [48095562815](https://github.com/divyanshjain2006/SANYAM-HX/actions/runs/48095562815) at `84f9fb58`, Ruff cache initialization failed on the read-only root. See the [failure and correction](task-008.md). |
| Corrected run | Image build, hash-locked dependency installation and post-provisioning runtime verification passed. Ruff lint and formatting passed with caching disabled. |
| Verification image ID | `sha256:0fe44c366e4f55fd0b68fe0448654a1b1667f89f6dd9202a408aae32e6c18fbe` |
| Runtime | Linux x86-64, Python 3.12.16, Node.js 24.20.0, npm 11.19.0, Git 2.39.5 |
| Isolation | Non-root verifier, network none, pull never, read-only root, no host mounts |
| Tests | 48 Pytest tests passed in 5.71 s. Draft 2020-12 scientific schema and formal OpenAPI passed. Python and JavaScript each passed 21 identity vectors. The scientific checker rejected 13 invalid variants. The API checker verified 26 exchanges and rejected eight corrupt variants. |
| Coverage | 86% branch-enabled coverage of verification code. No production-science coverage target. |

The later clean Codespaces verification was reported separately by the
owner. It ran Linux x86-64, Python 3.12.11 and Node.js 24.23.0 in an isolated
venv. The runtime verifier exited 0, 48 tests passed with 86% verification-code
coverage, and the tracked-path scan found zero violations across 175 paths.
Scientific schema, formal OpenAPI and both 21-vector identity checks passed.
Docker was unavailable there. The [original Codespaces record](task-004-codespaces.txt)
remains historical evidence. The owner waived its missing image and feature
revisions and contemporaneous clean-checkout attestation. The hosted image ID
identifies the verification image only.

The result applies to the tested revision and synthetic software checks.
Product and collection mappings, radius and numerical tolerances, native
geometry, FRP equations and coefficients, grid assumptions, advanced
association and calibration, independent real-data validation, event/FRE
inference and operational safety remain open. HTTP behavior and
generated-client compatibility still need integration tests.
