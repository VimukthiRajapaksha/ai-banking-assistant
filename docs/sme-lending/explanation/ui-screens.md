---
title: SME lending screens
description: The seven screens of the lending web app, what each shows, and which use case and story it serves.
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# SME lending screens

The lending web app has two areas: the owner side and the credit officer's
workbench. It looks like the existing Apex portal. A clickable mockup of every
screen below is in [ui-mockups.html](../assets/ui-mockups.html). Sign-in is the
Identity Platform's own page and has no mockup.

| Screen | Area | Shows | Use case |
|---|---|---|---|
| Apply | Owner | Loan details, uploaded papers with the type the agent recognised, consent checkboxes, a note that AI helps and a person decides | UC-01 |
| Status | Owner | Progress steps, the current step, and a summary of the application | UC-01, UC-02 |
| Action needed | Owner | A banner listing each problem in plain words, with an upload button for each | UC-03 |
| Offer | Owner | Amount, term, rate, monthly repayment, conditions, why the term changed, Accept and Talk to us | UC-07 |
| Not approved | Owner | Plain-language reasons, what could help, Talk to us | UC-07 |
| Queue | Credit officer | Applications by state, each with the agent's recommendation and the waiting time | UC-06 |
| Review | Credit officer | Agent findings with evidence links, calculator numbers for each term, an editable recommendation, the papers, and Approve, Decline and Send back | UC-05, UC-06 |

## Rules the screens follow

- Every number on the review screen comes from the credit calculator. The
  screen says so.
- The review screen shows how long the agents took to prepare the file.
- Approve opens a summary of the full terms. Decline asks for the reasons the
  owner will see. Send back asks for a note to the Credit agent.
- Both areas read status from the loan system. Neither calls an agent.
- The owner is told that AI helped prepare the review and a person decided.

## Open items

- The "usually hours by hand" comparison on the review screen needs a real
  baseline before it is shown to a bank.
