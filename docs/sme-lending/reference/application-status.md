---
title: SME lending application status
description: Every status of a loan application, who sets it, what moves it on, and what the owner sees.
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# SME lending application status

The loan system is the single record of an application's status. Every other
page uses these names. Each change is announced as an event, which the event
bridge uses to start the next agent (see [Architecture](../explanation/architecture.md)).

| Status | Set by | Moves on when | Next agent started | The owner sees |
|---|---|---|---|---|
| Draft | Loan system | The owner submits | None | The saved form |
| Submitted | Loan system | The Document agent finishes | Document agent | Checking your papers |
| Waiting for owner | Loan system, from the Document agent's result | The owner uploads corrected papers (back to Submitted) | None | Action needed, with each problem |
| Papers complete | Loan system, from the Document agent's result | The background refresh finishes | None | Checking your papers |
| Analysis | Loan system, after the background refresh finds no match | The Credit agent finishes | Credit agent | Under review |
| Ready for decision | Loan system, from the Credit agent's result | The credit officer decides, or sends back (back to Analysis) | None | Under review |
| Offer ready | Loan system, when the officer approves | The owner accepts | None | The offer |
| Offer accepted | Loan system, when the owner accepts | End of the demo flow | None | Offer accepted |
| Not approved | Loan system, when the officer declines | End of the demo flow | None | Reasons and Talk to us |
| Manual work | Event bridge, after an agent fails or is stopped (retried once) | The credit officer finishes the step by hand | None | Under review |

On the roadmap, not in the demo: On hold for compliance (possible watch-list
match) and Closed (no reply in 14 days).

Only a logged-in person can set Offer ready or Not approved. The API gateway
refuses the call from an agent.
