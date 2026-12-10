---
title: Run locally
description: Run the bank backend, MCP server, agent and both portals on your machine against a hosted identity server and consent store.
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# Run locally

This guide runs every Apex Banking AI Assistant component on your machine.
Identity (ThunderID) and the consent store (Asgardeo) stay hosted: the
components call them over the internet.

## Before you begin

- Node.js 22 and npm, for the bank backend and both portals.
- Python 3.12 and [uv](https://docs.astral.sh/uv/), for the MCP server and the
  agent.
- A ThunderID Data Plane provisioned from `platform/identity/thunderid/`. See
  [Configure identity](configure-identity.md).
- An Asgardeo organization seeded from `platform/consent/asgardeo/`. See
  [Change consent purposes](change-consent-purposes.md).
- An Anthropic API key.

Each component reads its settings from a `.env` file in its own folder. Copy
`.env.example` to `.env` and fill it in. `.env` files are gitignored; never
commit them. For every setting, see
[Configuration](../reference/configuration.md).

## Ports

| Component | Folder | Port |
|---|---|---|
| Bank portal | `apps/portal/` | `18000` |
| MCP server | `mcp-servers/banking/` | `18010` |
| Agent | `agents/banking-assistant/` | `18020` |
| Bank backend | `backends/bank-backend/` | `18030` |
| Consent portal | `apps/consent-portal/` | `18060` |

## 1. Register the local origins

The identity server only redirects to registered URLs. In
`platform/identity/thunderid/apex-thunderid.env`:

1. Set `APEX_PORTAL_ORIGIN` to `http://localhost:18000` and
   `APEX_CONSENT_PORTAL_ORIGIN` to `http://localhost:18060`.
2. Leave `APEX_PASSKEY_RP_ID` as deployed. Passkeys can't be used on
   `localhost`: it shares no parent domain with the cloud sign-in page, so
   test payments on the deployed portal. See
   [Known issues](../known-issues.md).
3. Re-import `02-applications.yaml`, apply it, and add both origins to the
   identity server's CORS list. See [Configure identity](configure-identity.md).

The bundle holds one origin per portal, so this replaces the deployed origins.
Use a separate identity project if a deployment shares the same Data Plane.

## 2. Start the bank backend

In `backends/bank-backend/`, run `npm install`, then `npm start`. The bank listens
on port `18030`. It performs no authorization itself; locally, nothing sits in
front of it.

## 3. Start the MCP server

In `mcp-servers/banking/`:

1. Fill `.env`. Point `MCP_OUTBOUND_API__BASE_URL` at
   `http://localhost:18030`, and the identity and consent settings at your
   hosted services. Generate `MCP_REQUEST_STATE__KEYS` as 64 random hex
   characters.
2. Run `uv sync`, then `uv run ai-banking-mcp-server`.

The server accepts requests for `localhost` by default.

## 4. Start the agent

In `agents/banking-assistant/`:

1. Fill `.env`. Set `AGENT_MCP__SERVER_URL` to `http://localhost:18010` (the
   agent appends `/mcp`), `AGENT_LLM__ANTHROPIC_API_KEY` to your key, and
   `AGENT_FRONTEND__ORIGIN` to `http://localhost:18000`.
2. Run `uv sync`, then `uv run ai-banking-agent`.

## 5. Start the bank portal

In `apps/portal/`:

1. Fill `.env` with the `VITE_*` settings. Point `VITE_BANK_API__BASE_URL` at
   `http://localhost:18030` and `VITE_AGENT__BASE_URL` at
   `http://localhost:18020`.
2. Run `npm install`, then `npm run dev -- --port 18000`.

## 6. Start the consent portal

In `apps/consent-portal/`:

1. Fill `.env`. Set `APP__BASE_URL` to `http://localhost:18060` and
   `BANK_PORTAL__URL` to `http://localhost:18000`.
2. Run `npm install`, then `npm run dev`.

## Verify

1. Open `http://localhost:18000` and sign in as the demo customer.
2. Confirm the dashboard shows two accounts with balances.
3. In the chat, ask "Who can I pay?" and confirm the reply lists the four saved
   payees: Dana Lee, Alice Johnson, Metro Electric and Riverside Properties.
4. Ask "Show my account balances". Approve the consent form, then confirm the
   reply shows the balances.
5. Open `http://localhost:18060` and confirm the consent you approved is listed.

## Related

- [Your first conversation](../tutorials/first-conversation.md)
- [Troubleshoot](troubleshoot.md)
- [Architecture](../explanation/architecture.md)
