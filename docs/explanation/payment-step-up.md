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
- **Passkey only.** The step-up flow has no password fallback: a password is
  the factor the customer signed in with, so it proves nothing new. A customer
  without a passkey is told to set one up at their next sign-in.

## Passkeys and the relying party

A passkey is bound to one relying party ID, and works only on pages whose host
is that ID or a subdomain of it. Customers set up and sign in with their passkey
on the identity provider's sign-in page, and confirm payments with it in the
bank portal. So the relying party ID is a parent of both hosts: on WSO2 Cloud,
`gateway.dp.dev.cloud.wso2.com`. Each application lists the origins it accepts
a passkey response from (`passkeyAllowedOrigins`): the sign-in page's for the
two portals' apps, the bank portal's for `apex-mcp-client`.

To set up a passkey, the customer chooses **Sign in with a passkey** on the
sign-in page, enters their username, and then either continues (with no passkey
yet, they are asked for their password and a passkey is created) or chooses
**Set up a passkey on this device** (on a new device). Nothing of ours relays
the enrolment. See
[ADR 0012](../decisions/0012-passkeys-on-the-sign-in-page.md).

## Current status

The step-up works on WSO2 Cloud. Payments stay switched off there
(`MCP_READ_ONLY=true`) until they are turned back on. Running the services
locally against the cloud identity provider, no passkey can be set up for the
local portal, so test payments on the deployed portal. See
[Known issues](../known-issues.md).

## Related

- [Consent](consent.md)
- [MCP tools](../reference/mcp-tools.md#make_payment)
- [Security model](security-model.md)
