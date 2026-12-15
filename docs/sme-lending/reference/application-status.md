---
title: SME lending application status
description: Every status of a loan application, who sets it, what moves it on, and what the owner sees.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# SME lending application status

The loan system is the single record of an application's status. Every other
page uses these names. Every change passes the API gateway, which calls the
next agent's webhook with the response (see [Architecture](../explanation/architecture.md)).

| Status | Set by | Moves on when | Next agent started | The owner sees |
|---|---|---|---|---|
| Submitted | Loan system | The Document agent finishes | Document agent | We have your application. We're checking your papers |
| Waiting for owner | Lending MCP server (`save_extracted_figures`), when a required paper is missing or unreadable | The owner uploads corrected papers (back to Submitted) | None | Action needed, with each problem |
| Papers complete | Lending MCP server (`save_extracted_figures`), when every required paper is present | The Credit agent's assessment runs, or screening matches the business (Manual work) | Credit agent | Checking your papers |
| Analysis | Lending MCP server (`assess_affordability`), once it has calculated affordability | The Credit agent saves its recommendation | Credit agent, only when the officer sends the application back | Under review |
| Ready for decision | Lending MCP server (`save_recommendation`) | The credit officer decides, or sends back (back to Analysis) | None | Under review |
| Offer ready | Loan system, when the officer approves | The owner accepts | None | The offer |
| Offer accepted | Loan system, when the owner accepts | End of the demo flow | None | Offer accepted |
| Not approved | Loan system, when the officer declines | End of the demo flow | None | Reasons and Talk to us |
| Manual work | Lending MCP server, when screening matches the business; an operator, when an agent cannot do its work | The credit officer finishes the step by hand | None | Under review |

On the roadmap, not in the demo: Closed (no reply in 14 days). A watch-list
match is not a separate status in the demo: the lending MCP server moves the
application to Manual work, and the Credit agent is told to stop.

Only a logged-in person can set Offer ready or Not approved. The API gateway
refuses the call from an agent, and the lending MCP server never asks for it.
The tools that set the other statuses are in [Lending MCP tools](lending-mcp-tools.md).

## What an owner sees

An owner never sees the internal statuses. The loan API shows Analysis, Ready for decision and Manual work to an owner as `IN_REVIEW`, worded "Under review", so a screening match is never revealed (see [Loan API](loan-api.md)). The other statuses are shown as above.
