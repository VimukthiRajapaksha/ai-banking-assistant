---
title: SME lending overview
description: What the SME loan demo shows, who it is for, which systems exist and which are new, and what is out of scope.
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# SME lending overview

## The problem

Banks have many AI pilots but few agents in production. The blocker is rarely the AI model. Risk, compliance and security teams cannot get clear answers to: who acted, on whose authority, with what data, and under which rules.

Small business (SME) loans show the cost of manual work clearly. Before a credit officer can decide, someone has to read the uploaded papers, type the figures in, compare them with the bank's records, study months of transactions, and write a credit report. That preparation takes hours per application.

## The goal

Show that AI agents can do most of that preparation work, so that a credit officer only checks the agents' work and decides. At the same time, show that:

- People still make every credit and money decision.
- Every number comes from the bank's own credit calculator, never from the AI.
- Each agent can reach only one application and only the tools it needs.
- Every agent step is recorded and can be stopped with one click.
- The bank's existing systems are not changed.

## What the demo shows

An SME owner applies online for a $250,000 loan and uploads papers. A Document agent reads and checks the papers and asks the owner to fix anything missing. A fixed-rule background refresh confirms nothing has changed since the business became a customer. A Credit agent then does the analyst's investigation and writes a recommendation with evidence. A credit officer reviews the agents' work, edits it if needed, and approves or declines after a summary check. The owner sees the result in the web app.

Two sample businesses are used so that the demo shows both an approval and a decline.

## Existing, new and the bridge between them

| Group | What it contains | In the demo |
|---|---|---|
| The bank's existing systems | Loan system (applications and their status), credit calculator, core banking (accounts and transactions) | Mocked in one service |
| New: built for the demo | Lending web app, Document agent, Credit agent, Lending MCP server, event bridge | Built |
| New: Choreo Cloud control layer | Identity Platform, API Platform gateway, Agent Platform (MCP proxy, AI guardrails, traces, kill switch) | Configured, not built |

The bridge works like this. The loan system announces status changes as it does today. The event bridge hears them and starts the right agent. The agents reach bank data only through the Lending MCP server, which calls the bank's systems through the API Platform gateway. Nothing in the bank's existing systems needs to know that AI agents exist.

When presenting to a bank, the loan system and credit calculator should be described as stand-ins for the systems the bank already owns. What WSO2 brings is the agents and the control layer around them.

## Scope of phase 1

In scope: the two agents, the Lending MCP server, the lending web app (owner side and credit officer side), the event bridge, additions to the bank backend, and the Choreo Cloud configuration.

Out of scope (see the roadmap below): a chat assistant, a background-check agent, a second human reviewer, and paying out the loan.

## Roadmap

These items are shown on a roadmap slide, not built in phase 1.

| Item | Why it matters to a bank |
|---|---|
| Background-check agent | Summarises company register and watch-list findings for compliance |
| Analyst chat assistant | Lets staff ask questions about an application in plain words |
| Second approver for large loans | Many banks require two people above a set amount |
| Compliance hold | Routes possible watch-list matches to a compliance officer |
| Co-director and guarantor signing | Real loans often need more than one signature |
| Offer negotiation | Lets the owner and relationship manager adjust the offer |
| Closing applications after 14 days | Keeps the queue clean when owners do not respond |
| Paying out the loan | Releases funds into the business account after a second check |
| Connecting to the bank's message queue | In a real bank, the event bridge would listen to the bank's existing events (for example Kafka) |
| Agent-to-agent connections (A2A) | Lets the bank's agents work with partner agents under the same controls |

## Open questions

Settled: the lending demo lives in this repository ([ADR 0014](../../decisions/0014-sme-lending-in-this-repository.md)).

| # | Question | Needed before | Status |
|---|---|---|---|
| Q1 | Can the Agent Platform start agents on events or schedules by itself? If so, the event bridge gets smaller | Building the event bridge ([ADR 0016](../../decisions/0016-event-bridge-starts-agents.md), proposed) | Open |
| Q2 | Which call and token does the event bridge use to start a Custom API agent on the Agent Platform? | Building the event bridge | Open |
| Q3 | Should applications survive a bank backend restart (file or SQLite), or reset to the sample data? | Building the loan system endpoints | Open |
| Q4 | Consent: keep it in Asgardeo Consent Management as the reference assistant does, or move it to the Identity Platform? | Configuring consent | Open |
| Q5 | Where does the "analyst time saved" figure shown in the demo come from (bank estimate or published research)? | Showing the demo to a bank | Open |
| Q6 | Is $500,000 the right approval limit for the demo credit officer? | Seeding the demo users | Open |
| Q7 | Who issues the pass that limits an agent to one application, and how does the MCP server check it? The first design had a Case Service sign it; that service is no longer built | Building the MCP server | Open |
