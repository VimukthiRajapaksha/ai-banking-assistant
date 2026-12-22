---
title: SME lending documentation
description: Map of the SME loan demo documentation, in which AI agents prepare a small business loan and a credit officer decides.
audience: [developers, agents]
last_reviewed: 2026-12-22
---

# SME lending documentation

The SME lending demo shows AI agents doing most of the preparation work on a
small business loan, while a credit officer reviews it and makes every
decision. The bank's existing systems are not changed.

## Try it

| Page | Contents |
|---|---|
| [Try the SME lending demo](try-it.md) | Sign in and run seven scenarios with sample papers, and the results to expect |
| [Demo videos](demo-videos.md) | Four short clips of the demo, who each is for and which scenario it matches |
| [Demo script](demo-script.md) | A 10 minute talk track for presenting it |
| [Sample papers](../../samples/sme-lending/README.md) | The PDFs, and the script that makes them |

## Understand

| Page | Read it to understand |
|---|---|
| [Overview](explanation/overview.md) | The problem, the goal, what is existing and what is new, scope, roadmap, open questions |
| [Architecture](explanation/architecture.md) | The components, how the gateway starts the agents, status and safety controls |
| [Demo flow](explanation/demo-flow.md) | The approval flow and the happy path, step by step |
| [Screens](explanation/ui-screens.md) | The screens of the lending web app, and what the mockup shows that does not exist |

## Requirements

| Page | Contents |
|---|---|
| [Use cases](requirements/use-cases.md) | Use cases with actors, steps and alternative flows |
| [User stories](requirements/user-stories.md) | User stories and their acceptance criteria |

## Look up

| Page | Contents |
|---|---|
| [Application status](reference/application-status.md) | Every status, who sets it, and what the owner sees |
| [Loan API](reference/loan-api.md) | Who may call which loan operation, and what each kind of caller sees |
| [MCP tools](reference/lending-mcp-tools.md) | The agents' tools and who may call each |
| [Roles and scopes](reference/roles-and-scopes.md) | The owner and officer roles, the agents' scopes and the demo people |
| [Data model](reference/data-model.md) | What is stored for an application, and the decision and officer-edit objects |
| [Glossary](reference/glossary.md) | Banking and AI terms in plain words |
| [UI mockup](assets/ui-mockups.html) | Clickable mockup of every screen |

## Decisions

[ADR 0014 to 0023](../decisions/README.md) record why the demo is built this
way. The web app is `apps/lending-portal` ([README](../../apps/lending-portal/README.md)).
