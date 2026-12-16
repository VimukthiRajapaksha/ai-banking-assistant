---
title: SME lending screens
description: The screens of the lending web app, what each shows, and which use case and story it serves.
audience: [developers, agents]
last_reviewed: 2026-12-16
---

# SME lending screens

The lending web app (`apps/lending-portal`) has two areas: the owner side and the
credit officer's workbench. One app serves both; the sign-in decides which area a
person sees, from the scopes in their token (a scope under `own:` means owner,
`staff:read` officer), and the loan API enforces access whatever the screen shows. It looks like the
existing Apex portal: the same header, side menu, footer, panels and colour scheme toggle as the retail app, and a
sign-in page with the bank's look. A clickable mockup of every screen below is in
[ui-mockups.html](../assets/ui-mockups.html). It was drawn before the system existed and before the shell was aligned
with the retail app, so some of it shows things the system has no data for (see "What the mockup shows that is not
built") and the landing pages below differ from it. Sign-in is the Identity Platform's page, with a theme and layout of
the lending project's own.

| Screen | Area | Shows | Use case |
|---|---|---|---|
| Home (My applications) | Owner | A welcome, counts of what is open, what needs the owner now (an offer to answer, papers to fix), the owner's applications and where each is, and what to have ready before applying | UC-01 |
| Apply | Owner | Loan details, PDF papers to upload, two consent checkboxes, a note that AI helps and a person decides | UC-01 |
| Status | Owner | Progress steps, the current step in plain words, and a summary of the application with its papers | UC-01, UC-02 |
| Action needed | Owner | Each required paper as received, missing or unreadable, in fixed wording, with one upload for the papers still needed | UC-03 |
| Offer | Owner | Amount, term, rate, monthly repayment, conditions, a note from the officer, Accept (after a confirmation) and Talk to us | UC-07 |
| Accepted | Owner | A confirmation after the owner accepts | UC-07 |
| Not approved | Owner | The reasons the officer wrote, what could help, Talk to us | UC-07 |
| Home (Applications) | Credit officer | Tiles for ready, by hand, in progress and the oldest wait, then the queue by group (ready, do by hand, in progress, decided), each with the agent's suggestion and how long it has waited (a wait over a day is marked) | UC-06 |
| Review | Credit officer | The agent's suggestion and summary (editable), findings with the evidence the agent gave, the calculator's numbers for the term applied for, the papers and figures, and Approve, Decline and Send back | UC-05, UC-06 |

## Rules the screens follow

- Every number on the review screen comes from the credit calculator. The
  screen says so.
- The review screen shows how long the application has been in its current status.
- Approve opens a summary of the full terms. Decline asks for the reasons the
  owner will see. Send back asks for a note to the Credit agent.
- Both areas read status from the loan system. Neither calls an agent.
- The owner is told, on Apply and on the owner's application page, that AI helps and a person decides; the officer's review says
  the same about the numbers. The two lists do not repeat it.

## What was added to the mockup

- **Your loan applications** (owner home): a list, so a returning owner can find an application.
- **Accepted**: a confirmation after the owner accepts an offer.
- **Under review**: owners see one status, `IN_REVIEW`, for analysis, the officer's queue and a referral, so a
  screening match is never revealed.
- **Taking longer than usual**: shown when an agent status lasts over five minutes (nothing retries a stopped agent).

## What the mockup shows that is not built

No data exists for these, so they are not shown: a risk grade, a 12-month chart, deposits by payer, a separate
"background check" step (screening happens inside the assessment and shows as "Screened: no match"), "approve with
changes", an officer limit, "prepared in N minutes", **Save draft**, a type recognised next to a paper at upload, and
calculator numbers for a second term. Papers are PDFs only for now (the Document agent cannot read images).

## What the officer sees, status by status

Only "Ready for decision" can be edited, approved, sent back or declined. "Manual work" (a referral) can only be
declined, with reasons. Every earlier status is read-only, because an edit during analysis would be overwritten. An
officer's edit is kept beside the agent's text and is shown only while the agent's summary is the one it was
written for.

## Open items

- The "usually hours by hand" comparison on the review screen needs a real
  baseline before it is shown to a bank.
