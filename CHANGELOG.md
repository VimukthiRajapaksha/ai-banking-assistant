# Changelog

All notable changes to the Apex Banking AI Assistant are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Docs: [How a question flows](docs/explanation/request-flow.md), with a sequence
  diagram, and [Example exchanges](docs/reference/example-exchanges.md), the real
  requests and responses behind one question.
- `get_products` MCP tool: the bank's loans, mortgages and savings accounts,
  with rates and limits. Public, so it needs no consent.
- `get_transactions` reads every account when `account_id` is omitted, and
  pages with `offset`; the result carries `total` and `nextOffset`.
- `evals/tool_selection.py`: checks that requests in the customer's words reach
  the right tool.
- Read-only mode for the MCP server (`MCP_READ_ONLY`): tools that change
  anything are left out of the tool list.
- Progress while a chat turn runs: `GET /chat/turns/{turn_id}` lists the tools
  the assistant has used, by their titles. The portal keeps its typing dots.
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

- WSO2 Cloud: the bank portal runs as a `deployment/web-application`
  component, with its settings fixed at build time (`PORTAL_CONFIG`), and the
  consent portal as a `deployment/service` under `/apex-consent-portal-web`,
  with its secrets in a sensitive environment group. They replace the Web App
  Hosting apps, whose builds stopped working.
- A payment is approved with the passkey on the card that shows it. The card
  comes first; pressing Approve opens the device prompt and sends the approval
  and the signature together, instead of asking for the passkey before showing
  the payment. A card left open past the passkey challenge's two minutes is
  reissued. See [ADR 0013](docs/decisions/0013-approve-payments-with-the-passkey.md).

- The portals draw the bank's name as one wordmark, with the logo as the "A"
  of ApexBank. The logo is now blue, with a lighter blue in dark mode, where
  the grey logo was hard to see. The sign-in page's tagline is "Banking that
  answers to you."
- The portal loads faster on first visit. The server sends compressed files
  (brotli or gzip), so the main bundle goes over the network at about a
  quarter of its size, and answers unchanged files with a 304. The unused MUI X
  data grid is no longer bundled, the chat's markdown renderer loads when the
  chat is opened, the customer's profile is fetched once rather than three
  times, and the sign-in SDK no longer fetches ThunderID's flow metadata.
- Customers sign in with a password or a passkey, and set up passkeys on the
  identity provider's sign-in page. The same passkey confirms payments, which
  are now passkey only. The agent's passkey enrolment relay
  (`/security/passkey/*`), its `AGENT_SECURITY__*` settings and the
  `apex-security-client` application are removed. See ADR 0012.
- The agent no longer sends its own token to the MCP server (`X-Agent-Actor-Token`).
  The MCP server uses its own token as the actor on the bank exchange, and
  ThunderID nests the agent from the delegated token, so the bank token keeps
  the customer, MCP server and agent chain.
- MCP tools report failures as execution errors (`isError: true`), return
  strict per-tool results declared in `outputSchema`, and close their input
  schemas. Results drop fields no tool takes: transaction and payee ids, the
  account repeated on every transaction, and payees' account numbers.
  `make_payment` returns `paidFrom` (the account's name) instead of
  `debtorAccount`. See ADR 0011.
- The agent's system prompt follows Anthropic's prompting guidance: XML
  sections, positive rules with reasons, no tool names, no capability
  descriptions, and account numbers shown as the last four digits where a
  reference is enough.
- Portals build for the site root by default; a path prefix is opt-in.
- Fewer consent-store calls per turn, and an answered form resumes directly.

### Removed

- `MCP_STEPUP__REQUIRE_PASSKEY`. Payments confirm with a passkey only, so there is
  no password left for it to refuse.

### Fixed

- The agent no longer runs the model without its tools when the MCP server is
  unreachable. Before this, the model could invent tool results.
