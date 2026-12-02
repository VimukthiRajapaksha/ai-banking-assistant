---
title: Overview
description: What the Apex Banking AI Assistant does, who it is for, and what it deliberately does not do.
audience: [developers, operators, agents]
last_reviewed: 2026-12-02
---

# Overview

The Apex Banking AI Assistant lets a bank customer manage their money by
chatting. It is a reference implementation: Apex Bank is fictional and the bank
behind it is a mock, but the identity, consent and payment controls are built
the way a real bank would need them.

## What a customer can do

| Ask | What happens |
|---|---|
| "What are my balances?" | The agent lists the customer's accounts and balances. |
| "Show my last three transactions on checking." | The agent finds the account the customer means and reads its transactions. |
| "Who can I pay?" | The agent lists the customer's saved payees. |
| "Pay Dana $100 for dinner." | The agent prepares a payment to a saved payee; the customer checks it and approves it with a passkey. |

Customers use two web apps:

- **Bank portal**: the customer's accounts, with the chat in a side panel.
- **Consent portal**: every consent the customer has given the assistant, with
  the option to withdraw it.

## How it keeps the customer in control

The assistant is built on three promises. Each is enforced by a different part
of the system, so a fault in one does not break the others.

1. **It acts only as the customer, never as itself.** Every call carries a
   token for the signed-in customer. The agent and the MCP server exchange that
   token for narrower ones and add themselves to its `act` claim, so the bank
   can see who acted for whom. See [Delegation chain](delegation-chain.md).
2. **It reads only what the customer approved.** Before the first read of a kind
   of data, the customer approves a consent in the chat. The consent is stored,
   reused until it expires, and can be withdrawn at any time. See
   [Consent](consent.md).
3. **It moves money only with a fresh passkey and an explicit approval.** Each
   payment is shown on one card, with the exact payee, amount and source
   account, and the customer approves it with a passkey in the same press. An
   earlier approval never covers a new payment.
   See [Payment step-up](payment-step-up.md).

## What it does not do

These limits are deliberate:

- **No new payees.** It pays only payees the customer has already saved.
- **No answers it cannot ground.** Everything it says about the customer's money
  comes from a tool result. If a tool fails, it says so instead of guessing.
- **No approvals on the customer's behalf.** Consent and payment approvals come
  from the customer through the portal, never from the model.
- **No general chat.** It is instructed to decline requests unrelated to the
  customer's banking. The instruction is advisory; see
  [Known issues](../known-issues.md).
- **No identifiers from the customer.** It matches accounts and payees the
  customer describes in words against tool results, and asks only when the
  choice is genuinely ambiguous.

## Where to go next

- [Architecture](architecture.md): the components and how a request flows.
- [Your first conversation](../tutorials/first-conversation.md): try it.
- [Known issues](../known-issues.md): what does not work yet.
