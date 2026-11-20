---
title: Payment step-up
description: Why a payment asks the customer twice — once to prove presence with a passkey, once to approve the exact payment — and how the rounds work.
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# Payment step-up

A payment is the only action that moves money, so it is the only action that
asks the customer twice, for two different things:

1. **Are you actually here?** A passkey check. It proves presence and
   authorises nothing.
2. **Is this the payment you meant?** The payee, the amount, the reason and the
   source account, shown together and approved as one thing.

## The three rounds

`make_payment` uses MCP multi-round-trip requests. Each round returns an
"input required" result; the agent shows the prompt in the portal, and calls the
tool again with the customer's answer.

```mermaid
sequenceDiagram
  actor C as Customer
  participant P as Bank portal
  participant A as Agent
  participant M as MCP server
  participant I as Identity provider
  participant B as Bank API
  A->>M: make_payment(payee, amount, reason)
  M->>I: start step-up flow (flow secret)
  M-->>A: round 1: passkey challenge
  A-->>P: show passkey prompt
  C->>P: touch passkey
  P->>A: signed assertion
  A->>M: make_payment(…, answer)
  M->>I: finish step-up, verify
  M-->>A: round 2: confirm payee, amount, reason, choose account
  A-->>P: show confirmation
  C->>P: approve, pick account
  P->>A: approval
  A->>M: make_payment(…, approval)
  M->>M: record single-use payment consent
  M->>I: exchange for bank token
  M->>B: POST payment
  M-->>A: payment record
```

## Design choices

- **Presence before details.** Proving presence first means a stolen session
  cannot even see what is about to be paid.
- **Two rounds, not one.** A tool call carries one answer channel, so the two
  questions cannot share a round. The sealed request state carries a stage
  name, so an answer to the passkey prompt can never be counted as an approval.
- **The source account is not a tool argument.** The customer picks it in the
  confirmation step, so a model that misreads "my savings" cannot move money
  from the wrong account.
- **Single-use approval.** The approval is stored as a single-use payment
  consent bound to the payee, amount and account. An earlier approval never
  covers a new payment.
- **The username comes from the verified token.** It decides whose passkey
  satisfies the step-up, so it is never taken from a tool argument.
- **Passkey required.** With passkeys required, a password does not count as a
  step-up: it is the same factor the customer signed in with.

## Passkeys and the relying party

A passkey is bound to one relying party ID, which must match the host of the
page where the customer uses it. The step-up runs in the bank portal, so the
relying party ID is the bank portal's host. Moving the portal to a new host
means customers enrol their passkey again. Enrolment runs through a relay on the
agent (`/security/passkey/start` and `/finish`) because starting an
authentication flow needs the flow secret, which must never reach a browser.

## Current status

On WSO2 Cloud, the step-up cannot start: the identity Data Plane rejects the
flow secret (`FES-1012`). Payments therefore fail at round 1 there. Locally they
work end to end. See [Known issues](../known-issues.md).

## Related

- [Consent](consent.md)
- [MCP tools](../reference/mcp-tools.md#make_payment)
- [Security model](security-model.md)
