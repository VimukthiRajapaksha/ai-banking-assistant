# AI Banking MCP Server

Exposes the bank's operations to the agent as MCP tools (accounts,
transactions, payees and payments), and decides consent and payment step-up
before any of them runs.

Before a tool reads or moves anything, the server checks the inbound token's
scope and the customer's consent. When an answer is needed, it returns a form
instead of proceeding. It exchanges the inbound token for a bank token narrowed
to the one tool being called, and keeps the agent and itself in that token's
`act` chain.

## Install

Requires Python 3.10 or later and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

Seed the consent model first, because the server needs the purpose IDs: run
`platform/consent/asgardeo/seed.sh`.

## Configuration

Copy `.env.example` to `.env` and fill it in. Every variable is listed in
[docs/reference/configuration.md#mcp-server](../../docs/reference/configuration.md#mcp-server).

## Run

```bash
uv run ai-banking-mcp-server
```

The server listens on `MCP_HOST:MCP_PORT` (default `0.0.0.0:18010`) and serves
MCP at `/mcp`.

## Test

There are no automated tests yet. To check a running deployment end to end,
see [Verify a deployment](../../docs/how-to/verify-deployment.md).

## Interface

- Tool contract: [`mcp-tools.json`](mcp-tools.json), a snapshot of `tools/list`.
  Reference: [docs/reference/mcp-tools.md](../../docs/reference/mcp-tools.md).
- Regenerating the snapshot: [AGENTS.md#interface-specs](../../AGENTS.md#interface-specs).

## Source layout

```text
src/ai_banking_mcp_server/
  server.py           Builds the MCP server and registers the tools
  settings.py         Environment configuration
  state.py            Per-session bank-token cache and locks
  telemetry.py        Tracing and log stamps
  tools/
    accounts.py         get_accounts
    transactions.py     get_transactions
    payees.py           get_payees
    payments.py         make_payment: step-up, confirmation, execution
    catalog.py          Scopes and consent permissions each tool needs
    consent_gate.py     The consent check every data tool runs first
    messages.py         Failure messages written for the model
  inbound/
    token_verifier.py   Verifies tokens presented to this server
  outbound/
    token_exchange.py   Exchange for a bank-audience token
    actor_chain.py      This server's actor token, keeping the agent in the act chain
    consent.py          Consent store client (Consent Management API v2)
    stepup.py           ThunderID step-up flow client
    accounts.py, transactions.py, payees.py, payments.py   Bank API calls
    client.py, oauth.py  Shared HTTP client and OAuth helpers
```

## Documentation

- [Consent](../../docs/explanation/consent.md)
- [Payment step-up](../../docs/explanation/payment-step-up.md)
- [Add an MCP tool](../../docs/how-to/add-an-mcp-tool.md)
- [Documentation index](../../docs/index.md)
