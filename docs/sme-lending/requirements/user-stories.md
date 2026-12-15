---
title: SME lending user stories
description: The user stories of the SME loan demo, grouped by use case, with acceptance criteria.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# SME lending demo: user stories

Format: "As a [persona], I want [goal], so that [reason]" (Atlassian). Each
story has one persona, fits one sprint, and belongs to one use case (its epic).
"Done when" lists the acceptance criteria.

## UC-01 Apply for a loan

| ID | Story | Done when |
|---|---|---|
| US-01 | As an SME owner, I want to apply online with my existing login, so that I don't have to visit a branch | A logged-in owner can open the form; no new account is needed |
| US-02 | As an SME owner, I want to upload all my papers in one place, so that I don't have to send emails | PDF and image uploads work; each file shows its name and type |
| US-03 | As an SME owner, I want to see what data the bank will use and agree once, so that I stay in control | One consent screen; no submit without consent; consent is saved |
| US-04 | As an SME owner, I want to be told that AI helps but a person decides, so that I can trust the process | The note appears before submit and again on the decision page |
| US-05 | As an SME owner, I want to see where my application is at any time, so that I'm not left guessing | The web app shows the loan system's current status, including "Checking your papers" while an agent works |

## UC-02 and UC-03 Check papers and fix them

| ID | Story | Done when |
|---|---|---|
| US-06 | As a credit officer, I want papers checked as soon as an application arrives, so that applications don't wait for me | The Document agent starts within a minute of Submitted, without anyone pressing a button |
| US-07 | As a credit officer, I want the figures pulled out of the papers, so that I don't retype them | Every figure has a page link and a confidence level |
| US-08 | As a credit officer, I want missing or unclear papers caught before an application reaches me, so that I don't chase customers | Missing, unreadable and conflicting items are listed; status changes to Waiting for owner |
| US-09 | As an SME owner, I want to know exactly what's wrong with my papers, so that I can fix it in one go | The banner lists each problem in plain words; re-uploading starts a new check |

## UC-04 Refresh the background check

| ID | Story | Done when |
|---|---|---|
| US-10 | As a credit officer, I want existing customers rechecked automatically, so that I know nothing has changed | A green tick with the date appears; a possible match puts the application on hold |

## UC-05 Analyse the loan and recommend

| ID | Story | Done when |
|---|---|---|
| US-11 | As a credit officer, I want claimed figures compared with real bank activity, so that I spot overstated revenue | The difference is shown in amount and percent, with links to the transactions |
| US-12 | As a credit officer, I want unusual patterns in the transactions pointed out, so that I don't miss risks | Each pattern has a short explanation and the transactions behind it |
| US-13 | As a credit officer, I want every number to come from the bank's credit calculator, so that results are consistent and explainable | Each number shows the calculator inputs that produced it |
| US-14 | As a credit officer, I want a recommendation with reasons and conditions, so that I start from a ready-made file | Approve, decline or approve with changes, with reasons and conditions, each linked to evidence |

## UC-06 Review and decide

| ID | Story | Done when |
|---|---|---|
| US-15 | As a credit officer, I want the findings, numbers and recommendation on one screen, so that I can review quickly | One application screen; every evidence link opens its source |
| US-16 | As a credit officer, I want to edit the recommendation before deciding, so that the final file reflects my judgement | Edits are saved next to the agent's version |
| US-17 | As a credit officer, I want to send an application back to the agent with a note, so that it looks again | The agent runs again with the note; both versions are kept |
| US-18 | As a credit officer, I want to confirm the full terms before I approve, and give reasons when I decline, so that the owner gets a decision I stand behind | A summary dialog shows amount, term, rate, repayment and conditions on approve; a decline needs reasons the owner will see; decision requests from agents are refused |

## UC-07 See the decision

| ID | Story | Done when |
|---|---|---|
| US-19 | As an SME owner, I want to see my offer clearly and accept it online, so that I can move ahead quickly | Amount, term, rate, monthly repayment and conditions are shown; Accept works |
| US-20 | As an SME owner, I want clear reasons if I'm declined, so that I know what to do next | Plain-language reasons and a "Talk to us" option are shown |

## UC-08 Watch and stop an agent

| ID | Story | Done when |
|---|---|---|
| US-21 | As a bank admin, I want to see every step an agent took on an application, so that I can explain it to auditors | The Agent Platform trace shows prompts, tool calls and timings per application |
| US-22 | As a bank admin, I want each agent limited to one application and its own tools, so that a faulty agent can't reach other data | A request for another application is refused, recorded and alerted |
| US-23 | As a bank admin, I want to stop an agent with one click, so that I can act at once if it misbehaves | The next request is refused; open applications go to the credit officer for manual work |
| US-24 | As a bank admin, I want to add or change which agent handles a step without changing the loan system, so that our core systems stay untouched | Adding an agent and attaching the gateway policy is enough; the loan system is not modified |
