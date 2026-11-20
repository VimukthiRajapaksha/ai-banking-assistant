---
title: Scopes and roles
description: Every scope in the identity bundle, who holds it, which hop checks it, and the tokens each hop uses.
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# Scopes and roles

All permissions belong to one ThunderID resource server, `apex-resource-server`,
with identifier `urn:apex` and delimiter `:`. The identity bundle in
`platform/identity/thunderid/` defines them: the resource server in
`01-foundation.yaml`, clients in `02-applications.yaml`, and roles and groups in
`03-users-and-roles.yaml`. To change them, see
[Configure identity](../how-to/configure-identity.md).

## Scopes

| Scope | Meaning | Held by (role → assignee) | Requested by client | Checked by |
|---|---|---|---|---|
| `apex:agent:chat:write` | Send a message to the assistant | Apex Bank Customer → group Apex Bank Customers | `apex-portal-client` | Gateway in front of the agent (`POST /chat`) |
| `apex:agent:chat:read` | Read conversation state | Apex Bank Customer → group Apex Bank Customers | `apex-portal-client` | Not checked |
| `apex:mcp:accounts:read` | Read accounts through the assistant | Apex Bank AI Assistant User → group Apex Bank AI Assistant Users; Apex Bank AI Assistant Agent → agent `apex-banking-agent` | `apex-portal-client`, `apex-banking-agent` | MCP proxy (`get_accounts`); MCP server |
| `apex:mcp:transactions:read` | Read transactions through the assistant | Same as above | Same as above | MCP proxy (`get_transactions`); MCP server |
| `apex:mcp:payees:read` | Read saved payees through the assistant | Same as above | Same as above | MCP proxy (`get_payees`); MCP server |
| `apex:mcp:payments:write` | Make a payment through the assistant | Same as above | Same as above | MCP proxy (`make_payment`); MCP server |
| `apex:bank:accounts:read` | List accounts | Apex Bank Customer → group; Apex Bank MCP Client → app `apex-mcp-client` | `apex-portal-client`, `apex-mcp-client` | Bank API gateway (`/accounts`, `/transactions`) |
| `apex:bank:accounts:balances:read` | Read balances | Same as above | Same as above | Bank API gateway (`/accounts`) |
| `apex:bank:accounts:transactions:read` | Read transaction history | Same as above | Same as above | Bank API gateway (`/transactions`) |
| `apex:bank:payees:read` | List saved payees | Same as above | Same as above | Bank API gateway (`/payees`) |
| `apex:bank:payments:write` | Initiate a payment | Same as above | Same as above | Bank API gateway (`POST /accounts/{accountId}/payments`) |
| `apex:portal:consents:read` | View granted consents | Apex Bank Customer → group | none | Not checked |
| `apex:portal:consents:revoke` | Revoke a granted consent | Apex Bank Customer → group | none | Not checked |

The consent portal uses its own scopes, outside the `urn:apex` resource server.
They are declared through `scopeClaims` on `apex-consent-portal-client`, and its
access token's audience is `urn:apex:consent-portal`:

| Scope | Use |
|---|---|
| `portal:consents:read:self` | Read the signed-in customer's consents |
| `portal:consents:write:self` | Approve, reject or revoke them |
| `portal:elements:read`, `portal:purposes:read` | Read consent elements and purposes |

The consent portal enforces these itself. It calls the consent store with its
own client credentials, scoped to the signed-in customer's subject.

## Roles and groups

| Role | ID | Permissions | Assigned to |
|---|---|---|---|
| Apex Bank Customer | `apex-role-customer` | `apex:bank:*` (all five), `apex:agent:chat:read`, `apex:agent:chat:write`, `apex:portal:consents:read`, `apex:portal:consents:revoke` | Group Apex Bank Customers |
| Apex Bank AI Assistant User | `apex-role-agent` | `apex:mcp:*` (all four) | Group Apex Bank AI Assistant Users |
| Apex Bank MCP Client | `apex-role-mcp` | `apex:bank:*` (all five) | App `apex-mcp-client` |
| Apex Bank AI Assistant Agent | `apex-role-banking-agent` | `apex:mcp:*` (all four) | Agent `apex-banking-agent` |

| Group | Purpose |
|---|---|
| Apex Bank Customers | Every customer. |
| Apex Bank AI Assistant Users | Customers who may use the assistant. Removing a customer from it removes the `apex:mcp:*` scopes from their tokens. |

## Clients

| Client ID | Kind | Grant types | Scopes it may request |
|---|---|---|---|
| `apex-portal-client` | Public SPA | `authorization_code`, `refresh_token` | `openid`, `profile`, `email`, `apex:agent:chat:*`, `apex:bank:*`, `apex:mcp:*` |
| `apex-banking-agent` | Agent (confidential) | `client_credentials`, token exchange | `openid`, `apex:mcp:*` |
| `apex-mcp-client` | Confidential app | `client_credentials`, token exchange | `openid`, `apex:bank:*` |
| `apex-consent-portal-client` | Confidential web app | `authorization_code`, `refresh_token` | `openid`, `profile`, `email`, `portal:*` |
| `apex-security-client` | Embedded app, no OAuth | none | none. Holds the passkey enrolment flow, started with a flow secret. |

## Token chain

A question to the assistant uses these tokens, in order:

| # | Token | Issued to | Grant | Subject (`sub`) | `act` | Audience | Scopes |
|---|---|---|---|---|---|---|---|
| 1 | Customer token | `apex-portal-client` | Authorization code + PKCE | Customer | none | `urn:apex` | `VITE_AUTH__LOGIN_SCOPES`, limited by the customer's roles |
| 2 | Agent actor token | `apex-banking-agent` | Client credentials | Agent | none | `AGENT_IDENTITY__SELF_RESOURCE` (`urn:apex`) | `AGENT_IDENTITY__SELF_SCOPE`, limited by the agent's role |
| 3 | MCP token | `apex-banking-agent` | Token exchange: subject #1, actor #2 | Customer | `{sub: apex-banking-agent}` | `AGENT_MCP__AUDIENCE` (`urn:apex`) | `AGENT_MCP__SCOPES` that #1 also has |
| 4 | MCP actor-chain token | `apex-mcp-client` | Two exchanges from the agent's actor token (`X-Agent-Actor-Token`) | `apex-mcp-client` | `{sub: apex-banking-agent}` | `MCP_OUTBOUND_OAUTH__AUDIENCE` | none |
| 5 | Bank token | `apex-mcp-client` | Token exchange: subject #3, actor #4 | Customer | `{sub: apex-mcp-client, act: {sub: apex-banking-agent}}` | `MCP_OUTBOUND_OAUTH__AUDIENCE` (`urn:apex`) | The calling tool's bank scopes only |

The bank portal uses token #1 directly for its own bank API calls. Its `act` is
empty and its `client_id` is `apex-portal-client`.

### How scopes narrow

- On a token exchange, ThunderID grants the requested scopes that the subject
  token already carries. It never adds scopes.
- ThunderID does not check the acting client's roles or its listed scopes on a
  token exchange. Agent `apex-banking-agent` can exchange token #1 for
  `apex:bank:*` scopes the customer holds. The agent role limits only the
  agent's own client-credentials token (#2). See
  [Security model](../explanation/security-model.md).
- The MCP server narrows token #5 to the scopes in `tools/catalog.py` for the one
  tool being called. A token minted for balances cannot read transactions.

## Checks per hop

| Hop | Who checks | What |
|---|---|---|
| Portal → agent | Gateway | Signature, audience `urn:apex`, `apex:agent:chat:write` on `/chat` |
| Agent → MCP server | MCP proxy | Signature (issuer ThunderID), per-tool scope (`apex:mcp:*`) |
| Agent → MCP server | MCP server | Signature, audience, `MCP_INBOUND_OAUTH__REQUIRED_SCOPES`, per-tool scope, consent |
| MCP server → bank | Bank API gateway | Signature, audience `urn:apex`, per-operation `apex:bank:*` scopes |
| Portal → bank | Bank API gateway | Same as above |

## Related

- [Delegation chain](../explanation/delegation-chain.md)
- [MCP tools](mcp-tools.md)
- [Bank API](bank-api.md)
- [Consent model](consent-model.md)
