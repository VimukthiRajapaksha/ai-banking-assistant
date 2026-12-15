---
title: "0022: The Credit agent recommends from the server's numbers and holds four scopes"
description: The Credit agent is the Document agent's twin with four tools, its own trigger statuses and tighter limits, behind a route that only the MCP proxy may reach.
status: accepted
date: 2026-12-15
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# 0022: The Credit agent recommends from the server's numbers and holds four scopes

## Context

[ADR 0021](0021-lending-agents-and-their-trigger.md) fixed how the lending agents start and how the
application id is pinned. The Credit agent is the second agent. It reads an application whose papers
are complete, checks the business, runs the bank's calculator and saves a recommendation for the
credit officer. Only a person decides.

## Decision

- **A twin, not a shared package.** `agents/lending-credit/` is a copy of the Document agent with its
  own prompt, allow-list, result model, identity and defaults. `identity.py` and `__init__.py` are identical apart from the package name, and `server.py` and
  `settings.py` differ only in defaults and the run limits; a fix in one is applied to
  the other, and the review step compares them.
- **Four tools and four scopes:** `get_application`, `get_business`, `assess_affordability`,
  `save_recommendation`, with `apex:mcp:applications:read`, `business:read`, `assessment:run` and
  `recommendation:write`. It has no paper tool and no `figures:write`, so it never reads a paper and
  cannot rewrite what the Document agent recorded. It holds no `decide`, `create` or `loans:update`
  scope.
- **The separation rests on three things, not on scopes alone:** the agent's allow-list (`pin`), the
  server's status table (the paper tools work only in Submitted and Waiting for owner;
  `save_recommendation` only in Analysis), and the MCP proxy's per-tool `mcp-authz` rules behind a
  lending route that only the proxy can reach. The route requires an API key that only the proxy sends
  (deploy how-to, step 9); a direct call without it gets 401 (checked on 15 December 2026).
- **Trigger:** the gateway calls the Credit agent on `PATCH /applications/{id}` and the Document agent
  on `POST /applications` and `POST /applications/{id}/papers` (the owner's re-upload, ADR 0023), so no operation carries two attachments. The Credit agent starts on
  `PAPERS_COMPLETE`, and on `ANALYSIS` when no task is running (a send-back or an operator re-run). Its
  own move to `ANALYSIS` returns through the gateway while the task runs and is ignored, because one
  task runs per application. Each attachment sets `passthroughOnError` so an agent that is down never
  fails a save.
- **The numbers are the server's.** `assess_affordability` and `save_recommendation` calculate through
  the bank's calculator and store their own numbers beside the model's words, and the server refuses
  an approval the calculator calls not affordable. The prompt tells the model to quote numbers exactly
  as returned. There is no number audit: it would flag almost every run (8.5% against 0.085, rounding,
  derived figures).
- **`get_application` shows the stored recommendation** (with the server's numbers) so that, after a
  send-back, the agent can compare. A new save in Analysis replaces the stored one and clears the note.
- **Tighter limits than the Document agent:** 10 tool calls, 200,000 tokens, 600 seconds, and three
  runs per application per hour for gateway triggers (an operator's re-run is not held to it). Token use
  is logged per task.
- **The real outcome is the loan status**, read by code: `READY_FOR_DECISION`, `MANUAL_WORK`, or a
  warning when the application is still in `PAPERS_COMPLETE` or `ANALYSIS`.
- **The model** is `claude-haiku-4-5-20251001` by default, set from `AGENT_LLM__MODEL`.

## Consequences

- **Good:** the agent that does the analysis cannot read a paper, change a figure or decide a loan; every
  number in a recommendation is the server's.
- **Bad, accepted:** text from outside still reaches the model (second-order text from the Document
  agent's notes, the business name, an officer's note); the prompt and the server's refusals bound the
  harm to a misleading recommendation a person reads.
- **Bad, accepted:** a run can end without a recommendation (the model stops early, or the business has
  no history) and nothing retries it; an operator re-runs it.
- **Bad, open:** a send-back has no officer identity or route yet, and a note written during a run is
  cleared by the save (known issues).
- **Bad, accepted:** the route's protection is one shared key; whoever holds it and a token with one tool's
  scope can call every tool (known issues).
