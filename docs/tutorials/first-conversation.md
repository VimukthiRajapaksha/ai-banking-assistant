---
title: Your first conversation
description: Sign in as the demo customer and use the assistant to check accounts, approve a consent, review it, and start a payment.
audience: [developers, operators, agents]
last_reviewed: 2026-12-02
---

# Your first conversation

In this tutorial, you sign in to Apex Bank as the demo customer and talk to the
assistant. You see how it uses tools, asks for your consent before reading your
data, and lets you review and withdraw that consent. It takes about ten
minutes.

## Before you begin

You need a running deployment. Use either:

- [Run locally](../how-to/run-locally.md), or
- [Deploy to WSO2 Cloud](../how-to/deploy-to-wso2-cloud.md).

You also need the demo customer's password: `APEX_USER_PASSWORD` in
`platform/identity/thunderid/apex-thunderid.env`.

## 1. Sign in

1. Open the bank portal.
2. Sign in as `alex.morgan`.

The dashboard shows Alex's accounts and balances. The portal read them from
the bank API with Alex's own token.

## 2. Ask something that needs no approval

In the chat, ask:

> Who can I pay?

The assistant lists Alex's saved payees, such as Riverside Properties and Dana
Lee. It called the `get_payees` tool, which needs no consent: a payee list
shows no balances and no history.

## 3. Ask something that needs consent

Ask:

> Show my account balances

This time the assistant doesn't answer straight away. A consent form appears,
asking to let the assistant read your account details and balances.

The MCP server, not the model, decided a consent was needed. The model can't
approve it for you. See [Consent](../explanation/consent.md).

## 4. Approve the consent

Accept the form. The assistant replies with the balances, which match the
dashboard.

## 5. Ask for more

Ask:

> Show my last three transactions on checking

A new form appears, for account details **and** transaction history. Your first
consent didn't include transactions, so the assistant must ask again. Approve
it, and the assistant lists the transactions.

## 6. Review your consents

Open the consent portal from the account menu. You see:

- the consent you just approved, with the permissions it grants and when it
  expires, and
- the earlier consent, marked as replaced by the broader one.

Withdraw the active consent. Back in the chat, ask for your balances again: the
assistant asks for consent again.

## 7. Start a payment

Ask:

> Pay Dana Lee 20 dollars for lunch

The assistant shows a payment card with the payee, the amount, the reason and
the account to pay from. Check it, pick the account, and press **Allow**: your
device asks for your passkey, and that confirmation approves the payment. If
you dismiss the device prompt, the card stays and you can try again. See
[Payment step-up](../explanation/payment-step-up.md).

Payments need a passkey set up on the sign-in page, and work on the deployed
portal, not on a portal running on `localhost`. See
[Known issues](../known-issues.md).

## What you learned

- The assistant reads only through tools, with a token delegated from the
  customer.
- Reading data needs the customer's consent, which the customer can review and
  withdraw at any time.
- Moving money needs an explicit approval of the exact payment, made with a passkey.

## Next steps

- [Overview](../explanation/overview.md)
- [Delegation chain](../explanation/delegation-chain.md)
- [Chat API](../reference/chat-api.md)
