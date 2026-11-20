---
title: "0008: Accept that the agent can exchange for bank scopes"
description: The agent can obtain bank-scoped tokens by exchange; a gateway restriction was considered and deferred.
status: accepted
date: 2026-11-20
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# 0008: Accept that the agent can exchange for bank scopes

## Context and problem

On token exchange, the identity provider grants any requested scope the
customer's token holds, without consulting the acting agent's roles. The agent
could therefore exchange for a bank token and call the bank directly, skipping
the MCP server's consent and step-up. The agent's role limits only tokens it
requests for itself.

## Options considered

1. Require, at the bank gateway, that a bank token's `client_id` is the MCP
   server (or the portal for reads, never for payments).
2. Check the `act` chain in the bank itself.
3. Ask the identity provider to intersect exchanged scopes with the actor's
   roles.
4. Accept the risk for now.

## Decision

Option 4, for now. The agent is a constrained, monitored component, and the
gateway rule (option 1) is ready to apply when needed.

## Consequences

- **Bad:** a compromised agent process could read data without consent or pay
  without step-up.
- **Good:** no allow-list to maintain yet.
