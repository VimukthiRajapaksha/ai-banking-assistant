---
title: "0007: Guardrails on the agent's model binding, not the provider"
description: LLM guardrails are attached to the agent's model configuration because provider-level updates failed.
status: accepted
date: 2026-11-20
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# 0007: Guardrails on the agent's model binding, not the provider

## Context and problem

The agent's model traffic goes through an LLM gateway that can apply guardrails
at the provider (every agent) or at one agent's binding.

## Options considered

1. Provider-level guardrails.
2. Agent-level guardrails on the agent's model configuration.

## Decision

Option 2, with PII masking (account numbers, emails, phone numbers), a banking
scope instruction, a request-size limit, cost calculation with a daily budget,
and a token-rate limit. A regex block on tool-call text was rejected: it could
break legitimate replies.

## Consequences

- **Good:** guardrails apply to this agent without code changes.
- **Bad:** other agents on the same provider are not covered. Provider-level
  updates returned an error; revisit when that is fixed.
- **Bad:** budget and rate limits are per agent, not per customer.
