---
title: Bank API
description: Summary of the Apex Bank API operations, the scopes each needs, and who calls them.
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# Bank API

The bank API is the bank's own REST interface, served by the mock bank
(`backends/mock-bank`). The source of truth is
[`backends/mock-bank/openapi.yaml`](../../backends/mock-bank/openapi.yaml)
(OpenAPI 3.0). It is written by hand and edited together with the mock bank.
See [Interface specs](../../AGENTS.md#interface-specs).

The mock bank does no authorization of its own. An API gateway in front of it
validates the bearer token (issuer: ThunderID, audience `urn:apex`) and enforces
the scopes below. All scopes listed on an operation are required.

## Callers

| Caller | Token |
|---|---|
| MCP server | A bank token exchanged per tool call and narrowed to that tool's scopes. See [MCP tools](mcp-tools.md). |
| Bank portal | The customer's own sign-in token. |

## Operations

| Method | Path | Operation ID | Summary | Required scopes |
|---|---|---|---|---|
| `GET` | `/accounts` | `accounts-GET` | List the customer's accounts and balances | `apex:bank:accounts:read`, `apex:bank:accounts:balances:read` |
| `GET` | `/transactions` | `transactions-GET` | List transactions, newest first | `apex:bank:accounts:read`, `apex:bank:accounts:transactions:read` |
| `GET` | `/payees` | `payees-GET` | List the customer's saved payees, most recently paid first | `apex:bank:payees:read` |
| `POST` | `/accounts/{accountId}/payments` | `payments-POST` | Execute a payment from an account | `apex:bank:payments:write` |
| `GET` | `/products` | `products-GET` | List the product catalogue | None |
| `GET` | `/health` | `health-GET` | Liveness probe | None |

### GET /transactions parameters

| Name | In | Type | Default | Description |
|---|---|---|---|---|
| `accountId` | query | string | none | Account to read. Omit it for activity across every account. |
| `limit` | query | integer | 10 | 1–100. |
| `offset` | query | integer | 0 | Paging offset. |

The response is a page: `{items, total, limit, offset}`.

### POST /accounts/{accountId}/payments body

| Field | Type | Required | Description |
|---|---|---|---|
| `payee` | string | Yes | Payee name. |
| `amount` | string or number | Yes | Positive amount in the account's currency. The MCP server sends a decimal string with at most two decimal places, so the authorised value reaches the bank without re-rounding. |
| `reference` | string | No | What the payment is for. |

The response is a payment record: `paymentId`, `status` (`EXECUTED`), `payee`,
`amount`, `reference`, `debtorAccount`, `balanceAfter`, `currency` and
`executedAt`. The mock bank debits the account and adds the payment to its
statement, in memory.

## Errors

| Status | When |
|---|---|
| `400` | `payee` or `amount` missing, or `amount` not a positive number. |
| `401` | Missing or invalid token (from the gateway). |
| `403` | Token lacks a required scope (from the gateway). |
| `404` | `Account not found`. |
| `422` | The account cannot cover the payment: `{error, balance, currency}`. |
| `500` | `Internal server error`. |

## Related

- [Scopes and roles](scopes-and-roles.md)
- [MCP tools](mcp-tools.md)
- [Configuration](configuration.md#mock-bank)
