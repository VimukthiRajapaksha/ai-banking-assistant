---
title: MCP tools
description: Every tool the banking MCP server publishes — inputs, outputs, required scopes, consent, and errors.
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# MCP tools

The banking MCP server (`mcp-servers/banking`) publishes four tools over
Streamable HTTP at `<server>/mcp`. The agent is its only intended client.

The machine-readable contract is [`mcp-servers/banking/mcp-tools.json`](../../mcp-servers/banking/mcp-tools.json):
a snapshot of the server's `tools/list` result, with each tool's input and
output JSON Schema. The code in `mcp-servers/banking/src/ai_banking_mcp_server/tools/`
is the source of truth; [Interface specs](../../AGENTS.md#interface-specs) explains
how to regenerate the snapshot.

## Summary

| Tool | Title | Arguments | Inbound scope | Bank scopes | Consent | Annotations |
|---|---|---|---|---|---|---|
| `get_accounts` | Get bank accounts | none | `apex:mcp:accounts:read` | `apex:bank:accounts:read`, `apex:bank:accounts:balances:read` | Account information: `ReadAccountsDetail`, `ReadBalances` | read-only, idempotent |
| `get_transactions` | Get account transactions | `account_id`, `limit` | `apex:mcp:transactions:read` | `apex:bank:accounts:read`, `apex:bank:accounts:transactions:read` | Account information: `ReadTransactionsDetail`, `ReadAccountsDetail`, `ReadBalances` | read-only, idempotent |
| `get_payees` | Get saved payees | none | `apex:mcp:payees:read` | `apex:bank:payees:read` | None | read-only, idempotent |
| `make_payment` | Make a payment | `payee`, `amount`, `reason` | `apex:mcp:payments:write` | `apex:bank:payments:write` | Payment: `InitiatePayment`, one consent per payment | destructive, not idempotent |

All tools also carry `openWorldHint: true`.

- **Inbound scope:** must be on the token the agent presents. The tool returns
  a refusal message when it is missing.
- **Bank scopes:** the scopes of the bank token the server mints for that one
  tool call.
- **Consent:** the consent elements that must be granted in an `ACTIVE`
  consent before the tool reads anything. See [Consent model](consent-model.md).

The scope and permission mapping lives in `tools/catalog.py`.

## Authentication

| Requirement | Value |
|---|---|
| Header | `Authorization: Bearer <token>`. A token exchanged by the agent for the MCP audience, with `sub` = customer and `act.sub` = agent. |
| Token check | Signature against the issuer's JWKS, audience `MCP_INBOUND_OAUTH__AUDIENCE`, and any `MCP_INBOUND_OAUTH__REQUIRED_SCOPES`. |
| Optional header | `X-Agent-Actor-Token: <token>`: the agent's own actor token. With it the bank token carries the three-level `act` chain. Without it the bank token has no `act`. |
| Host check | The `Host` header must match `MCP_ALLOWED_HOSTS` (DNS-rebinding protection). Otherwise the server answers `421`. |

## get_accounts

Returns every account the signed-in customer holds, with its current balance.

**Arguments:** none.

**Output:** a list, one object per account:

| Field | Description |
|---|---|
| `id` | Account identifier. `get_transactions` takes it as `account_id`. |
| `accountNumber` | The number the customer knows the account by. |
| `name` | Account name. |
| `type` | For example `CURRENT` or `SAVINGS`. |
| `currency` | ISO 4217 code. |
| `balance` | Number in that currency. |

This is the only source of account ids. It returns no transactions or payees.

## get_transactions

Returns transactions on one account, newest first.

**Arguments:**

| Name | Type | Required | Description |
|---|---|---|---|
| `account_id` | string | Yes | The account's `id` from `get_accounts`, for example `acc-sav-8842`. Names and types are not accepted. |
| `limit` | integer | No | Maximum rows. Default 10. Values outside 1–100 are clamped. |

**Output:** a list, one object per transaction:

| Field | Description |
|---|---|
| `id` | Transaction identifier. |
| `accountId`, `accountName`, `accountNumber` | The account. |
| `date` | `YYYY-MM-DD`. |
| `description` | Merchant or counterparty. |
| `category` | Transaction category. |
| `amount` | Negative for money out, positive for money in. |
| `currency` | ISO 4217 code. |

An empty list means the account has no transactions. There is no filtering by
date, merchant, category or amount. One call reads one account.

## get_payees

Returns the customer's saved payees, most recently paid first. Needs no consent:
the token's scope is the whole authorisation.

**Arguments:** none.

**Output:** a list, one object per payee:

| Field | Description |
|---|---|
| `id` | Payee identifier. |
| `name` | The value `make_payment` takes as `payee`. |
| `type` | For example `friend`, `utility` or `landlord`. |
| `bank` | The payee's bank. |
| `accountNumber` | May arrive as a masked placeholder. Not needed to pay. |
| `currency` | ISO 4217 code. |
| `lastPaidOn` | `YYYY-MM-DD`. |

## make_payment

Sends one payment from the customer's account to one of their saved payees.
It moves real money and cannot be undone. Each call is exactly one payment, so
a repeated call is a second payment.

**Arguments:**

| Name | Type | Required | Description |
|---|---|---|---|
| `payee` | string | Yes | A payee `name` exactly as returned by `get_payees`. |
| `amount` | string | Yes | Positive number with at most two decimal places, for example `100` or `1250.50`. A leading `$`, `£`, `€`, `USD`, `EUR` or `GBP` and thousands separators are removed. Never converted or rounded. |
| `reason` | string | No | What the payment is for. Shown on the approval and written to the statement. Empty when the customer has not said. |

The funding account is not an argument. The customer chooses it during approval.

**Rounds:** the tool returns a form twice before it pays, using MCP
multi-round-trip (`InputRequiredResult` with a sealed `requestState`):

| Round | Form key | Form fields | What happens |
|---|---|---|---|
| 1 | `payment_step_up` | Passkey: `passkey_challenge` (WebAuthn request options in `default`), `passkey_response` (required). Password: `password` (required). | The server starts ThunderID's step-up flow for the customer named by the token's `username` claim. |
| 2 | `payment_authorization` | `beneficiary`, `amount_due`, `reason` (when given), `accountId` (required; choices in `description` as `id: label` joined by ` · `), `approve` (required, boolean). | After a successful step-up, the server creates a `PENDING` payment consent and asks the customer to approve it. |
| 3 | none | none | On approval, the server approves the consent, executes the payment at the bank, then revokes the consent. |

When `MCP_STEPUP__REQUIRE_PASSKEY` is `true`, the password fallback is refused.
See [Payment step-up](../explanation/payment-step-up.md).

**Output on success:** the bank's payment record:

| Field | Description |
|---|---|
| `paymentId` | Payment identifier. |
| `status` | Payment status. |
| `payee` | Payee name. |
| `amount` | Amount paid. |
| `reference` | The reason, when given. |
| `debtorAccount` | The account paid from. |
| `balanceAfter` | Balance of that account after the payment. |
| `currency` | ISO 4217 code. |
| `executedAt` | Execution time. |

## Errors

Tools report failures as a text result written for the model. Each message
states whether anything changed at the bank and what to do next. The
technical detail goes to the server log.

| Condition | Result says | Source |
|---|---|---|
| No signed-in customer on the request | Do not retry; ask the customer to sign in again. | `messages.NO_SESSION` |
| Inbound token lacks the tool's scope | Refused; retrying will not help. | `messages.missing_scope` |
| Consent service unreachable | Temporary; try again in a few minutes. | `messages.CONSENT_SERVICE_DOWN` |
| Bank token could not be minted | Bank did not grant access; try again shortly. | `messages.BANK_ACCESS_FAILED` |
| Approval expired or mismatched | Call the tool again for a fresh approval. | `messages.STALE_APPROVAL` |
| Approval belongs to another session | Rejected; start again. | `messages.FOREIGN_APPROVAL` |
| Customer declined the consent | Nothing accessed; call again only if asked. | `messages.ACCESS_DECLINED` |
| Bank returns `401` | Access discarded; call once more. | `messages.bank_api_failure` |
| Bank returns `403` | Refused for this session. | `messages.bank_api_failure` |
| `get_transactions` with an unknown `account_id` (bank `404`) | Call `get_accounts` and pass an `id` from it. | `messages.bank_api_failure` |
| `make_payment` without `payee` or `amount`, or with an invalid amount | No payment made; ask the customer. | `tools/payments.py` |
| Token has no `username` claim | No payment made; sign in again. | `tools/payments.py` |
| Customer cancels a payment form, or sets `approve` to `false` | No payment made. | `PAYMENT_DECLINED` |
| Passkey required but none enrolled | No payment made; add a passkey first. | `PASSKEY_REQUIRED` |
| Step-up or payment consent service unreachable | No payment made; try again later. | `PAYMENT_SERVICE_DOWN` |
| Payment approval expired or out of sequence | No payment made; start a fresh payment. | `PAYMENT_APPROVAL_STALE` |

## Related

- [Chat API](chat-api.md): how the agent relays these forms to the portal.
- [Scopes and roles](scopes-and-roles.md)
- [Consent](../explanation/consent.md)
- [Add an MCP tool](../how-to/add-an-mcp-tool.md)
