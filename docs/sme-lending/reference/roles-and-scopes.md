---
title: SME lending roles and scopes
description: The two portal roles and the scopes each holds, the system scopes that stay with the lending MCP server, and what the agents hold.
audience: [developers, agents]
last_reviewed: 2026-12-21
---

# SME lending roles and scopes

Defined in `platform/identity/thunderid/04-lending.yaml` (the scopes) and `05-lending-portal.yaml` (roles, groups,
people and the web app's client). The resource server is `urn:apex:lending`. Roles go to groups; a person holds one
role. The reasoning is in [ADR 0023](../../decisions/0023-loan-api-ownership-and-roles.md).

## The web app's two roles

| Role | Scopes |
|---|---|
| `apex-lending-role-owner` | `apex:bank:loans:own:create`, `own:read`, `own:add-papers`, `own:accept` |
| `apex-lending-role-officer` | `apex:bank:loans:staff:read`, `staff:edit`, `apex:bank:loans:decide`, `apex:bank:business:read` |

The web app is one public client, `apex-lending-portal-client`. It asks for all of these at sign-in; the identity
server grants only what the person's role allows, so an owner never receives an officer scope. The app picks the
owner or officer area from the token (an `own:` scope means owner, otherwise `staff:read` means officer); the loan API enforces access
regardless.

## System scopes, not for the portal

`apex:bank:loans:create`, `read` and `update` mean access to every application. The lending MCP server's client holds
`read` and `update` (and the business and credit scopes); no portal role grants them.

## The agents

| Identity | Scopes |
|---|---|
| `apex-lending-document-agent` | `apex:mcp:applications:read`, `apex:mcp:documents:read`, `apex:mcp:figures:write` |
| `apex-lending-credit-agent` | `apex:mcp:applications:read`, `apex:mcp:business:read`, `apex:mcp:assessment:run`, `apex:mcp:recommendation:write` |

Neither holds a decide or system scope. The MCP proxy checks each tool's scope; see
[Lending MCP tools](lending-mcp-tools.md).

## Demo people

Owners for each seeded business (`alex.morgan.biz` for GreenLeaf, `priya.nair` for Northside, `marcus.webb` for Harbour)
and one officer (`naomi.whitfield`). All of them sign in with `APEX_LENDING_USER_PASSWORD` from the git-ignored identity env file,
except `alex.morgan.biz`, who is the same person as the retail customer Alex Morgan and uses the retail password,
`APEX_USER_PASSWORD`. The environment's owner chooses both when importing the identity bundle.
