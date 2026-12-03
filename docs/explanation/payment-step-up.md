---
title: Payment step-up
description: Why a payment is shown in full and then approved with a passkey, as one answer, and how the two rounds work.
audience: [developers, agents]
last_reviewed: 2026-12-03
---

# Payment step-up

A payment is the only action that moves money, so it is the only action that
needs two things from the customer at the same moment:

1. **Is this the payment you meant?** The payee and their account, the amount
   with its currency, the reason and the source account, shown together on one
   card.
2. **Are you actually here?** A passkey check, driven by the MCP server against
   the identity provider's step-up flow.

They are one answer, not two. The card carries the step-up's passkey challenge,
and pressing **Allow** on it is what opens the device prompt. The customer
authenticates after seeing the payment, with the press that approves it. See
[ADR 0013](../decisions/0013-approve-payments-with-the-passkey.md).

## The two rounds

`make_payment` uses MCP multi-round-trip requests. The first call returns an
"input required" result; the agent shows the card in the portal, and calls the
tool again with the customer's answer.

```mermaid
sequenceDiagram
  actor C as Customer
  participant P as Bank portal
  participant A as Agent
  participant M as MCP server
  participant I as Identity provider
  participant K as Consent service
  participant B as Bank API
  A->>M: make_payment(payee, amount, reason)
  M->>B: read payee and accounts
  M->>I: start step-up flow (flow secret)
  M-->>A: round 1: payment card with passkey challenge
  A-->>P: show payee, amount, reason, account choice
  C->>P: pick account, press Allow
  P->>C: device passkey prompt
  C->>P: touch passkey
  P->>A: approval, account, signed assertion
  A->>M: make_payment(…, answer)
  M->>I: finish step-up, verify
  M->>B: re-read payee, check unchanged
  M->>K: create and approve single-use payment consent
  M->>I: exchange for bank token
  M->>B: POST payment
  M->>K: revoke the consent
  M-->>A: payment record
```

In round 2 the server stops, and nothing is paid, when:

- the customer declined;
- the chosen account is not one of the customer's own, or their accounts
  cannot be read;
- the step-up does not complete, the assertion's subject is not the token's
  subject, or a password was used instead of a passkey;
- the payee's account number, bank or currency changed since the card was
  shown (`PAYEE_CHANGED`).

If more than 105 seconds passed since the card was issued (the identity
provider keeps a passkey challenge for 120), the signature is not submitted.
The server returns a fresh card for the same payment, with the chosen account
kept, prefixed "That confirmation timed out, so here is the payment again." The
portal marks the old card **Timed out**.

## Design choices

- **Details before the passkey.** The customer sees exactly what they are
  paying before they authenticate, and the device prompt opens from the
  **Allow** click itself. Safari opens a WebAuthn prompt only from a user gesture; a
  prompt opened a round trip after the click has none.
- **Not dynamic linking.** The device prompt shows nothing about the payment:
  it signs the identity provider's random challenge, not the payee or the
  amount. This is authentication after seeing the payment, not PSD2 dynamic
  linking.
- **One question, one stage.** The sealed request state is bound by the SDK to
  this tool, these arguments and this principal, and carries the step-up
  execution, when the card was issued, and the payee details it showed. It
  cannot be edited or replayed onto another payment.
- **The MCP server binds what is paid to what was approved.** Payee, amount and
  reason come from the tool arguments the sealed state is bound to; the account
  comes from the customer's answer, checked against their own accounts.
- **The source account is not a tool argument.** The customer picks it on the
  card, so a model that misreads "my savings" cannot move money from the wrong
  account. `pay_from` only preselects one.
- **Single-use consent, created only on approval.** After the passkey succeeds,
  the server creates and approves a single-use payment consent in one step, so
  a declined card leaves nothing `PENDING` in the consent portal. It is revoked
  after the payment, and on every failure after approval. The consent is a
  record for the customer's consent portal and the audit trail; nothing
  downstream (gateway or bank) checks a payment against it.
- **The username comes from the verified token.** It decides whose passkey
  satisfies the step-up, so it is never taken from a tool argument.
- **Passkey only.** The card confirms with a passkey, and the step-up flow has
  no password fallback: a password is the factor the customer signed in with,
  so it proves nothing new. A customer without a passkey gets
  `PASSKEY_REQUIRED` and is told to set one up at their next sign-in.
- **Dismissing the prompt is not declining.** If the customer closes the device
  prompt, the card stays open ("Not confirmed with your device. Select Try again
  to retry.") and its button reads **Try again**. Only **Don't allow**
  declines the payment.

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

Payments work on WSO2 Cloud, with the passkey the customer set up on the
sign-in page. Running the services locally against the cloud identity provider,
no passkey can be set up for the local portal, so test payments on the deployed
portal. See
[Known issues](../known-issues.md).

## Related

- [Consent](consent.md)
- [MCP tools](../reference/mcp-tools.md#make_payment)
- [Security model](security-model.md)
