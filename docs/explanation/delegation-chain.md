---
title: Delegation chain
description: How the customer's identity travels from the portal through the agent and the MCP server to the bank, and why it is built that way.
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# Delegation chain

Every request the assistant makes on the customer's behalf carries the
customer's identity. No component calls the bank as itself. This page explains
how that identity is passed from hop to hop, and what each hop adds.

## The idea

The assistant uses OAuth 2.0 Token Exchange
([RFC 8693](https://www.rfc-editor.org/rfc/rfc8693)). At each hop, the caller
trades the token it received for a new one that:

- keeps the customer as the **subject** (`sub`);
- names the caller as the **actor** in the `act` claim, nesting earlier actors;
- carries only the scopes the next hop needs.

The bank therefore receives a token that says "customer *C*, acted for by the
MCP server, acted for by the agent". It can log and check the whole chain.

## The four tokens

| # | Token | Requested by | Subject | `act` | Scopes (examples) |
|---|---|---|---|---|---|
| 1 | Customer token | Bank portal (sign-in) | Customer | — | Chat, bank reads, MCP tools — whatever the customer's roles allow |
| 2 | Agent actor token | Agent (`client_credentials`) | Agent | — | MCP scopes only (from the agent's role) |
| 3 | MCP token | Agent (token exchange of #1, actor #2) | Customer | `{sub: agent}` | `apex:mcp:*` |
| 4 | Bank token | MCP server (token exchange of #3, with its own actor token) | Customer | `{sub: mcp-server, act: {sub: agent}}` | `apex:bank:*` |

All four tokens are for one resource server, `urn:apex`, so the identity
provider can narrow scopes at each exchange. The reasons are in
[ADR 0001](../decisions/0001-one-resource-server.md).

## How the nested chain is built

A plain second exchange *replaces* `act` instead of nesting it, which would drop
the agent from the bank token. To keep it:

1. The agent forwards its actor token (#2) to the MCP server in the
   `X-Agent-Actor-Token` header.
2. The MCP server first mints an actor token for itself, with the agent as its
   actor.
3. It uses that as the actor token in the exchange for the bank token (#4). The
   identity provider copies the actor token's own `act` claim into `act.act`.

If the header is missing, the chain degrades to a single `act` level instead of
failing.

## Who checks what

| Hop | Checks |
|---|---|
| Gateway → agent | Signature, issuer, audience `urn:apex`, chat scope |
| MCP proxy → MCP server | Signature, issuer, the scope each tool needs |
| MCP server | Signature, issuer, audience, scope; consent for reads; step-up for payments |
| Gateway → bank | Signature, issuer, audience, the scope each operation needs |

The full matrix is in [Scopes and roles](../reference/scopes-and-roles.md).

## What the agent's own role does, and does not, limit

The agent has an identity role that grants only the four MCP scopes. That role
limits tokens the agent requests **for itself** (#2). It does **not** limit what
the agent can obtain by exchanging the customer's token: on exchange, the
identity provider grants any requested scope the customer's token also holds,
without consulting the actor's roles. See
[Security model](security-model.md#accepted-risks).

## Related

- [Consent](consent.md): what the customer approved, checked on top of scopes.
- [Payment step-up](payment-step-up.md): the extra proof a payment needs.
