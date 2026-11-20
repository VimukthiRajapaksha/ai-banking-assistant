# Security policy

The Apex Banking AI Assistant is a reference implementation. Apex Bank is
fictional, and the bank backend is a mock that holds sample data only. Treat
every deployment as a demo, not a production banking system.

## Reporting a vulnerability

Do not open a public issue for a security problem. Report it privately through
[GitHub private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
on this repository. Include what you found, how to reproduce it, and the impact.

We aim to acknowledge a report within five working days.

## In scope

Problems in this repository's code and configuration that let someone:

- read another customer's data, or data the customer did not consent to;
- make or approve a payment without the customer's passkey and approval;
- act with more access than the customer delegated;
- bypass a scope, consent or step-up check;
- obtain a secret or token from the assistant.

Known, accepted risks are listed in the
[security model](docs/explanation/security-model.md#accepted-risks); a report
about one of those is still welcome if you can show a worse impact.

Problems in third-party platforms (identity provider, gateway, model provider)
belong with those vendors.

## Handling secrets

- Secrets live only in each component's `.env` (ignored by git) or in the
  deployment platform's secret store.
- Never commit `.env` files, HAR captures (`*.har`, they contain session
  tokens) or `Config.toml`. The repository's `.gitignore` excludes them.
- If a secret is exposed, revoke it at its issuer first, then remove it.
