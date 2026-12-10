---
title: "0018: One human reviewer decides, with no passkey step"
description: The credit officer reviews the agents' work and decides. The login identifies the officer, so no passkey is asked on approval.
status: accepted
date: 2026-12-10
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# 0018: One human reviewer decides, with no passkey step

## Context and problem

The agents now do the analyst's preparation work, so a separate analyst review is not needed in the demo. The officer is already known from the login, so a passkey on every decision adds friction without adding identity.

[0013](0013-approve-payments-with-the-passkey.md) requires a passkey for a payment, because money moves on the customer's own authority. Here the officer decides on the bank's behalf and phase 1 moves no money, so the control is different. See the [security model](../explanation/security-model.md) for the retail controls.

## Options considered

1. An analyst reviews, then an approver decides
2. One credit officer reviews and decides, with a passkey
3. One credit officer reviews and decides after a summary dialog

## Decision

One credit officer reviews and decides. Approve shows a summary of the full terms to confirm. Decline needs the reasons the owner will see. The API gateway accepts a decision only from a logged-in person, never from an agent, and the loan system checks the officer's approval limit. The officer's session follows the identity provider's normal session rules. A stricter rule, such as signing in again or a passkey above an amount, is on the roadmap.

## Consequences

- **Good:** A short demo, and the "AI prepares, a person decides" control is kept.
- **Bad:** Banks often want a second reviewer above a set amount, and a stronger approval step; both are on the roadmap.
