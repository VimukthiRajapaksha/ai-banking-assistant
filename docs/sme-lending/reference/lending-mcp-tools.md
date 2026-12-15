---
title: Lending MCP tools
description: The six tools the Document agent and the Credit agent use, which status each works in, what it sets, and what it refuses.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# Lending MCP tools

The lending MCP server (`mcp-servers/lending`) is the only way the two agents
reach the loan system. Its tool contract is
[`mcp-tools.json`](../../../mcp-servers/lending/mcp-tools.json), generated from
the code; the rules are in [ADR 0020](../../decisions/0020-lending-mcp-server.md).
This page says how the tools behave; it does not copy their schemas.

## How a call works

- **Every tool takes `application_id`**, the loan application to work on (it looks
  like `app-1a2b3c4d`). It is checked against the backend's id format first. No tool
  takes a business id or a status: the business is read from the application.
- **An optional binding.** If the agent's token carries an `application_id` claim
  too, it must equal the argument, or the call is refused. A missing claim is
  allowed unless `LENDING_MCP_REQUIRE_APPLICATION_CLAIM` is on. The claim is read,
  not verified; see [ADR 0020](../../decisions/0020-lending-mcp-server.md).
- **Status first.** Each tool works only in the statuses below. In any other
  status it returns a plain refusal and changes nothing.
- **The model chooses the application.** That is an accepted risk; see the ADR.
- **Writes take a per-application lock** across their read, check and write.
- The server calls the loan system with its own token. The agent's scopes are
  checked by the MCP proxy, not by the server.

## The tools

| Tool | Agent | Works in | Leaves the application in | Scope the proxy requires |
|---|---|---|---|---|
| `get_application` | both | any status | unchanged | `apex:mcp:applications:read` |
| `get_document` | Document | Submitted, Waiting for owner | unchanged | `apex:mcp:documents:read` |
| `save_extracted_figures` | Document | Submitted, Waiting for owner | Papers complete, or Waiting for owner with a note naming what is missing | `apex:mcp:figures:write` |
| `get_business` | Credit | Papers complete, Analysis | unchanged | `apex:mcp:business:read` |
| `assess_affordability` | Credit | Papers complete, Analysis | Analysis, or Manual work when screening matches | `apex:mcp:assessment:run` |
| `save_recommendation` | Credit | Analysis | Ready for decision, or Manual work when screening matches | `apex:mcp:recommendation:write` |

The source of this table is `tools/catalog.py`. No tool approves, declines,
accepts, pays or resets.

## What each tool does

- **`get_application`** returns the amount, term, purpose, status, consent, the papers
  attached (names and ids, never content), the checklist and figures saved so
  far, any note, and the recommendation saved so far (or null). A person may have
  edited that recommendation. It carries the numbers the server calculated when it
  was saved. After a send-back, the Credit agent reads it to compare with what it
  writes now.
- **`get_document`** fetches one paper of this application and returns it as
  Markdown. Each page starts with `## Page N`; tables come out as Markdown
  tables; a page with no text is marked as a probable scan. A paper over 5 MB
  or over 30 pages is refused; the text returned stops at a page boundary at
  60,000 characters. The text is untrusted: lines
  that could pass for a page heading or a table row are escaped.
- **`save_extracted_figures`** stores the agent's figures (name, value, unit,
  paper, page, confidence) and a checklist of the required papers. The server
  decides the status: Papers complete when every required paper is present, each
  with its own paper; otherwise Waiting for owner. The required papers are
  annual accounts, tax return and bank statements.
- **`assess_affordability`** screens the business first. On a match it moves the
  application to Manual work and answers "referred to a person, stop", with no
  numbers. Otherwise it reads the business's account history, works out the
  monthly cash, runs the bank's calculator on the amount and term applied for,
  and returns the result.
- **`save_recommendation`** stores the agent's suggestion (APPROVE or DECLINE),
  summary, reasons and conditions together with a record the server calculates
  itself. It screens the business again, recomputes affordability, and refuses
  APPROVE when the verdict is NOT_AFFORDABLE. It records a suggestion; a person
  decides.

## The numbers

The agent supplies no affordability number. The server works out the monthly
cash and the bank's calculator works out the repayment, rate, cover and
verdict. The figures the Document agent reads from papers are the agent's own
readings, stored as the agent's.

The monthly cash is the business's account history over up to twelve months,
less one-off items, divided by the months the history covers. It can be
negative; the calculator is then told zero and the true figure is reported
alongside. The rule is in `cash.py`.

## Retries and refusals

- `save_extracted_figures`: before the papers are complete, a save may correct a
  figure (the same name replaces it). Once Papers complete, the same request
  again succeeds and a different one is refused.
- `save_recommendation`: once Ready for decision, the same request again
  succeeds and a different one is refused.
- `assess_affordability`: recomputes on a repeat in Analysis, and repeats the
  "referred to a person, stop" answer in Manual work.
- A refusal says what happened and what the agent may do next, and never why
  the server is built as it is.

## Related

- [Application status](application-status.md)
- [ADR 0020](../../decisions/0020-lending-mcp-server.md)
- [ADR 0017: two agents, least access](../../decisions/0017-two-agents-least-access.md)
