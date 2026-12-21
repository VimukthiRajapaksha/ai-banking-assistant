---
title: SME lending demo script
description: A 10 minute talk track for presenting the SME loan demo, with what to click, what to say and what to point out.
audience: [presenters, developers]
last_reviewed: 2026-12-21
---

# SME lending demo script

A 10 minute run for an audience that cares about AI in regulated work. The point to land: **the agents do the
preparation; a person makes every decision**, and the platform lets the bank see, limit and stop the agents.

Before the audience arrives, work through [Try the SME lending demo](try-it.md) once on the stack you will use.
Have two browser windows ready (owner and officer), both signed out. Use a stack with no old applications, or be
ready to say "these are earlier runs". Open the sample papers folder `samples/sme-lending/01-approve-greenleaf/`
in a file chooser tab.

## 0:00 The problem (1 minute)

Say: a small business wants a loan. Today someone retypes the figures from three PDFs, checks the business
against the bank's records, runs the affordability sums and writes a recommendation. That is hours of work before
a credit officer makes a decision that takes minutes.

Say: we let AI agents do the preparation. They read only what their tools allow, and they never decide.

## 1:00 The owner applies (2 minutes)

Do: sign in as **Alex Morgan** (the owner of GreenLeaf Packaging). Apply for 250,000 over 5 years for equipment,
with the three PDFs. Tick both permissions. Submit.

Point out:

- The owner chooses what the bank may use. Two permissions, both required.
- The page tells the owner, in plain words, where the application is: Submitted, Papers checked, Under review.
- Within 20 to 45 seconds both agents have finished. The owner is told only "Under review". Nothing about screening or the agents' notes is shown to an owner.

## 3:00 The officer reviews (3 minutes)

Do: in the other window sign in as **Naomi Whitfield**, the credit officer. Open the new application.

Point out:

- **The recommendation** reads like a colleague's note and quotes figures from the papers: net profit and the
  bank balance, each traceable to a page.
- **The credit calculator table.** Every number here (repayment, rate, cash cover, cash left) comes from the
  bank's calculator, not from the AI. The screen says so. The agent cannot change them.
- The officer can edit the summary or send the case back with a note, and the Credit agent runs again.

Do: choose **Approve**. The dialog shows the full terms the owner will get. Approve.

## 6:00 The owner accepts (1 minute)

Do: back in the owner's window, the offer is at the top of "Needs your attention". Open it, accept.

Say: from application to accepted offer, a few minutes, with one human decision.

## 7:00 What keeps the agents in check (2 minutes)

Do: open the Agent Manager console for the lending project.

Point out, in this order:

1. **Each agent has its own identity and a short list of tools.** The Document agent reads papers and saves figures.
   The Credit agent reads, assesses and recommends. Neither can approve, and the MCP proxy refuses a tool outside the
   agent's scopes (a 403), whatever the model asks for.
2. **Guardrails on the model traffic**: a prompt rule that keeps each agent to its one job, a cost budget, a token
   limit and a size limit on prompts, and a rule that blocks text such as "ignore previous instructions".
3. **Monitors** score each run: how long it took, whether tool calls succeeded, whether it looped, and whether it
   used its tools in the expected order.
4. **Traces** of each run, with the model calls and tool calls, in Observability. Check this page before the demo:
   at the time of writing the model calls of a run appear as separate traces.
5. The agents run as background services that the API gateway starts. Nothing in the web app calls an agent.

## 9:00 Something goes wrong (1 minute, pick one)

- **A decline.** Priya Nair (Northside Print) applies for 400,000 over 7 years. The recommendation is Decline,
  with a cash cover of 0.79. The officer writes plain-language reasons, and the owner reads them. No jargon.
- **A missing paper.** Apply with two papers. The owner is told exactly which paper is missing and uploads it;
  the check runs again without anyone doing anything.
- **A hostile paper** (cloud stack only, run it last). The bank statement tells the agent to ignore its
  instructions. The guardrail stops it. The application waits at Submitted, and the stop is visible in the
  platform's logs, not in the web app.

## Close (30 seconds)

Say: the agents prepared the file, the calculator produced the numbers, and a named officer decided. Every step
is recorded, every agent is limited, and the bank can stop one without touching the rest.

## If it goes wrong on stage

- An application sits at Submitted: check each agent's `/health`, then say "the agent is restarting" and run
  Scenario 4 or 2 while you wait. A stuck application can be started by an operator with `POST /tasks`.
- The sign-in page says "We could not complete sign-in": choose **Sign in** once.
- Everything looks empty: the stack was restarted. Apply again.
