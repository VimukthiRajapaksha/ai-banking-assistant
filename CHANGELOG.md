# Changelog

All notable changes to the Apex Banking AI Assistant are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Background chat turns: `POST /chat` with `Prefer: respond-async` returns `202`
  and the result is read from `GET /chat/turns/{turn_id}`, so a slow turn is no
  longer cut by a gateway's route timeout.
- Consent portal: customers review, approve and withdraw consents.
- Consents stored in Asgardeo Consent Management v2 instead of OpenFGC.
- The agent reaches the MCP server through an MCP proxy with per-tool scope checks.
- An identity role for the agent that limits its own tokens to the MCP scopes.
- Documentation set: tutorials, how-to guides, reference, explanation, ADRs,
  `AGENTS.md`, `llms.txt` and interface specs.

### Changed

- Portals build for the site root by default; a path prefix is opt-in.
- Fewer consent-store calls per turn, and an answered form resumes directly.

### Fixed

- The agent no longer runs the model without its tools when the MCP server is
  unreachable. Before this, the model could invent tool results.
