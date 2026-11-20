---
title: "0005: Tools are defined only by the MCP server"
description: The agent builds its tool list from the MCP server's tools/list instead of hand-written wrappers.
status: accepted
date: 2026-11-20
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# 0005: Tools are defined only by the MCP server

## Context and problem

The agent once had hand-written wrappers for each MCP tool. A parameter added on
the server but not to the wrapper could not be passed by the model, which
silently lost data (for example the payment `reason`).

## Options considered

1. Hand-written wrappers kept in step by review.
2. Build the agent's tools from the server's `tools/list` at the start of each
   turn.

## Decision

Option 2. Name, description and input schema come from the server; calls are
forwarded unchanged and validated by the server.

## Consequences

- **Good:** one definition per tool; new tools need no agent change.
- **Bad:** the agent needs the tool list before it can run a turn. If the list
  cannot be fetched, the turn fails rather than running without tools, because a
  model without tools invents tool results.
