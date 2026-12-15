---
title: SME lending use cases
description: The use cases of the SME loan demo, with actors, rules and the happy and alternative flows.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# SME lending demo: use cases

Format: Inflectra use case template, in plain English. Happy flow first, then
what happens when something goes differently.

## Actors

| Actor | Who or what |
|---|---|
| SME owner | Owner and director of a small business that already banks with Apex |
| Credit officer | Bank employee who checks the agents' work and decides. Approval limit $500,000 |
| Bank admin | Bank employee who watches the AI agents and can stop them |
| Document agent | AI agent that reads and checks the uploaded papers |
| Credit agent | AI agent that does the credit analyst's investigation and recommends |
| Loan system | The bank's existing system: stores each application and its status (mocked) |
| Credit calculator | The bank's existing credit engine: works out every number (mocked) |
| API gateway (interceptor policy) | Calls the right agent's webhook with each loan API response |
| Lending MCP server | The only way the agents reach bank data |

## Rules that apply to every use case

The design rules are in [Architecture](../explanation/architecture.md): the web
app never calls an agent, agents reach data only through the Lending MCP server,
every number comes from the credit calculator, and only a person decides.
Status names are in [Application status](../reference/application-status.md).

## Summary

| ID | Name | Main actor | Starts when |
|---|---|---|---|
| UC-01 | Apply for a loan | SME owner | The owner opens the loan page |
| UC-02 | Check the application papers | Document agent | Status changes to Submitted |
| UC-03 | Fix missing or unclear papers | SME owner | Status changes to Waiting for owner |
| UC-04 | Refresh the background check | Loan system | Status changes to Papers complete |
| UC-05 | Analyse the loan and recommend | Credit agent | Status changes to Analysis |
| UC-06 | Review and decide | Credit officer | Status changes to Ready for decision |
| UC-07 | See the decision | SME owner | The credit officer decides |
| UC-08 | Watch and stop an agent | Bank admin | The admin opens the Agent Platform console, or an alert fires |

## UC-01 Apply for a loan

- **Goal:** The SME owner sends a complete loan request without visiting a branch.
- **Before:** The owner is an existing business customer with a login.
- **Steps:**
  1. The owner logs in to the lending web app.
  2. The owner opens "Apply for a business loan" and enters the amount, term and purpose.
  3. The owner uploads the papers: two years of accounts, the latest tax return and six months of bank statements.
  4. The owner agrees, on one consent screen, that the bank may use their accounting and transaction data for this loan.
  5. The owner submits.
  6. The loan system saves the application as Submitted. The owner sees a reference number and "Checking your papers".
- **If the owner leaves halfway:** the form is kept as a draft.
- **If the owner does not consent:** the form cannot be submitted, and the screen says why the data is needed.
- **After:** the loan system announces "Submitted".

## UC-02 Check the application papers

- **Goal:** The credit officer gets clean figures from the papers without typing them in.
- **Before:** Status is Submitted.
- **Steps:**
  1. The API gateway calls the Document agent's webhook with the loan API's response. The agent checks that the status is Submitted.
  2. The agent fetches the papers through the Lending MCP server.
  3. The agent works out what each paper is.
  4. The agent pulls out the key figures (revenue, profit, debts), each with a page reference and a confidence level.
  5. The agent checks the papers against the loan system's checklist.
  6. The agent sends its results through the MCP server. The loan system saves them and sets the status to Papers complete.
- **If something is missing, unreadable or does not match:** the agent lists exactly what and why. The loan system sets the status to Waiting for owner (UC-03).
- **If the agent fails or is stopped:** the application stays as it was and an operator re-runs the agent. There is no automatic retry yet (see [Known issues](../../known-issues.md)).
- **After:** the figures, with page links, are saved on the application.

## UC-03 Fix missing or unclear papers

- **Goal:** The SME owner knows exactly what to fix and fixes it in one go.
- **Before:** Status is Waiting for owner.
- **Steps:**
  1. The owner sees an "Action needed" banner in the web app.
  2. The banner lists each problem in plain words.
  3. The owner uploads the corrected papers.
  4. The loan system sets the status back to Submitted, and UC-02 runs again.
- **If the owner does not respond in 14 days:** the application closes and the owner can reopen it (roadmap, not in the demo).
- **After:** the papers are checked again.

## UC-04 Refresh the background check

- **Goal:** Confirm that nothing has changed since the business became a customer.
- **Before:** Status is Papers complete.
- **Steps:**
  1. The loan system checks the date of the customer record and the watch list, using fixed rules with no AI.
  2. Nothing is found. The loan system records "Checks refreshed, no matches" and sets the status to Analysis.
- **If there may be a match:** the application is held for a compliance officer (roadmap). The owner sees only "Under review".
- **After:** a green tick is shown on the application.

## UC-05 Analyse the loan and recommend

- **Goal:** The credit officer gets a ready-made credit file that would take an analyst hours to prepare.
- **Before:** Status is Analysis and the owner's consent is valid.
- **Steps:**
  1. The API gateway calls the Credit agent's webhook with the loan API's response. The agent starts when the status is Papers complete, or Analysis after a send-back.
  2. The agent fetches the application, the extracted figures and 12 months of transactions through the Lending MCP server. The MCP server checks the owner's consent first.
  3. The agent compares claimed figures with real bank activity, for example claimed revenue with actual deposits.
  4. The agent looks for patterns: regular income, seasonal dips, dependence on one customer, bounced payments, large one-off payments.
  5. The agent proposes adjustments, each with a reason, for example removing a one-off equipment sale from income.
  6. The agent asks the credit calculator, through the MCP server, for affordability and rate. It may ask more than once, for example for 5 years and then 7 years.
  7. The agent writes a recommendation (approve, decline, or approve with changes) and any conditions. Every claim links to its source page, transaction or calculator result.
  8. The agent sends the file through the MCP server. The loan system saves it and sets the status to Ready for decision.
- **If figures conflict and cannot be resolved:** the agent says so plainly instead of guessing.
- **If the credit calculator does not answer:** the agent tries again once, then the case goes to the credit officer as "Analyse by hand".
- **If consent was withdrawn:** the MCP server refuses the transactions and the application is paused.
- **After:** the recommendation and its evidence are saved.

## UC-06 Review and decide

- **Goal:** The credit officer makes a sound decision in minutes, not hours.
- **Before:** Status is Ready for decision.
- **Steps:**
  1. The credit officer opens the application from their queue.
  2. The officer sees the agent's findings, the calculator's numbers and the recommendation, with evidence links, on one screen.
  3. The officer opens any link to check it against the source.
  4. The officer accepts or edits the recommendation. Edits are saved next to the agent's version.
  5. The officer approves or declines and confirms the terms shown in a summary dialog. A decline needs the reasons the owner will see.
  6. The loan system checks the amount is within the officer's limit and records the decision.
- **If the officer is not satisfied:** the officer sends the application back with a note, for example "Check the March payments". The status returns to Analysis and the Credit agent runs again (UC-05).
- **If the amount is above the officer's limit:** the officer cannot approve; a senior approver is needed (roadmap).
- **If an agent tries to approve:** the API gateway refuses, because only a person's login can decide.
- **After:** the decision is recorded with the whole chain: Document agent extracted, Credit agent recommended, credit officer edited and approved.

## UC-07 See the decision

- **Goal:** The SME owner gets a clear answer and knows what to do next.
- **Before:** The credit officer has decided.
- **Steps:**
  1. The status in the web app changes.
  2. If approved, the owner sees the amount, term, rate, monthly repayment and conditions, and accepts.
  3. If declined, the owner sees the reasons in plain words, a note that a person decided, and a "Talk to us" option.
- **After:** the offer is accepted or the decline is seen. Paying out the loan is on the roadmap.

## UC-08 Watch and stop an agent

- **Goal:** The bank can see everything the agents do and stop them at once.
- **Before:** The agents are running on the Agent Platform.
- **Steps:**
  1. The bank admin opens the Agent Platform console.
  2. The admin opens the trace for one application: every step, what the AI was asked, which tools it used, and how long each step took.
  3. If something looks wrong, the admin stops the agent with one click.
  4. The agent's next request is refused.
  5. Open applications go to the credit officer's queue for manual work.
- **If an agent tries to read another application:** the MCP server refuses, records the attempt and alerts the admin.
- **After:** the agent stays stopped until the admin turns it back on; applications continue by hand.

## Roadmap (not in the demo)

Background-check agent, analyst chat copilot, second approver for large loans,
compliance hold, co-director signing, offer negotiation, closing applications
after 14 days, paying out the loan.
