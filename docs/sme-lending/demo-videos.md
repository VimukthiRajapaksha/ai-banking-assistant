---
title: SME lending demo videos
description: Four short silent clips that show the SME loan demo, who each one is for, what it shows and which walkthrough scenario it matches.
audience: [developers, operators, presenters]
last_reviewed: 2026-12-22
---

# SME lending demo videos

Four short clips of the SME lending demo, one per audience. They show the same screens you meet in
[Try the SME lending demo](try-it.md), so you can watch before you set anything up. Every clip is silent, 40 to
70 seconds long and has captions and light background music. Waits (the agents' work takes 20 to 45 seconds) are
sped up. All data is fictional.

**Watch the videos:** [Google Drive folder](https://drive.google.com/drive/folders/1IV8sgBYYTF_TB5M53qeXXebwER4RfEV8?usp=sharing)

The videos were filmed on the live demo stack in December 2026. If a screen has changed since, the walkthrough
and the code are the source of truth, not the video.

## How the clips fit together

The flow itself is described in [Demo flow](explanation/demo-flow.md): the owner applies, two agents prepare the
file, a credit officer decides, the owner accepts. The clips follow that story from three seats.

| Clip | Seat | Length |
|---|---|---|
| 01 Apply and track | Business owner | 72 s |
| 02 Review and decide | Credit officer | 55 s |
| 03 Agents and traces | Administrator | 41 s |
| 04 Fix a paper | Business owner | 69 s |

Watch 01 and 02 together. Clip 01 skips from "Under review" to the offer, and clip 02 is what happens in between:
the officer reviews and approves.

## 01 Apply and track

**For** business owners. **Walkthrough:** [Scenario 1](try-it.md#scenario-1-an-approval-the-main-path), the
owner's steps.

Alex Morgan of GreenLeaf Packaging applies for a loan with the three sample papers in
[`01-approve-greenleaf/`](../../samples/sme-lending/01-approve-greenleaf/), agrees to the two uses of their data and
sends the application. The page walks through Submitted, Papers checked and Under review. Then the owner sees the
offer, reads the terms and accepts it.

Captions: Start a business loan application; Say what you need; Add your three papers; Agree to what we may look at;
Send it; Watch each step as it happens; A person decides. Then you see the offer; The terms, in plain words; Accept
it yourself; Your offer is accepted.

## 02 Review and decide

**For** credit teams. **Walkthrough:** [Scenario 1](try-it.md#scenario-1-an-approval-the-main-path), the officer's
steps.

Naomi Whitfield opens the queue and finds one application ready for a decision. She reads the Credit agent's
recommendation and its findings, the calculator's figures, and the figures the Document agent pulled from the papers.
She approves, checks the terms in the dialog and sees the decision recorded. The page says the numbers come from the
bank's calculator, not from the AI; only a person can approve.

Captions: Prepared applications wait for a person; The agent recommends, with reasons; Each reason shows what it
rests on; Figures come from a calculator, not the AI; Each figure shows its page and confidence; Only a person can
approve; Check the terms, then approve; The decision is recorded.

## 03 Agents and traces

**For** administrators. **Walkthrough:** the "What keeps the agents in check" part of the
[demo script](demo-script.md), and [Add guardrails and monitors](../how-to/add-guardrails-and-monitors.md).

In the Agent Manager console, for the Document agent: its own identity (the identifiers are blurred), the six
guardrails on its model traffic, its monitor, and a trace of one run with the model and tool calls and their timings.

What it does not show, on purpose:

- **Roles.** The console shows no roles on the agent's identity page, so the clip makes no claim about them.
- **Attacks being stopped.** The guardrails are shown as configuration. A paper that trips one stops its
  application at Submitted (see [known issues](../known-issues.md)).
- **What the model was asked.** Content tracing is off, so a trace shows steps and timings, not prompts or tool
  payloads.
- **The Credit agent.** It is set up the same way; the clip shows the Document agent only.

Captions: Each agent has its own identity; Guardrails sit between the agent and the model; Monitors check how each
run went; Every run is recorded, step by step.

## 04 Fix a paper

**For** business owners. **Walkthrough:** [Scenario 4](try-it.md#scenario-4-a-missing-paper).

An owner applies with two of the three papers, from [`04-missing-paper/`](../../samples/sme-lending/04-missing-paper/).
The portal names the missing paper (bank statements) and marks the other two Received. The owner adds the missing PDF
from `then-add/`, sends it, and the check runs again until the application is Under review.

The clip uses Marcus Webb. His business is on the bank's watch list, so the officer would see this application sent
to a person ([Scenario 3](try-it.md#scenario-3-a-business-that-matches-the-banks-screening)); the owner's screens are the same.

Captions: Start a business loan application; Say what you need; Add the papers you have; Agree to what we may look
at; Send it; The agent checks the papers; We name the missing paper; Add it and send it; The check runs again.

## See also

- [Try the SME lending demo](try-it.md), to run the same flows yourself.
- [Demo script](demo-script.md), a 10 minute talk track for presenting it.
- [Demo flow](explanation/demo-flow.md), the approval flow and the other paths.
