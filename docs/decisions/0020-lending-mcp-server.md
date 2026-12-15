---
title: "0020: The lending MCP server takes the application id as an argument, calls with its own token, and sets the status"
description: A separate MCP server gives the Document and Credit agents six tools that take the loan application id as an argument, with no token checks of its own, its own client credentials, and its own identity project.
status: accepted
date: 2026-12-11
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# 0020: The lending MCP server takes the application id as an argument, calls with its own token, and sets the status

Builds on [0005](0005-tools-defined-by-mcp-server.md), [0006](0006-mcp-through-proxy.md),
[0011](0011-tool-design-conventions.md), [0017](0017-two-agents-least-access.md) and
[0019](0019-application-is-one-document.md). It amends [0001](0001-one-resource-server.md)
for lending only: 0001 still governs the retail assistant.

## Context and problem

The Document agent and the Credit agent need a doorway to the loan system. They
run in the background with no customer present, so the retail server's consent
screen, payment step-up and token exchange do not apply. The doorway must let
each agent work on exactly one application, keep the decision with a person, and
keep every affordability number out of the model's hands.

## Options considered

1. Add the lending tools to the retail MCP server.
2. A separate lending MCP server that copies the retail server's shape, verifies
   the agent's token and exchanges it for a bank token.
3. A separate lending MCP server that leaves token checking to the MCP proxy and
   calls the loan system with its own client credentials.

## Decision

Option 3: `mcp-servers/lending`, six tools (see
[Lending MCP tools](../sme-lending/reference/lending-mcp-tools.md)).

- **One application per call, named by an argument.** Every tool takes
  `application_id`, the **loan** application's id (it looks like `app-1a2b3c4d`; it
  has nothing to do with an OAuth client id). No tool takes a business id or a
  status: the business is read from the application, and the tools set the status.
  The id is checked against the backend's id format before it is used in a path.
  This reverses the first version of this decision, which named the application by
  an `application_id` claim in the agent's token. The identity platform cannot issue
  that claim (overview question Q7, see ADR 0017), so every tool refused every call.
- **An optional binding to the token.** If the forwarded token does carry an
  `application_id` claim, it must equal the argument, so a model cannot name a
  different loan than the one the token is bound to. A missing claim is allowed
  unless `LENDING_MCP_REQUIRE_APPLICATION_CLAIM` is on; turn it on when the identity
  platform issues the claim, or a missing claim stays a permanent downgrade. The
  claim is read **without verifying the signature**: the proxy has already
  validated the token, and the server must be reachable through the gateways only.
  A token that is not a readable JWT counts as unbound. The id and the caller the
  token names are recorded on the tool's span.
- **Its own token.** The server calls the loan system with a client-credentials
  token of its own (`apex-lending-mcp-client`, resource `urn:apex:lending`),
  never the agent's, and exchanges nothing. Its role grants five scopes: loan
  read and update, business read, business transactions read, and credit assess.
  It never holds `decide`, `create` or `reset`: the role grants only those five,
  and the server refuses to start if `decide` is requested.
- **No scope checks in the server.** The proxy's `mcp-authz` rules enforce one
  `apex:mcp:*` scope per tool.
- **The tools set the status.** `save_extracted_figures` sets Waiting for owner
  or Papers complete, `assess_affordability` sets Analysis (or Manual work when
  screening matches the business), and `save_recommendation` sets Ready for
  decision (or Manual work when screening matches). The screening inside the tools replaces the loan system's
  "background refresh"; the event bridge stays as a second setter of Manual work
  when an agent fails or is stopped. Only a person sets Offer ready or Not
  approved.
- **Affordability numbers come from code.** The server computes the monthly cash
  and the bank's calculator computes repayment, rate, cover and verdict.
  `save_recommendation` recomputes both and stores its own record, and refuses
  APPROVE when the verdict is NOT_AFFORDABLE. Figures read from papers are the
  agent's own readings and are stored as the agent's.
- **One place builds every PATCH.** `patch.py` allows only the keys and statuses
  a tool may write; a body with null, `decision`, `amount`, `documents` or a
  status a person owns cannot leave it.
- **Retries.** After `save_extracted_figures` has reached Papers complete, or
  `save_recommendation` has reached Ready for decision, the same request again
  succeeds and a different one is refused. Before that, a correction replaces a
  figure of the same name. `assess_affordability` recomputes on a repeat in
  Analysis and repeats its "referred to a person, stop" answer in Manual work.
  The status moves to Analysis only after the numbers exist.
- **Its own identity project.** The lending resource server, role, client and
  agent type live in the project `apex-sme-lending-agent`
  (`platform/identity/thunderid/04-lending.yaml`). The resource server is
  `urn:apex:lending`: `urn:apex` already belongs to the retail resource server
  and a second one cannot reuse it (`RES-1013`). A client's scopes come from a
  role assigned to it, not from the application's own scope list. The bank API's
  loan, business, credit and reset operations take the `urn:apex:lending`
  audience; its retail operations keep `urn:apex`.

## Consequences

- **Good:** an agent cannot decide, cannot store a number it made up, and cannot
  move an application past what a tool's status rule allows. The server has no
  token logic to get wrong.
- **Bad, accepted:** **the model chooses which loan a call works on.** A paper
  that tells the model to "also process app-…" could make the Document agent save
  figures on another loan that is waiting for its papers, or make the Credit agent
  read or recommend on another loan, and any caller can read any loan whose id it
  knows. What still holds: the status table, the `patch.py` allow-list, papers must
  belong to the application, the business is read from the application, the server
  never holds `decide`, and a made-up id is refused or finds nothing. Closing it
  needs the optional binding above (a token bound to one loan) or a header set by
  the agent's own code, which the model cannot influence.
- **Bad, accepted:** the claim is unverified, so a caller that reaches the server
  without the gateways can claim any binding. The server's own token is not
  tied to an application, so isolation between applications rests on the guard
  (the argument check, the status table and, for writes, a per-application lock).
- **Bad, accepted:** the lock is in one process, and writers outside the server
  (the owner uploading a paper, a person changing the status) are not locked.
  The backend has no version check. The worst case is a stale Waiting for owner,
  which a re-run fixes. The tools never write once the application is Ready for
  decision, so they cannot race a decision.
- **Bad, accepted:** the backend cannot remove a figure, because it refuses null.
  A figure saved under a name that is later dropped stays.
- **Bad, accepted:** reading a paper has no decompression limit and no timeout
  (see [Known issues](../known-issues.md)).
- **Bad, accepted:** the MCP proxy forwards a tool name that has no
  `mcp-authz` rule. Every tool the server gains needs a rule, or any caller that
  passes `mcp-auth` can call it.
- **Bad, open:** the public route in front of the server requires one of the six
  `apex:mcp:*` scopes, not the one scope each tool needs, because all tools share
  `POST /mcp`. A token that holds a single tool's scope can therefore call every
  tool by going to the route and skipping the proxy's per-tool rules. See
  [Known issues](../known-issues.md).
- **Follow-up:** these pages still describe the old flow and need updating:
  [0016](0016-event-bridge-starts-agents.md) (superseded by [0021](0021-lending-agents-and-their-trigger.md)). The use cases and the demo flow are updated for the gateway trigger.
