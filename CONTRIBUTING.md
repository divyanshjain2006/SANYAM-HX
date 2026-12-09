# Contributing to SANYAM-HX

Thank you for your interest in reproducible satellite active-fire research. Start with [README](README.md), [project rules](AGENTS.md), [roadmap](PLANS.md), and [testing policy](docs/requirements/testing-and-quality.md).

## Before contributing

- Discuss substantial changes in a GitHub issue before implementation. Include the problem, affected contracts, scientific rationale, proposed validation and limitations.
- Project-authored contributions are submitted under the [Apache License 2.0](LICENSE), consistent with Section 5 of that license unless explicitly stated otherwise. Submit only material you have the right to contribute. Identify third-party material and its license, preserve required notices, and discuss compatibility with the maintainer before inclusion.
- Work on a separate branch from the relevant reviewed revision; coordinate with active maintainers and avoid changing unrelated files.
- Keep the scientific core independent of application services. Preserve shared contracts, immutable inputs, provenance, uncertainty, unmatched observations and missing-data semantics.
- Do not include credentials, personal information, restricted datasets or unreviewed generated artifacts. Default tests must use local synthetic data; live acquisition requires explicit authorization.

## Verification and review

Follow the locked setup and verification commands in the README. For numerical changes, document references, units, coordinate systems, assumptions, tolerances, boundary cases, and independent validation requirements. Include actual commands and results, including failures or checks not run. Synthetic tests do not establish real-world accuracy.

Use the pull request template. Maintainers review scope, evidence, scientific claims, security and compatibility before acceptance. Do not mark a task complete or merge without the required review and owner approval.

For vulnerability reporting see [SECURITY.md](SECURITY.md). For conduct expectations see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
