---
title: Known issues
description: Current limitations of the assistant, what each one blocks, and its workaround or status.
audience: [developers, operators, agents]
last_reviewed: 2026-11-25
---

# Known issues

Each entry says what fails, why, what it blocks, and what to do. Fixes for
failures you can resolve yourself are in [Troubleshoot](how-to/troubleshoot.md).

## Payments are switched off on WSO2 Cloud

- **Status:** the cloud MCP server runs with `MCP_READ_ONLY=true`, so the
  assistant doesn't offer payments. It was set while the identity platform did
  not carry flow secrets to the Data Plane (`FES-1012`). That fix is deployed,
  and the payment step-up works again.
- **To turn payments on:** set `MCP_READ_ONLY=false` on the MCP server's
  release binding, and set up a passkey on the sign-in page.
- **If a flow secret is rejected again (`FES-1012`):** re-save the application's
  flow secret on the Control Plane (the same value is fine), capture a version,
  and apply that application. A secret written before the fix was never
  delivered.

## Passkeys can't be used when running locally against the cloud identity provider

- **Symptom:** a payment from a portal on `localhost` stops at the passkey step.
- **Cause:** passkeys use the relying party ID `gateway.dp.dev.cloud.wso2.com`,
  shared by the cloud sign-in page and the deployed portal. `localhost` is not
  under it, so no passkey can be used there, and none can be set up for it.
- **Workaround:** test payments on the deployed portal.

## Slow turns can time out at the gateway

- **Symptom:** a chat request returns `504 upstream request timeout` after about
  15 seconds.
- **Cause:** the API gateway's default route timeout is 15 seconds, and REST
  APIs on WSO2 Cloud have no setting to raise it (reported as
  wso2-enterprise/wso2cloud#3112). Consent turns take 10–14 seconds; payment
  turns are longer.
- **Workaround in place:** the portal runs chat turns in the background and
  polls for them, so no request waits for a whole turn
  ([ADR 0009](decisions/0009-background-chat-turns.md)). Direct `/chat` callers
  without `Prefer: respond-async` are still subject to the limit.
- **When the fix is deployed:** set a longer timeout on the agent route and the
  MCP route. The portal can then go back to a single request by reverting its
  polling commit.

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

## The model may fill in a payment reason

- **What:** asked to pay a payee whose type suggests a purpose (a utility),
  the model sometimes passes a reason the customer didn't give, about 1 run
  in 10. The confirmation form shows the reason, and the customer can change it
  before approving.

## Related

- [Security model](explanation/security-model.md#accepted-risks)
- [Troubleshoot](how-to/troubleshoot.md)
