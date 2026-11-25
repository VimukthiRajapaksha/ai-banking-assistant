# Changelog

All notable changes to the Apex Banking AI Assistant are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Read-only mode for the MCP server (`MCP_READ_ONLY`): tools that change
  anything are left out of the tool list.
- Progress while a chat turn runs: the portal shows the tool the assistant is
  using, by its title.
- `evals/capability_claims.py`: measures whether the agent offers only what its
  tools can do.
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

- The agent's system prompt follows Anthropic's prompting guidance: XML
  sections, positive rules with reasons, no tool names, no capability
  descriptions, and account numbers shown as the last four digits where a
  reference is enough.
- Portals build for the site root by default; a path prefix is opt-in.
- Fewer consent-store calls per turn, and an answered form resumes directly.

### Fixed

- The agent no longer runs the model without its tools when the MCP server is
  unreachable. Before this, the model could invent tool results.
