# Open-source readiness and licensing review

Status: proposed; owner review required. This document does not grant a license, authorize publication, or change scientific acceptance gates.

## Licensing decision

Apache-2.0 is a candidate permissive software license with an explicit patent grant. MIT and BSD-3-Clause are alternative permissive choices. Before selecting any license:

- Identify copyright holders and obtain any necessary teammate or institutional approvals.
- Inventory third-party code, copied snippets, dependency licenses, assets, research documents and data terms.
- Review competition obligations and possible patent or publication constraints.
- Define the exact covered files and exclusions; external data and publications retain their own terms.
- Review attribution requirements and any necessary NOTICE or third-party notices.
- Approve contribution terms and author attribution before accepting substantive external contributions.

Until this review is complete, do not represent the public repository as OSI-licensed. Do not create a license notice that implies permission not yet granted.

## Readiness gates

1. Reconcile README and changelog with accepted implementation and documented verification; preserve current scientific constraints.
2. Review community policies, citation metadata and contribution templates; configure private security reporting before inviting vulnerability submissions.
3. Confirm current CI, review gates, dependency locks, secret protection and repeatable synthetic examples.
4. Define release scope, known limitations, independent validation and reproducibility requirements before any tag or distribution.
5. Assess packaging of the existing independent scientific core, avoiding duplicate implementations; verify package name, license, installation, and public API before publication.
6. Seek genuine research use and external contributions; document actual adoption rather than inventing metrics or claiming agency endorsement.

Neither a public repository nor these documentation improvements establish eligibility for any external open-source program. Keep all licensing, release, live-data, and publication decisions subject to the existing owner approval workflow in AGENTS.md.
