---
title: "0002: The MCP server records consent approvals"
description: The customer's approval is relayed through the agent to the MCP server, which marks the consent approved.
status: accepted
date: 2026-11-20
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# 0002: The MCP server records consent approvals

## Context and problem

When a tool needs consent, the customer must approve it. The portal used to call
the consent service directly, under the customer's own identity. That coupled the
portal to the consent API: its headers, its organisation context, and finding the
right pending consent for the customer.

## Options considered

1. The portal approves the consent directly with the consent service.
2. The consent service hosts an approval page; the portal redirects to it.
3. The portal relays the answer through the agent to the MCP server, which
   records the approval.

## Decision

Option 3. The approval travels with the resumed tool call, and the MCP server
marks the consent approved. Every approval and decline is written to a dedicated
audit log.

## Consequences

- **Good:** the portal knows nothing about the consent service; one approval
  resumes the turn directly.
- **Good:** prompt injection cannot forge an approval. The prompt never enters
  the model's context, and no tool argument reaches the approval.
- **Bad:** the agent is trusted to relay the answer honestly, and the MCP server
  to record it. A compromised agent process or MCP server could approve on the
  customer's behalf. Option 2 would remove that trust at the cost of a redirect.
