---
title: Consent model
description: Consent elements, purposes, states and record fields in the Asgardeo consent store, and which tool needs which.
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# Consent model

Consents live in the Consent Management API v2 of Asgardeo, or WSO2 Identity
Server 7.3 or later, which exposes the same API at
`<org>/api/identity/consent-mgt/v2.0`.

| Who | What it does with consents |
|---|---|
| MCP server | Creates them, reads them before every gated call, records approvals given in chat, and revokes a payment consent once it is spent. |
| Consent portal | Lists them for the customer and records approve, reject and revoke. |

`platform/consent/asgardeo/seed.sh` seeds the elements and purposes below, then
prints the purpose IDs for `MCP_CONSENT__ACCOUNT_ACCESS_PURPOSE_ID` and
`MCP_CONSENT__PAYMENT_PURPOSE_ID`. It is idempotent: it looks everything up by
name first. To change the model, see
[Change consent purposes](../how-to/change-consent-purposes.md).

## Elements

| Element | Display name | Category | Shown on the chat form as |
|---|---|---|---|
| `ReadAccountsDetail` | Account details | `account` | Your account names and types |
| `ReadBalances` | Balances | `account` | Your current balances |
| `ReadTransactionsDetail` | Transaction history | `transaction` | Your transaction history |
| `InitiatePayment` | Make a payment | `payment` | Not shown; payments use their own form |

## Purposes

| Purpose | `type` | Elements (mandatory?) | Properties | MCP server setting |
|---|---|---|---|---|
| `account_information_access` | `AccountInformation` | `ReadAccountsDetail` (yes), `ReadBalances` (yes), `ReadTransactionsDetail` (no) | `displayName: Account information`, `recurring: true`, `maxValiditySeconds: 3600` | `MCP_CONSENT__ACCOUNT_ACCESS_PURPOSE_ID` |
| `payment_initiation` | `PaymentInitiation` | `InitiatePayment` (yes) | `displayName: Payment`, `singleUse: true`, `maxValiditySeconds: 600` | `MCP_CONSENT__PAYMENT_PURPOSE_ID` |

The consent portal picks a consent's layout from the purpose `type`.

## Elements per tool

| Tool | Purpose | Elements required in an `ACTIVE` consent |
|---|---|---|
| `get_accounts` | `account_information_access` | `ReadAccountsDetail`, `ReadBalances` |
| `get_transactions` | `account_information_access` | `ReadTransactionsDetail`, `ReadAccountsDetail`, `ReadBalances` |
| `get_payees` | none | none: the token's scope is the whole authorisation |
| `make_payment` | `payment_initiation` | `InitiatePayment`, in a new consent for each payment |

`tools/catalog.py` declares these, and they are transitive: a tool that takes an
account id also needs the account permissions.

A new account consent asks for the tool's own elements plus those of the other
tools the agent says this turn will use (`meta.planned_tools`), limited to what
the token's scopes allow. `ReadTransactionsDetail` is restricted: a turn gets it
only when it names `get_transactions` itself, never through another tool.

## States

| State | Meaning | Set by |
|---|---|---|
| `PENDING` | Created and waiting for the customer. The customer is the only authorizer. | MCP server, on create |
| `ACTIVE` | The customer approved it. | MCP server (approval in chat) or consent portal |
| `REJECTED` | The customer rejected it. | Consent portal |
| `REVOKED` | Withdrawn by the customer, replaced by a newer consent, or a payment consent spent. | Consent portal, MCP server, or the API's replace rule |
| `EXPIRED` | Past `expiryTime`. | Consent store |

The MCP server approves only a `PENDING` consent: the API itself would also move
a `REVOKED` or `REJECTED` consent back to `ACTIVE`.

## Replace rule

Creating a consent for the same subject, service and purpose revokes the
previous one, even when it is `ACTIVE`. `serviceId` is the agent, so a customer
has at most one live consent per agent and purpose.

Consequence: when a customer with an `ACTIVE` balances-only consent asks for
transactions, the server creates a new `PENDING` consent covering accounts,
balances and transactions, and the old consent is revoked at once. Until the
customer approves the new one, they have no `ACTIVE` account consent.

## Validity

| Consent | Default | Setting |
|---|---|---|
| Account information | 3600 seconds | `MCP_CONSENT__VALIDITY_SECONDS` |
| Payment | 600 seconds, single use | `MCP_CONSENT__PAYMENT_VALIDITY_SECONDS` |

## Record fields

What the MCP server writes on each consent:

| Field | Value |
|---|---|
| `subjectId` | The customer's ThunderID `sub` |
| `serviceId` | The agent (`act.sub` of the inbound token), `apex-banking-agent` |
| `language` | `MCP_CONSENT__LANGUAGE`, default `en`. Required: without it the API returns `500`. |
| `expiryTime` | Epoch milliseconds |
| `authorizations` | `[{userId: <sub>, type: "USER"}]`, which starts the consent as `PENDING` |
| `purposes` | One purpose with only the requested elements |

`properties` (all values are strings; empty values are left out):

| Key | When | Used for |
|---|---|---|
| `subject`, `subjectName` | Always | "You" |
| `applicationId`, `applicationName` | Always | The app the customer used (`MCP_CONSENT__APPLICATION_ID`, `MCP_CONSENT__APPLICATION_NAME`) |
| `agentId`, `agentName` | Always | The agent (`MCP_CONSENT__AGENT_NAME`) |
| `conversationId` | Optional | Tracing |
| `payee`, `payeeAccountNumber`, `payeeBank`, `amount`, `currency`, `reference`, `stepUp` | Payments | The payment card; checking the executed payment against what was approved |
| `debtorAccountId`, `debtorAccountName`, `debtorAccountNumber` | Set on approval | The payment's "from" account |
| `decidedAt` | Set by the consent portal | Activity timeline |

## API behaviour to design around

Observed against the live API:

- Creation returns only the id. List rows carry no elements, so each consent is read with `GET`.
- A `PATCH` of `properties` replaces the whole map. Read, merge, then write.
- Mandatory elements are not enforced on create.
- Elements and purposes cannot be deleted once a consent references them (`409`).
- `POST /consents/{id}/revoke` needs a body (`{}`). Without one it returns `411`.
- Listings are oldest first, and cursor `links` are absolute URLs.

## Related

- [Consent](../explanation/consent.md)
- [MCP tools](mcp-tools.md)
- [Configuration](configuration.md#mcp-server)
