---
title: Apex Banking AI Assistant documentation
description: Map of the documentation, organised by what you want to do.
audience: [developers, operators, agents]
last_reviewed: 2026-12-10
---

# Apex Banking AI Assistant documentation

The documentation follows the [Diátaxis](https://diataxis.fr/) framework: each
page is a tutorial, a how-to guide, a reference, or an explanation, and does
only that job.

## Learn

| Page | Read it to |
|---|---|
| [Your first conversation](tutorials/first-conversation.md) | Run the assistant and take a customer from sign-in to a consented answer |

## Understand

| Page | Read it to understand |
|---|---|
| [Overview](explanation/overview.md) | What the assistant does, for whom, and what it will not do |
| [Architecture](explanation/architecture.md) | The components, how a request flows, and where each one runs |
| [How a question flows](explanation/request-flow.md) | One question followed end to end, from the chat request to the answer |
| [Delegation chain](explanation/delegation-chain.md) | How the customer's identity travels from the portal to the bank |
| [Consent](explanation/consent.md) | How data access is approved, stored, reused and withdrawn |
| [Payment step-up](explanation/payment-step-up.md) | Why and how a payment is shown in full and approved with a passkey |
| [Agent behaviour](explanation/agent-behaviour.md) | How the agent plans, uses tools, and handles failure |
| [Security model](explanation/security-model.md) | Trust boundaries, threats, controls, and accepted risks |

## Do

| Page | Use it to |
|---|---|
| [Run locally](how-to/run-locally.md) | Run every component on your machine |
| [Deploy to WSO2 Cloud](how-to/deploy-to-wso2-cloud.md) | Deploy the assistant on WSO2 Cloud |
| [Configure identity](how-to/configure-identity.md) | Change apps, roles, scopes or sign-in flows |
| [Add an MCP tool](how-to/add-an-mcp-tool.md) | Give the assistant a new capability end to end |
| [Change consent purposes](how-to/change-consent-purposes.md) | Change what data a consent covers |
| [Add guardrails and monitors](how-to/add-guardrails-and-monitors.md) | Govern the model and evaluate the agent |
| [Verify a deployment](how-to/verify-deployment.md) | Check a deployment end to end |
| [Troubleshoot](how-to/troubleshoot.md) | Fix a known failure from its symptom |

## Look up

| Page | Contents |
|---|---|
| [Chat API](reference/chat-api.md) | The agent's HTTP API |
| [MCP tools](reference/mcp-tools.md) | Every tool: inputs, outputs, scopes, consent |
| [Bank API](reference/bank-api.md) | The bank's operations and scopes |
| [Scopes and roles](reference/scopes-and-roles.md) | Every scope, who holds it, and which hop checks it |
| [Consent model](reference/consent-model.md) | Consent elements, purposes and states |
| [Configuration](reference/configuration.md) | Every environment variable, by component |
| [Example exchanges](reference/example-exchanges.md) | Real requests and responses behind one question |
| [Glossary](reference/glossary.md) | Terms used in these docs |

## SME lending

| Page | Read it to |
|---|---|
| [SME lending documentation](sme-lending/index.md) | Understand the SME loan demo: overview, architecture, flow, screens, use cases and stories |

## Decisions and limits

- [Architecture decision records](decisions/README.md): why the assistant is
  built the way it is.
- [Known issues](known-issues.md): current limitations and what they block.
