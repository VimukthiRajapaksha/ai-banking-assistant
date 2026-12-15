---
title: SME lending loan API
description: Who may call which loan operation, what each kind of caller sees and may change, and which agent each response starts.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# SME lending loan API

The loan system is `backends/bank-backend`, published on the API gateway as `apex-bank-api`. The hand-written
spec `backends/bank-backend/openapi.yaml` is the source; [Bank API](../../reference/bank-api.md) lists every
operation. This page explains the rules that are not scopes. The decision is in
[ADR 0023](../../decisions/0023-loan-api-ownership-and-roles.md). Status names are in
[Application status](application-status.md); the stored record is in [Data model](data-model.md); the scopes
are in [Roles and scopes](roles-and-scopes.md).

## Three kinds of caller

The backend reads the scopes and the `sub` and `business_id` claims of the token the gateway forwards. A token
that is none of the three is refused (403).

| Caller | Token carries | Sees | May change |
|---|---|---|---|
| Owner (a business owner, in the web app) | a scope under `apex:bank:loans:own:` | only their own applications, in the owner view | nothing by `PATCH`; adds papers and accepts an offer through two operations |
| Staff (a credit officer, in the web app) | a scope under `apex:bank:loans:staff:` | every application in full | an officer's four changes only |
| System (the lending MCP server, tests) | `apex:bank:loans:create`, `read` or `update` | every application in full | whatever the original `PATCH` allows |

If one token mixes kinds, the owner rules apply. A token with a `staff` scope and a system scope gets the staff
rules.

## What an owner can do

| Operation | Rule |
|---|---|
| `POST /applications` | For the business named in the token's `business_id` only. The owner becomes the application's owner. Both consents must be true. |
| `GET /applications`, `GET /applications/{id}` | Their own only; another owner's application reads as 404. |
| `GET /applications/{id}/documents/{docId}` | Their own papers only, as a download. |
| `POST /applications/{id}/papers` | Only while the status is `WAITING_FOR_OWNER`. Adds the papers and sets `SUBMITTED`, which starts the Document agent again. |
| `POST /applications/{id}/acceptance` | Only while the status is `APPROVED`. Sets `ACCEPTED`. |

The owner view carries the amount, term, purpose, description, `statusSince`, the papers (id, name, type, size),
what to fix while waiting for papers, and, once decided, the decision's `kind`, `terms`, `conditions`, `note` and
`reasonsForOwner`. It never carries the recommendation, figures, checklist, screening result or any agent note.
`ANALYSIS`, `READY_FOR_DECISION` and `MANUAL_WORK` all show as `IN_REVIEW`, so an owner cannot tell a referral from
an ordinary review.

## What an officer can do

Through `PATCH /applications/{id}`, each from the status shown. Anything else is 403 (409 for the wrong status).

| Change | Body | From |
|---|---|---|
| Edit the recommendation | `{recommendation: {officerEdit: {summary?, conditions?}}}` | Ready for decision |
| Send back | `{status: "ANALYSIS", note}` | Ready for decision |
| Approve (needs `apex:bank:loans:decide`) | `{status: "APPROVED", decision?: {conditions?, note?}}` | Ready for decision |
| Decline (needs `apex:bank:loans:decide`) | `{status: "DECLINED", decision: {reasonsForOwner, note?}}` | Ready for decision or Manual work |

The backend builds an approval's terms from the application and the stored assessment, stamps who decided and
when, stamps the edit, and replaces `decision` whole. Nobody can decide on their own application. An officer's
edit is stored beside the agent's text as `recommendation.officerEdit` with the agent summary it was based on;
the app shows it only while that summary is still current.

## What starts an agent

The gateway's interceptor policy posts a successful response to an agent
([ADR 0021](../../decisions/0021-lending-agents-and-their-trigger.md)). `POST /applications` and
`POST /applications/{id}/papers` start the Document agent (status `SUBMITTED`); `PATCH /applications/{id}` starts
the Credit agent (status `PAPERS_COMPLETE`, or `ANALYSIS` after a send-back). Owner responses never carry a
status that starts the Credit agent, because the internal statuses are folded into `IN_REVIEW`.

## Credit calculator and business records

`POST /credit/assessment`, `GET /businesses/{id}` and `GET /businesses/{id}/transactions` are unchanged; an
officer's token carries `apex:bank:business:read`, an owner's does not.
