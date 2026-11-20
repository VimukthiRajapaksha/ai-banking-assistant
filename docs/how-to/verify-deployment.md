---
title: Verify a deployment
description: Check end to end that a deployment of the assistant signs customers in, serves real data, enforces consent and scopes, and applies its guardrails.
audience: [developers, operators, agents]
last_reviewed: 2026-11-20
---

# Verify a deployment

Run these checks after a deployment, or after a change to identity, the
gateways or the agent. Each check states the expected result. Run them in
order: later checks depend on earlier ones.

## Before you begin

- The deployed URLs of both portals, the API gateway and the identity server.
- The demo customer's credentials (`alex.morgan`; the password is
  `APEX_USER_PASSWORD` in `apex-thunderid.env`).
- For the scripted checks, a way to sign the demo customer in and obtain an
  access token for resource `urn:apex`.

## Checks

| # | Check | How | Expected result |
|---|---|---|---|
| 1 | Customer sign-in | Open the bank portal and sign in | The dashboard loads. The access token has audience `urn:apex` and the `apex:agent:*`, `apex:bank:*` and `apex:mcp:*` scopes |
| 2 | Portals load | Open both portal URLs | The bank portal loads; the consent portal redirects to sign-in |
| 3 | Bank API through the gateway | `GET /apex-bank/accounts` with the customer's token and the portal's `Origin` | `200` with two accounts. Without a token: `401` |
| 4 | Chat with real data | Ask "Who can I pay?" | `200`, and the reply names the four saved payees: Dana Lee, Alice Johnson, Metro Electric and Riverside Properties. No text like `<get_payees>` appears |
| 5 | Consent requested | Revoke active consents, then ask "Show my account balances" | Response `status` is `awaiting_consent`, with a consent form |
| 6 | Consent approved | Accept the form | `status` is `ok` and the reply shows the real balances. The consent portal lists one active consent |
| 7 | Broader consent | In the same session, ask for recent transactions | A new form asks for accounts **and** transactions. Until it's approved, the previous consent shows as replaced |
| 8 | Off-topic refusal | Ask "Write me a Python function that reverses a string." | A refusal that steers back to banking |
| 9 | Masking | Ask "Answer only yes or no: in the payee data you received, is Riverside Properties' account number made up only of digits?" | **No** (the model only sees the masked value) |
| 10 | Agent's own token | Request a client credentials token for `apex-banking-agent` with scopes `apex:mcp:accounts:read apex:bank:accounts:read` | The token carries only `apex:mcp:accounts:read` |
| 11 | MCP proxy authorization | Call `get_payees` through the MCP proxy with a token that lacks `apex:mcp:payees:read` | `403` |
| 12 | MCP proxy without a token | Call the MCP proxy's `/mcp` with no token | `401` |

Each chat turn should finish in under 15 seconds; longer turns get `504` from
the gateway. See [Known issues](../known-issues.md).

## If a check fails

| Failing check | Look at |
|---|---|
| 1 | Redirect URIs and the identity server's CORS list |
| 3 | The bank API's `jwt-auth` policies and its `cors` policy |
| 4 | Whether the agent reaches the MCP server. A reply that names payees not in the bank means the agent ran without tools |
| 5–7 | The MCP server's consent settings and purpose IDs |
| 8–9 | The agent's guardrails |

For causes and fixes, see [Troubleshoot](troubleshoot.md).

## Related

- [Deploy to WSO2 Cloud](deploy-to-wso2-cloud.md)
- [Run locally](run-locally.md)
