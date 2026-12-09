# Security policy

SANYAM-HX is research software under active development. No production security support guarantee or supported release series is currently declared here.

## Reporting a vulnerability

If GitHub private vulnerability reporting is enabled, use the repository's Security tab and Report a vulnerability option. Otherwise, ask the repository owner for a private reporting channel without posting vulnerability details publicly. Do not include credentials, raw sensitive data or exploit details in a public issue.

A useful private report includes the affected revision, component, impact, safe reproduction steps using synthetic inputs, and suggested mitigation. Please allow maintainers to assess and coordinate remediation before public disclosure. No response or remediation deadline is promised.

## Development safeguards

Follow [AGENTS.md](AGENTS.md) and the [testing policy](docs/requirements/testing-and-quality.md). Never commit secrets, real .env files, tokens, or restricted datasets. Report suspected exposed credentials promptly to the owner so they can revoke and rotate them. Do not test against systems or services without authorization.

SANYAM-HX is supplementary research and situational-awareness software, not a replacement for official emergency services, evacuation advice or incident command.
