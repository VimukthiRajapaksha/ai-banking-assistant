---
title: SME lending data model
description: What the loan API stores for an application, who writes each part, and the decision and officer-edit objects.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# SME lending data model

An application is one document in the bank backend's memory (`backends/bank-backend/src/store.js`). Owners see a
trimmed view of it ([Loan API](loan-api.md)).

| Field | Written by | Holds |
|---|---|---|
| `id`, `ownerId`, `businessId` | the backend on create | `ownerId` is the owner's token `sub` (null when a system caller created it) |
| `amount`, `termYears`, `purpose`, `description`, `consent` | the owner on create | what was asked for; both consents are true |
| `status`, `statusSince` | whoever does the step; the backend stamps `statusSince` | [Application status](application-status.md) |
| `documents` | the owner (create, add papers) | id, name, type, size and the file; PDFs only, at most 5,000,000 bytes |
| `checklist` | the Document agent | one entry per required paper: `status` PRESENT, MISSING or UNREADABLE, `documentId`, `note` |
| `figures` | the Document agent | name to `value`, `unit`, `documentId`, `page`, `confidence` |
| `recommendation` | the Credit agent; the officer's edit | see below |
| `decision` | the officer | see below |
| `note` | an agent or an officer | why an application waits or was sent back; cleared when the Credit agent saves |

## `recommendation`

`suggestion` (APPROVE or DECLINE), `summary`, `reasons` (each `point` and `evidence`), `conditions` (a string),
`screening` (`{watchListMatch}`) and `affordability`, which the server calculated and the agent cannot change:
`monthlyCash`, `monthsCovered`, `oneOffExcluded`, `largestSource`, `largestSourcePercent`, `feeCount`,
`monthlyRepayment`, `rate` (a fraction: 0.085 is 8.5%), `cashCover`, `verdict` and `reasonCodes`.

`officerEdit` is added by an officer: `summary`, `conditions`, `at`, `by` and `basedOnSummary`, the agent summary
it was written against. The agent's own text is never overwritten. After a send-back the Credit agent writes a new
`summary`, and the edit no longer matches it, so the app stops showing the edit.

## `decision`

`kind` (APPROVED or DECLINED), `decidedAt` and `decidedBy` (stamped by the backend), and for an approval `terms`
(`amount`, `termYears`, `rate`, `monthlyRepayment`, built by the backend), `conditions` and `note`; for a decline
`reasonsForOwner` and an optional `note`. It is replaced whole, never merged.
