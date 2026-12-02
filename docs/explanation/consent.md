---
title: Consent
description: How the assistant asks for, stores, reuses, replaces and withdraws the customer's consent to read their data.
audience: [developers, operators, agents]
last_reviewed: 2026-12-02
---

# Consent

Scopes say what the assistant *could* do. Consent says what the customer
*agreed* it may do. The MCP server checks both before it reads any data.

## Where consents live

Consents are stored in Asgardeo Consent Management v2, outside the assistant.
The MCP server creates and reads them; the consent portal lists them and lets
the customer withdraw them. Storing them in a dedicated consent service, rather
than in the MCP server, means the customer has one place to see and revoke every
approval.

The consent model has two purposes:

| Purpose | Covers | Used by |
|---|---|---|
| Account information | Accounts and balances (required), transactions (optional element) | `get_accounts`, `get_transactions` |
| Payment initiation | One payment | `make_payment` |

`get_payees` needs no consent. A payee list is the customer's own address
book and reveals no balances or activity, and asking for consent there would
put a form in front of every payment before the payment's own approval.

Exact element and purpose definitions are in
[Consent model](../reference/consent-model.md).

## The life of a consent

```mermaid
stateDiagram-v2
  [*] --> PENDING: tool needs data, no consent covers it
  PENDING --> ACTIVE: customer approves in the chat
  ACTIVE --> REVOKED: customer withdraws it in the consent portal
  ACTIVE --> REVOKED: a broader consent for the same purpose is created
  PENDING --> REVOKED: replaced before approval
  ACTIVE --> [*]: expires
```

1. **Ask.** A tool needs data. The MCP server looks for an active consent that
   covers every element the turn needs. If there is none, it creates a
   `PENDING` consent for those elements and returns an approval prompt instead
   of data.
2. **Approve.** The agent relays the prompt to the portal. The customer approves
   it; the MCP server marks the consent `ACTIVE` and the turn resumes with the
   data.
3. **Reuse.** Later turns that need the same elements reuse the active consent
   with no prompt.
4. **Widen.** A turn that needs more (for example transactions after balances)
   creates a new consent covering everything needed. Asgardeo revokes the older
   consent for the same purpose when the new one is created, so for a moment the
   customer has one `PENDING` consent and no `ACTIVE` one, until they approve.
5. **Withdraw.** The customer revokes a consent in the consent portal. The next
   read asks again.

A payment consent has a shorter life. `make_payment` creates it and approves
it in one step, only after the customer has approved the payment card with
their passkey, so a declined card leaves nothing `PENDING`. It is revoked once
the payment is made, or on any failure after approval. It records the approval
for the consent portal and the audit trail; the gateway and the bank do not
check payments against it. See [Payment step-up](payment-step-up.md).

The agent asks for every tool a request needs in its plan line, so one
request produces one approval prompt, not one per tool. See
[Agent behaviour](agent-behaviour.md).

## Why the MCP server records the approval

The customer approves in the chat; the portal sends the answer to the agent,
the agent passes it to the MCP server with the resumed tool call, and the MCP
server marks the consent approved. That puts the agent (as the relay) and the
MCP server inside the trust boundary for approvals: a compromised agent process
or MCP server could approve on the customer's behalf. Prompt injection cannot:
the approval prompt never enters the model's context, and no tool argument
reaches the approval. The alternative, having
the customer approve in a page the consent service hosts, would add a redirect
to every first read. The trade-off is recorded in
[ADR 0002](../decisions/0002-mcp-server-records-approvals.md).

## Related

- [Payment step-up](payment-step-up.md): payments use a per-payment consent.
- [Consent model](../reference/consent-model.md)
- [Change consent purposes](../how-to/change-consent-purposes.md)
