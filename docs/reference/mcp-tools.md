---
title: MCP tools
description: Every tool the banking MCP server publishes — inputs, outputs, required scopes, consent, and errors.
audience: [developers, agents]
last_reviewed: 2026-12-02
---

# MCP tools

The banking MCP server (`mcp-servers/banking`) publishes five tools over
Streamable HTTP at `<server>/mcp`. The agent is its only intended client.

The machine-readable contract is [`mcp-servers/banking/mcp-tools.json`](../../mcp-servers/banking/mcp-tools.json):
a snapshot of the server's `tools/list` result, with each tool's input and
output JSON Schema. The code in `mcp-servers/banking/src/ai_banking_mcp_server/tools/`
is the source of truth; [Interface specs](../../AGENTS.md#interface-specs) explains
how to regenerate the snapshot. Every input schema is closed
(`additionalProperties: false`), and every tool declares its `outputSchema`
and returns its result as `structuredContent`. See
[ADR 0011](../decisions/0011-tool-design-conventions.md).

## Summary

| Tool | Title | Arguments | Inbound scope | Bank scopes | Consent | Annotations |
|---|---|---|---|---|---|---|
| `get_accounts` | Get bank accounts | none | `apex:mcp:accounts:read` | `apex:bank:accounts:read`, `apex:bank:accounts:balances:read` | Account information: `ReadAccountsDetail`, `ReadBalances` | read-only, idempotent |
| `get_transactions` | Get account transactions | `account_id`, `limit`, `offset` | `apex:mcp:transactions:read` | `apex:bank:accounts:read`, `apex:bank:accounts:transactions:read` | Account information: `ReadTransactionsDetail`, `ReadAccountsDetail`, `ReadBalances` | read-only, idempotent |
| `get_payees` | Get saved payees | none | `apex:mcp:payees:read` | `apex:bank:payees:read` | None | read-only, idempotent |
| `get_products` | Get bank products | none | none | none (public) | None | read-only, idempotent |
| `make_payment` | Make a payment | `payee`, `amount`, `reason` | `apex:mcp:payments:write` | `apex:bank:payments:write` | Payment: `InitiatePayment`, one consent per payment | destructive, not idempotent |

All tools also carry `openWorldHint: true`.

- **Inbound scope:** must be on the token the agent presents. The tool returns
  an error when it is missing.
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
| Host check | The `Host` header must match `MCP_ALLOWED_HOSTS` (DNS-rebinding protection). Otherwise the server answers `421`. |

## get_accounts

Returns every account the signed-in customer holds, with its current balance.

**Arguments:** none.

**Output:** `accounts`, one object per account:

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

Returns the customer's transactions, newest first, for one account or for all
of them.

**Arguments:**

| Name | Type | Required | Description |
|---|---|---|---|
| `account_id` | string | No | The account's `id` from `get_accounts`, for example `acc-sav-8842`. Names and types are not accepted. Omit it to read every account. |
| `limit` | integer | No | Rows to return, 1–100. Default 10. A value outside the range is an error. |
| `offset` | integer | No | Rows to skip, for the next page. Default 0. |

**Output:**

| Field | Description |
|---|---|
| `transactions` | Newest first. Each has `date` (`YYYY-MM-DD`), `account` (the account's name), `description` (merchant or counterparty), `category`, `amount` (negative for money out) and `currency`. |
| `total` | Matching transactions across every page. |
| `nextOffset` | The `offset` for the next page, or `null` on the last page. |

There is no filtering by date, merchant, category or amount.

## get_payees

Returns the customer's saved payees, most recently paid first. Needs no consent:
the token's scope is the whole authorisation.

**Arguments:** none.

**Output:** `payees`, one object per payee:

| Field | Description |
|---|---|
| `name` | The value `make_payment` takes as `payee`. |
| `type` | For example `friend`, `utility` or `landlord`. |
| `bank` | The payee's bank. |
| `currency` | ISO 4217 code. |
| `lastPaidOn` | `YYYY-MM-DD`. |

The bank's payee `id` and `accountNumber` are not returned: no tool takes
either, and the account number belongs to a third party.

## get_products

Returns the bank's product catalogue: loans, mortgages and savings accounts,
with rates and limits. The catalogue is public, so the tool needs no scope of
its own, no consent and no bank token. The caller still needs a valid token
for the MCP server.

**Arguments:** none.

**Output:** `products`, one object per product:

| Field | Description |
|---|---|
| `name` | Product name. |
| `type` | `LOAN`, `MORTGAGE` or `SAVINGS`. |
| `description` | What the product is for. |
| `interestRate` | Annual rate, in percent. |
| `rateType` | `FIXED` or `VARIABLE`. |
| `minAmount`, `maxAmount` | Limits; `null` for none. |
| `termMonths` | `min` and `max`, or `null` when the product has no term. |
| `currency` | ISO 4217 code. |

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
| `pay_from` | string | No | The account the customer said to pay from, in their own words (`savings`, `my checking account`). Preselects that account on the approval card when exactly one of theirs matches by name or type; otherwise the first account is preselected. |

The customer chooses the funding account during approval; `pay_from` only preselects it.

**Rounds:** the tool returns one form before it pays, using MCP
multi-round-trip (`InputRequiredResult` with a sealed `requestState`):

| Round | Form key | Form fields | What happens |
|---|---|---|---|
| 1 | `payment_authorization` | `beneficiary`, `beneficiary_account` (the payee's bank and last four digits, when known), `amount_due` (with currency), `reason` (when given), `accountId` (required; choices in `description` as `id: label` joined by ` · `, each label with the last four digits and balance; `default` is the preselected account), `approve` (required, boolean), `passkey_challenge` (WebAuthn request options in `default`), `passkey_response` (required; the signed assertion). | The server starts ThunderID's step-up flow for the customer named by the token's `username` claim and returns the card with its challenge. The client signs the challenge when the customer approves, and sends `approve`, `accountId` and `passkey_response` as one answer. |
| 2 | none | none | A decline ends with no payment. Otherwise the server checks `accountId` is one of the customer's accounts, finishes the step-up (the assertion's subject must be the token's, and a password is refused), checks the payee's account number, bank and currency are unchanged (`PAYEE_CHANGED`), creates and approves a single-use payment consent, executes the payment at the bank, then revokes the consent. The consent is also revoked on any failure after approval. |

If the answer arrives more than 105 seconds after the card was issued (ThunderID
keeps a passkey challenge for 120), round 2 returns a fresh
`payment_authorization` card for the same payment instead, with the chosen
account kept and the message prefixed "That confirmation timed out, so here is
the payment again."

The step-up is passkey only. A customer without a passkey gets `PASSKEY_REQUIRED`.
See [Payment step-up](../explanation/payment-step-up.md).

**Output on success:**

| Field | Description |
|---|---|
| `paymentId` | The bank's reference for the payment. |
| `status` | `EXECUTED` once the money has moved. |
| `payee` | Payee name. |
| `amount` | Amount paid. |
| `reference` | The reason, or `null`. |
| `paidFrom` | The name of the account paid from. |
| `balanceAfter` | That account's balance after the payment. |
| `currency` | ISO 4217 code. |
| `executedAt` | ISO 8601 timestamp. |

## Errors

Tools report failures as execution errors: a result with `isError: true`
whose text is written for the model. Each message states whether anything
changed at the bank and what to do next. The technical detail goes to the
server log. Arguments that fail the input schema, such as `limit` above 100,
are reported the same way.

| Condition | Error says | Source |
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
| Customer cancels the payment card, or sets `approve` to `false` | No payment made. | `PAYMENT_DECLINED` |
| No passkey on the customer's account, or a password used instead | No payment made; set one up on the sign-in page. | `PASSKEY_REQUIRED` |
| The customer's accounts or the payment consent service unreachable | No payment made; try again later. | `PAYMENT_SERVICE_DOWN` |
| `accountId` is not one of the customer's accounts | No payment made; do not retry. | `tools/payments.py` |
| Step-up fails, or its subject is not the signed-in customer | No payment made. | `tools/payments.py` |
| Payee's account number, bank or currency changed after the card was shown | No payment made; call again so the customer sees the new details. | `PAYEE_CHANGED` |
| Payment approval expired or out of sequence | No payment made; start a fresh payment. | `PAYMENT_APPROVAL_STALE` |

## Related

- [Example exchanges](example-exchanges.md): a real `tools/list` and `tools/call`, including a consent round.
- [Chat API](chat-api.md): how the agent relays these forms to the portal.
- [Scopes and roles](scopes-and-roles.md)
- [Consent](../explanation/consent.md)
- [Add an MCP tool](../how-to/add-an-mcp-tool.md)
