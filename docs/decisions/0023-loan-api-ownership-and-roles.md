---
title: "0023: The loan API knows who owns an application, and the portal has its own roles and scopes"
description: The loan API tells owners, officers and system callers apart by scope, shows owners only their own applications in a trimmed view, and limits what an officer may change and from which status.
status: accepted
date: 2026-12-15
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# 0023: The loan API knows who owns an application, and the portal has its own roles and scopes

## Context

The loan API stands in for a bank's loan system and checked only scopes at the gateway, plus one rule in
code: `apex:bank:loans:decide` for approving or declining. It had no idea whose application was whose. A web
app puts a person's token in a browser, so with `loans:read` a signed-in owner could list every application
(recommendations and papers included), and with `loans:update` could set nearly any status and rewrite the
agents' figures and recommendation. Hiding things in the screens is not a control. The earlier idea, "a token
with `loans:create` is an owner", fails open: a public sign-in client lets the browser choose the scopes it
asks for.

## Decision

- **Two new roles with their own scopes** (`apex-lending-role-owner` and `apex-lending-role-officer`). The
  owner scopes are `apex:bank:loans:own:create`, `own:read`, `own:add-papers` and `own:accept`; the officer
  scopes are `apex:bank:loans:staff:read` and `staff:edit`, plus the existing `decide` and `business:read`
  (their meaning is unchanged). The system scopes `loans:create|read|update` keep meaning "system access"
  for the lending MCP server; the portal never gets them.
- **Three kinds of caller, and "none of them" is refused.** The backend reads the scope claim of the token
  the gateway forwarded: owner, staff, system. An owner scope wins over any other scope in the same token. An
  owner token needs a `sub`. A token-less caller is a system caller only when
  `BANK_BACKEND_ALLOW_NO_TOKEN=true` and the service listens on a loopback address.
- **Owners see only their own applications**, in an owner view that never carries the recommendation,
  figures, checklist, screening or the agents' notes, and shows ANALYSIS, READY_FOR_DECISION and MANUAL_WORK
  as `IN_REVIEW` (a status that starts no agent). An application can only be created for the business named
  in the token's `business_id`.
- **Owners change an application through two narrow operations**, not `PATCH`: `POST /applications/{id}/papers`
  (while it waits for papers; sets SUBMITTED, which starts the Document agent again) and
  `POST /applications/{id}/acceptance` (while it is approved).
- **Officers may only:** edit the recommendation's `officerEdit` (kept beside the agent's text), send back with a
  note, approve, or decline, each from the right status. The backend builds the approval's terms and stamps
  who decided and when; nobody decides their own application.
- **System callers keep the original rules for what they may change** (the MCP server and the agents are unchanged in what they send), with four tightenings that apply to everyone: papers are PDFs only, the size cap is 5,000,000 bytes, `statusSince` is stamped when the status changes, and the backend stamps who decided on any `decision`.
- **Papers are PDFs only**, 5,000,000 bytes at most (the MCP server's limit), checked by their first bytes,
  and are served as attachments with `nosniff`.

## Consequences

- **Deployment order matters.** The backend now refuses any loan request that arrives without a forwarded token (a system caller included), where it used to answer one without a token. Today the bank API's `jwt-auth` sets `forwardToken` only on `PATCH /applications/{id}`, so a backend deployed on its own would break the lending MCP server's reads. The gateway change (`forwardToken: true` on every loan operation, plan 6.2) goes out before or with the backend.

- **Good:** a browser token cannot read another business's file, fake the agents' output, or approve what was
  never analysed. The re-upload now has a safe path, closing the gap recorded in
  [ADR 0021](0021-lending-agents-and-their-trigger.md).
- **Bad, accepted:** the rules trust an unverified token because the gateway is the only way in. The backend's
  own host must not answer; the deployment checks it.
- **Bad, accepted:** a system token can still PATCH any status (no transition rules). Only the lending MCP
  server's client holds one.
- **Bad, accepted:** images are not accepted until there is OCR.
- **Follow-up (step 1b):** `openapi.yaml`, the scope definitions in `04-lending.yaml`, the tool description of
  `get_application`, and the roles in `05-lending-portal.yaml`.
