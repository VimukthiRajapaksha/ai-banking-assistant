---
title: "0013: A payment is approved with the passkey, on the card that shows it"
description: The payment card comes first and carries the step-up challenge; pressing Approve opens the device prompt, and the approval and signature return as one answer.
status: accepted
date: 2026-12-02
audience: [developers, agents]
last_reviewed: 2026-12-02
---

# 0013: A payment is approved with the passkey, on the card that shows it

Amends the round order chosen in [0004](0004-payment-step-up-in-mcp.md). The
step-up still runs inside `make_payment` as MCP multi-round-trip rounds.

## Context and problem

`make_payment` asked for the passkey first and showed the payment card
afterwards: round 1 the step-up, round 2 the card, round 3 the payment. Two
things were wrong with that:

- The customer confirmed with their fingerprint before seeing what they were
  paying. The stated reason, that a stolen session could not see the details,
  protected nothing: the chat states the payee and amount before any card.
- The portal opened the device prompt as soon as the step-up question arrived,
  a network round trip after the customer's last click. Browsers that only
  allow WebAuthn from a user gesture (Safari) can refuse that, and the portal
  reports a refused prompt as the customer cancelling.

## Options considered

1. Keep the order.
2. Swap the rounds: the card first, then a separate passkey question after
   Approve. The prompt still opens a round trip after the click.
3. One question: the card carries the step-up's challenge, Approve opens the
   prompt in its own click handler, and the approval and the signature return
   together.

## Decision

Option 3.

- `make_payment` takes two rounds. Round 1 starts the ThunderID step-up and
  returns the `payment_authorization` card with `passkey_challenge` and a
  required `passkey_response`. Round 2 checks the answer and pays.
- ThunderID keeps a passkey challenge for 120 seconds. A card approved more
  than 105 seconds after it was issued is not submitted: the customer gets the
  same payment on a fresh card, with the account they picked kept.
- Round 2 refuses an account that is not one of the customer's, and refuses
  when their accounts cannot be read. It re-reads the payee and refuses if the
  account number, bank or currency changed since the card showed them.
- The consent is created and approved together, after the passkey succeeds,
  and retired on every outcome after that.
- `MCP_STEPUP__REQUIRE_PASSKEY` is removed: the card confirms with a passkey
  only.

An independent review of the plan proposed option 3 over option 2, and the
checks above.

## Consequences

- **Good:** the customer authenticates after seeing the payment, with the
  press that approves it, and the prompt always opens from a click.
- **Good:** a declined or abandoned card leaves no PENDING consent in the
  consent portal.
- **Bad:** every card shown starts a step-up in ThunderID, including cards the
  customer declines. Each lapses on its own.
- **Bad:** a card left open for more than about two minutes costs the customer
  a second Approve.
- **Neutral:** this is not dynamic linking. The device prompt shows nothing
  about the payment, and the challenge is ThunderID's random value. What ties
  the payment executed to the one approved is the MCP server: payee, amount
  and reason come from the tool arguments the sealed `request_state` is bound
  to, and the account from the customer's answer. The consent records the
  approval; nothing downstream enforces it.
