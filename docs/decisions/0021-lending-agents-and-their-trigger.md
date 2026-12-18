---
title: "0021: The lending agents start from a gateway interceptor and the code sets the application id"
description: The Document and Credit agents are two separate services, started by the API gateway's interceptor policy after the loan API answers, with no event bridge and no change to the backend.
status: accepted
date: 2026-12-15
audience: [developers, agents]
last_reviewed: 2026-12-18
---

# 0021: The lending agents start from a gateway interceptor and the code sets the application id

Builds on [0017](0017-two-agents-least-access.md) and [0020](0020-lending-mcp-server.md). It amends
[0016](0016-event-bridge-starts-agents.md): there is no event bridge.

## Context and problem

The agents run for minutes, as background services, and something has to start them when an
application reaches the right status. The loan system, here the bank backend, must not know that
agents exist, and we did not want another service to deploy and maintain for a few lines of routing.

## Options considered

1. An event bridge (ADR 0016): the loan system sends events, the bridge starts agents.
2. The backend starts the agents directly, after a status change.
3. A scheduled task that polls the loan API for work.
4. The customer's browser starts the agent after a successful submit.
5. The API gateway starts the agents, with its `interceptor-service` policy, after the loan API answers.

## Decision

Option 5. The policy is attached to `POST /applications` and `PATCH /applications/{id}`, in the response
phase only. After the loan API answers, the gateway POSTs the response to each agent's internal
`/webhooks/loan-api/handle-response`; the last path segment is fixed by the policy. The agent starts
a task when the response carries an application whose status is one of its trigger statuses
(Document: `SUBMITTED`; Credit: `PAPERS_COMPLETE`, and `ANALYSIS` when no task is running). Every
status change passes the gateway, including the ones the MCP server makes, so the Document agent's
save starts the Credit agent.

- **Two separate agents,** each its own project (`agents/lending-document/`, later
  `agents/lending-credit/`), with the same shape and the same `AGENT_*` variable names. The record of
  the application, and its status, is the only thing they share. The handoff is data, not a message.
- **The webhook route never fails.** It reads the raw body, catches everything, and always answers an
  empty 200: a non-2xx counts as an interceptor failure, and a reply with a body can rewrite the
  response the customer gets. The gateway is told to pass the response through if the call fails.
- **The route has no credential,** because the policy cannot send one, and it is reachable by internal
  address only. A forged call costs one read: the first thing a task does is read the real status by code,
  and it stops there if the status is not a trigger status.
- **The application id is visible to the model and set by code.** The model sees the id in its
  message and as an argument of every tool, as the server defines it. The agent's code overwrites
  the argument with the task's id on every call, logs a security event if the model sent a different
  one, and fails the task at the second. This closes ADR 0020's "the model chooses the loan" risk for
  the agent's own calls. It does not close it for a direct caller of the route.
- **The real outcome is the loan system's status,** read by code after the run, not the model's report.
- **The agent holds three MCP scopes** and nothing else. Its token is its own: client credentials, no
  token exchange, no acting for a customer.
- **A run has limits:** one task per application, a concurrency cap, a tool-call cap and a time limit. The Document agent
  remembers a call that arrives while the application's task is still running, however many arrive, and runs once more
  when the task ends (fixed 18 Dec; the loss was measured on 16 Dec): the loan system changes status before the task has
  finished, so a person who re-uploads quickly would otherwise be ignored. The extra run reads the real status first and
  stops if it is not `SUBMITTED`. The Credit agent keeps dropping such a call, on purpose: its own assessment sets
  `ANALYSIS`, which the gateway sends back to it, and remembering that would make every run trigger itself.
- **The default MCP client** in Pydantic AI (`MCPToolset`, through the `fastmcp` client) is used, not a
  hand-written one. It uses its own HTTP library, `httpx2`, so the token supplier is an `httpx2.Auth`.

## Consequences

- **Good:** no extra service and no change to the backend. A new agent is a new project, a policy
  and an identity.
- **Bad, accepted:** the gateway makes **one attempt** and does not retry. If an agent is down or
  crashes, the application stays where it was and nothing notices. An operator can re-run with
  `POST /tasks`. A rare sweep is the later fix.
- **Bad, accepted:** tasks are in memory, so the agent assumes one replica that does not scale to zero.
- **Bad, accepted:** the policy call sits in the request path, so the customer's submit and the MCP
  server's save each wait for the agent's reply, which is an empty 200 sent at once.
- **Verified on 15 December 2026 (development):** the managed gateway offers `interceptor-service`; a PUT of
  the bank API with the policy on `POST /applications` and `PATCH /applications/{id}` was accepted and
  deployed; the agents' public AMP gateway URLs are reachable from it; the chain ran end to end with a
  real model. The policy sends no credential, so the agents run with endpoint security off and the
  webhook is public (known issues). The in-cluster address was not found.
- **Added by the web app (ADR 0023):** the Document agent is also attached to `POST /applications/{id}/papers`, the
  owner's re-upload, so no operation carries two attachments and the earlier open re-upload gap is closed.
- **Still not verified:** that the policy can be attached twice to one operation, and that an agent's in-cluster
  address is reachable. If a second attachment is not possible, the fallback is a scheduled task that polls the
  loan API and calls the same webhook route; the agents do not change.
- **Bad, open:** the owner's re-upload. The loan API changes a status only when the caller sends it,
  which needs `apex:bank:loans:update`, a scope that lets a caller set nearly any status. It cannot go to
  a customer token, so how a re-upload sets `SUBMITTED` must be solved when the web app is designed.
- **Bad, open:** the public MCP route still lets any one MCP scope call every tool ([Known
  issues](../known-issues.md)).
