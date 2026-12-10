---
title: Bank API
description: Summary of the Apex Bank API operations, the scopes each needs, and who calls them.
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# Bank API

The bank API is the bank's own REST interface, served by the bank backend
(`backends/bank-backend`). The source of truth is
[`backends/bank-backend/openapi.yaml`](../../backends/bank-backend/openapi.yaml)
(OpenAPI 3.0). It is written by hand and edited together with the bank backend.
See [Interface specs](../../AGENTS.md#interface-specs).

The bank backend does no authorization of its own. An API gateway in front of it
validates the bearer token (issuer: ThunderID, audience `urn:apex`) and enforces
the scopes below. All scopes listed on an operation are required.

## Callers

| Caller | Token |
|---|---|
| MCP server | A bank token exchanged per tool call and narrowed to that tool's scopes. See [MCP tools](mcp-tools.md). |
| Bank portal | The customer's own sign-in token. |
| Lending web app, lending MCP server | Loan applications, business customers and the credit calculator. See [SME lending](../sme-lending/index.md). |

## Operations

| Method | Path | Operation ID | Summary | Required scopes |
|---|---|---|---|---|
| `GET` | `/accounts` | `accounts-GET` | List the customer's accounts and balances | `apex:bank:accounts:read`, `apex:bank:accounts:balances:read` |
| `GET` | `/transactions` | `transactions-GET` | List transactions, newest first | `apex:bank:accounts:read`, `apex:bank:accounts:transactions:read` |
| `GET` | `/payees` | `payees-GET` | List the customer's saved payees, most recently paid first | `apex:bank:payees:read` |
| `POST` | `/accounts/{accountId}/payments` | `payments-POST` | Execute a payment from an account | `apex:bank:payments:write` |
| `GET` | `/products` | `products-GET` | List the product catalogue | None |
| `GET` | `/health` | `health-GET` | Liveness probe | None |
| `POST` | `/applications` | `applications-POST` | Submit a loan application | `apex:bank:loans:create` |
| `GET` | `/applications` | `applications-GET` | List applications, newest change first | `apex:bank:loans:read` |
| `GET` | `/applications/{id}` | `application-GET` | Get one application | `apex:bank:loans:read` |
| `PATCH` | `/applications/{id}` | `application-PATCH` | Change an application | `apex:bank:loans:update`, and `apex:bank:loans:decide` for a decision |
| `GET` | `/applications/{id}/documents/{docId}` | `application-document-GET` | Download one stored paper | `apex:bank:loans:read` |
| `GET` | `/businesses/{id}` | `business-GET` | Get a business customer's record | `apex:bank:business:read` |
| `GET` | `/businesses/{id}/transactions` | `business-transactions-GET` | List a business account's transactions | `apex:bank:business:transactions:read` |
| `POST` | `/credit/assessment` | `credit-assessment-POST` | Assess a loan with the credit calculator | `apex:bank:credit:assess` |
| `POST` | `/reset` | `reset-POST` | Put all data back to its defaults | `apex:bank:data:reset` |

### GET /transactions parameters

| Name | In | Type | Default | Description |
|---|---|---|---|---|
| `accountId` | query | string | none | Account to read. Omit it for activity across every account. |
| `limit` | query | integer | 10 | 1–100. A missing, zero or non-numeric value uses the default, a negative value counts as 1, and a larger value is lowered to 100. Nothing is rejected. |
| `offset` | query | integer | 0 | Paging offset. A negative or non-numeric value counts as 0. |
| `from` | query | date | none | First day to include, `YYYY-MM-DD`, inclusive. |
| `to` | query | date | none | Last day to include, `YYYY-MM-DD`, inclusive. Not before `from`. |

The response is a page: `{items, total, limit, offset}`. The dates narrow the
list before it is paged, so `total` counts the matches.
`GET /businesses/{id}/transactions` takes the same parameters, with a default
`limit` of 100 and a maximum of 200.

### POST /accounts/{accountId}/payments body

| Field | Type | Required | Description |
|---|---|---|---|
| `payee` | string | Yes | Payee name. |
| `amount` | string or number | Yes | Positive amount in the account's currency. The MCP server sends a decimal string with at most two decimal places, so the authorised value reaches the bank without re-rounding. |
| `reference` | string | No | What the payment is for. |

The response is a payment record: `paymentId`, `status` (`EXECUTED`), `payee`,
`amount`, `reference`, `debtorAccount`, `balanceAfter`, `currency` and
`executedAt`. The bank backend debits the account and adds the payment to its
statement, in memory.

### Loan applications

An application is one document: its papers, figures, recommendation and decision
are inside it, and its `status` says where it stands. The statuses are
`SUBMITTED`, `WAITING_FOR_OWNER`, `PAPERS_COMPLETE`, `ANALYSIS`,
`READY_FOR_DECISION`, `APPROVED`, `DECLINED`, `ACCEPTED` and `MANUAL_WORK`.

`PATCH` takes only the fields that change. Simple fields replace the old value;
`checklist`, `figures`, `recommendation` and `decision` merge into the stored
object, one level deep; `documents` are added to the existing ones. There are no
transition rules. Setting `status` to `APPROVED` or `DECLINED`, or sending
`decision`, also needs the `apex:bank:loans:decide` scope. The backend checks it
in the token the gateway forwards, which needs `forwardToken` on that operation.
The order of checks is: unknown id (404), then the scope (403), then the body (400).
See [ADR 0019](../decisions/0019-application-is-one-document.md).

### Credit calculator

`POST /credit/assessment` takes `amount`, `termYears` and `monthlyCashAvailable`
and returns `monthlyRepayment`, `rate` (a fixed 0.085), `cashCover`, `verdict`
and `reasonCodes`. The repayment is the standard loan formula. Cash cover is the
monthly cash divided by the repayment, rounded to two decimals: 1.5 or more is
`COMFORTABLE`, 1.1 up to 1.5 is `TIGHT`, below 1.1 is `NOT_AFFORDABLE`.

### Reset

`POST /reset` restores the accounts, drops every payment and every application,
and returns `204`. It resets this service's data only.

## Errors

| Status | When |
|---|---|
| `400` | `payee` or `amount` missing, or `amount` not a positive number. A bad `from` or `to` date, or `from` after `to`. An invalid loan application or `PATCH` body (for example an unknown or missing `businessId`), or a malformed JSON body. |
| `401` | Missing or invalid token (from the gateway). |
| `403` | Token lacks a required scope (from the gateway), or a loan decision without `apex:bank:loans:decide` (from the backend). |
| `404` | `Account not found`, or no such application, document or business, or a path that does not exist (`{error: "Not found"}`). |
| `413` | A request body over the limit (15 MB on `/applications`, 100 KB elsewhere). |
| `422` | The account cannot cover the payment: `{error, balance, currency}`. |
| `500` | `Internal server error`. |

## Related

- [Scopes and roles](scopes-and-roles.md)
- [MCP tools](mcp-tools.md)
- [Configuration](configuration.md#bank-backend)
- [SME lending](../sme-lending/index.md)
