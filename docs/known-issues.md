---
title: Known issues
description: Current limitations of the assistant, what each one blocks, and its workaround or status.
audience: [developers, operators, agents]
last_reviewed: 2026-11-20
---

# Known issues

Each entry says what fails, why, what it blocks, and what to do. Fixes for
failures you can resolve yourself are in [Troubleshoot](how-to/troubleshoot.md).

## Payments fail on WSO2 Cloud

- **Symptom:** a payment stops at the passkey step with "a temporary issue with
  identity confirmation". The identity provider answers the step-up start with
  `FES-1012` (flow secret invalid).
- **Cause:** the identity platform did not carry an application's flow secret
  from the Control Plane to the Data Plane. The fix is upstream
  (thunder-id/thunderid#6872) and not yet deployed to WSO2 Cloud.
- **Blocks:** payments and passkey enrolment on WSO2 Cloud. Local runs are not
  affected.
- **When the fix is deployed:** regenerate the flow secrets of `apex-mcp-client`
  and `apex-security-client`, put the new values in the MCP server's and the
  agent's settings, and re-enrol passkeys.

## Slow turns can time out at the gateway

- **Symptom:** a chat request returns `504 upstream request timeout` after about
  15 seconds.
- **Cause:** the API gateway's default route timeout is 15 seconds, and REST
  APIs on WSO2 Cloud have no setting to raise it (reported as
  wso2-enterprise/wso2cloud#3112). Consent turns take 10–14 seconds; payment
  turns are longer.
- **Blocks:** occasional consent turns now; payments once they work.
- **When the fix is deployed:** set a longer timeout on the agent route and the
  MCP route.

## The agent could bypass the MCP server

- **What:** token exchange grants any scope the customer's token holds, without
  checking the acting agent's roles. A compromised agent could obtain a bank
  token and call the bank directly, skipping consent and step-up.
- **Status:** accepted for now. The agent's role limits only its own tokens. A
  gateway rule on the bank API allowing only the MCP server's and the portal's
  clients would close it.

## Guardrails cover only this agent

- **What:** updating guardrails on the Anthropic provider returns an error, so
  they are attached to the agent's own model configuration instead. Other agents
  using the same provider are not covered.

## The banking-only instruction is partly effective

- **What:** the gateway adds an instruction to decline unrelated requests. The
  model follows it for some requests (code) but not all (general knowledge).
  A hard block needs a classifier guardrail, which needs an external moderation
  service.

## Account numbers appear in replies

- **What:** account numbers are masked before the model provider sees them, and
  restored in the reply. Customers see full account numbers, and the rule-check
  monitor flags those replies.

## Related

- [Security model](explanation/security-model.md#accepted-risks)
- [Troubleshoot](how-to/troubleshoot.md)
