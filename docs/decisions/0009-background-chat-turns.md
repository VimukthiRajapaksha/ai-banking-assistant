---
title: "0009: Run chat turns in the background when the client asks"
description: POST /chat with Prefer respond-async returns 202 and the client polls, so a turn can outlast a gateway's route timeout.
status: accepted
date: 2026-11-25
audience: [developers, agents]
last_reviewed: 2026-11-25
---

# 0009: Run chat turns in the background when the client asks

## Context and problem

A chat turn makes several model and tool calls, and on WSO2 Cloud each tool call
passes through two gateways. Turns take 10–20 seconds, longer when the customer
approves a consent that unlocks several tools. The API gateway cuts any request
at about 15 seconds with `504`, and REST APIs there have no setting to raise it
(reported as wso2-enterprise/wso2cloud#3112). In the browser, the `504` arrives
without CORS headers and shows only as a network error.

## Options considered

1. Wait for a configurable gateway timeout.
2. Stream the reply (server-sent events). The limit applies to the whole
   request, so a stream is cut at the same point.
3. Remove a gateway hop (call the MCP server without the MCP proxy). Saves time
   per tool call but loses per-tool scope checks, and may not be enough.
4. Run the turn in the background: `POST /chat` returns `202` with a turn id,
   and the client polls `GET /chat/turns/{turn_id}`.

## Decision

Option 4, opt-in with `Prefer: respond-async` (RFC 7240). Without the header,
`/chat` is unchanged. The portal sends the header and polls every 1.5 seconds.

## Consequences

- **Good:** no request lasts longer than a few seconds, whatever the turn takes.
- **Good:** reversible. When the gateway timeout can be raised, revert the
  portal's polling commit; the agent keeps both modes.
- **Bad:** up to one poll interval of extra delay per turn, and a few more
  requests through the gateway.
- **Bad:** turn state lives in the agent's memory, so the agent must run as a
  single replica (as sessions already require).
