---
title: "0004: Payment step-up runs inside the MCP tool"
description: make_payment drives the passkey step-up and the confirmation as MCP multi-round-trip rounds.
status: accepted
date: 2026-11-20
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# 0004: Payment step-up runs inside the MCP tool

The round order below was changed by [ADR 0013](0013-approve-payments-with-the-passkey.md): the payment card now comes first and is approved with the passkey, in two rounds.

## Context and problem

A payment needs proof that the customer is present and an explicit approval of
the payment. The check must not depend on the model or the agent behaving.

## Options considered

1. The portal performs a separate sign-in before the chat sends a payment.
2. The agent asks the customer and calls a "confirmed" payment tool.
3. The MCP server's `make_payment` drives the step-up and the confirmation
   itself, as multi-round-trip rounds.

## Decision

Option 3. `make_payment` runs three rounds: passkey step-up, confirmation of
payee, amount, reason and source account, then execution. The sealed request
state carries the stage, so an answer to one round cannot satisfy another.

## Consequences

- **Good:** the control lives with the tool that moves money; the agent cannot
  skip it.
- **Good:** presence is proved before the payment details are shown.
- **Bad:** starting the step-up needs a flow secret on the MCP server; on WSO2
  Cloud the flow secret is not yet delivered to the identity Data Plane.
- **Bad:** passkeys are bound to the portal's host; moving the portal means
  re-enrolment.
- **Bad:** three agent turns per payment add latency against the gateway timeout.
