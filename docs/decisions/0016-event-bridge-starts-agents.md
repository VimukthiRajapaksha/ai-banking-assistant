---
title: "0016: An event bridge starts the agents when an application changes status"
description: An event bridge on the Integration Platform hears status changes from the loan system and starts the right agent with a REST start-task call.
status: superseded
date: 2026-12-10
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# 0016: An event bridge starts the agents when an application changes status

Superseded by [0021](0021-lending-agents-and-their-trigger.md): the API gateway's interceptor policy starts the agents, and there is no event bridge.

## Context and problem

The agents run for minutes and must not be started by a browser. The loan system should not know that agents exist.

## Options considered

1. The loan system calls the agents directly
2. The web app calls the agents
3. An event bridge hears status changes and starts the agents

## Decision

Proposed until two questions are answered: whether the Agent Platform can start agents itself, and which call and token start a Custom API agent (overview questions Q1 and Q2).

Use an event bridge. The loan system sends a REST event on each status change. The bridge maps the status to an agent, gets a token, and calls `POST /tasks`, which replies at once with 202. If an agent fails, the bridge retries once and then sends the application to the credit officer for manual work. The web app never calls an agent.

## Consequences

- **Good:** The loan system stays unaware of AI; a new agent is a new rule; routing, tokens, retries and fallback live in one place.
- **Bad:** One more component to run. If time is short, the loan system can call the agents directly, and the bridge moves to the roadmap.
