# Open-source readiness and licensing review

Status: Apache-2.0 selected by the owner for project-authored software; repository readiness and third-party attribution review remain open. This document does not authorize publication or change scientific acceptance gates.

## Licensing decision

The owner selected Apache-2.0 and added the standard [LICENSE](../LICENSE) on the OSS readiness branch. The license applies to project-authored software and documentation for which the copyright holders have the necessary rights. MIT and BSD-3-Clause were alternatives; Apache-2.0 includes an explicit patent grant.

The following checks remain necessary before release and distribution:

- Retain evidence of copyright ownership and any necessary teammate or institutional permissions; the owner's selection is not an independent legal verification.
- Inventory third-party code, copied snippets, dependency licenses, assets, research documents and data terms.
- Review competition obligations and possible patent or publication constraints.
- Identify any files with separate terms. External data, publications, imagery and trademarks are not relicensed.
- Preserve existing notices and include any required third-party attribution or NOTICE material. Apache-2.0 does not by itself require creation of a new NOTICE file where none is applicable.
- Confirm citation attribution and contribution rights before accepting third-party material.

Do not claim the third-party review is complete or extend the license to materials the project cannot license. The default branch will reflect the licensing changes only after the pull request is approved and merged.

## Readiness gates

1. Reconcile README and changelog with accepted implementation and documented verification; preserve current scientific constraints.
2. Review community policies, citation metadata and contribution templates; configure private security reporting before inviting vulnerability submissions.
3. Confirm current CI, review gates, dependency locks, secret protection and repeatable synthetic examples.
4. Define release scope, known limitations, independent validation and reproducibility requirements before any tag or distribution.
5. Assess packaging of the existing independent scientific core, avoiding duplicate implementations; verify package name, license, installation, and public API before publication.
6. Seek genuine research use and external contributions; document actual adoption rather than inventing metrics or claiming agency endorsement.

Neither a public repository nor these documentation improvements establish eligibility for any external open-source program. Keep all licensing, release, live-data, and publication decisions subject to the existing owner approval workflow in AGENTS.md.
