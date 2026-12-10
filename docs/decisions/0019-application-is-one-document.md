---
title: "0019: A loan application is one document, changed with PATCH"
description: The bank backend stores each application as a single record and changes it with one PATCH, instead of a separate endpoint per step.
status: accepted
date: 2026-12-10
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# 0019: A loan application is one document, changed with PATCH

Builds on [0015](0015-loan-system-and-calculator-are-mocks.md).

## Context and problem

The loan system in the bank backend has to store an application together with its
papers, extracted figures, recommendation and decision, and let several callers
move it forward: the owner, the agents (through the MCP server) and the credit
officer. The first sketch gave each step its own endpoint (`figures`,
`recommendation`, `decision`, `accept`, `manual`), plus a status history and a
table of allowed status changes. For a demo backend that is more surface than the
demo needs.

## Options considered

1. One endpoint per step, with status rules and a history.
2. One record per application, changed with a single `PATCH`, with no rules and no
   history.

## Decision

Store each application as one document, as a document database would. The papers
(base64), `checklist`, `figures`, `recommendation` and `decision` live inside it,
and `status` says where it stands. A single `PATCH /applications/{id}` changes it:
simple fields replace, the four objects merge one level deep, and new papers are
added. Whoever does a step sets the status that follows. There are no transition
rules and no history.

The gateway checks scopes per operation, and every change is now one operation,
so it can no longer keep agents away from the decision. The backend keeps one
check: setting `APPROVED` or `DECLINED`, or writing `decision`, needs the
`apex:bank:loans:decide` scope, read from the token the gateway forwards without
re-verifying it. Only the credit officer role holds that scope.

## Consequences

- **Good:** Five endpoints fewer, one record to read, and nothing to keep in step
  between a status table and the data.
- **Good:** The approve and decline step still cannot be taken by an agent.
- **Bad:** Anyone with `apex:bank:loans:update` can set any other status, for
  example an owner could set `PAPERS_COMPLETE`. That is accepted for a demo.
- **Bad:** The decision check depends on the gateway forwarding the token
  (`forwardToken`) and being the only way in. It is not a substitute for the
  gateway's own checks.
- **Bad:** There is no history of who changed what and when, so an audit trail
  would have to come from the gateway and the agent traces.
