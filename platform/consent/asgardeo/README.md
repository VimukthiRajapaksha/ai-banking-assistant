# Consent model on Asgardeo

Consents are stored in Asgardeo's
[Consent Management API v2](https://wso2.com/identity-platform/docs/apis/consent-management-v2-api-definition/).
The MCP server writes them. The consent portal (`apps/consent-portal`) shows
them to the customer and records the customer's decisions.

## Setup

1. In Asgardeo, create a machine-to-machine (M2M) application and authorize it
   for the Consent Management API v2.
2. Copy `.env.example` to `.env` and fill it in.
3. Run `./seed.sh`. It creates the elements and purposes below and prints the
   purpose IDs for the MCP server. Re-running it is safe: everything is looked
   up by name first.
4. Optional: run `SUBJECT=<thunderid sub> ./sample-consents.sh` to create a
   realistic set of consents to view in the portal.

Requires `curl` and `jq`.

## Elements and purposes

| Element | Display name | Category |
|---|---|---|
| `ReadAccountsDetail` | Account details | account |
| `ReadBalances` | Balances | account |
| `ReadTransactionsDetail` | Transaction history | transaction |
| `InitiatePayment` | Make a payment | payment |

| Purpose | `type` | Elements (mandatory?) | Properties |
|---|---|---|---|
| `account_information_access` | `AccountInformation` | accounts ✓, balances ✓, transactions ✗ | `displayName`, `recurring`, `maxValiditySeconds=3600` |
| `payment_initiation` | `PaymentInitiation` | payment ✓ | `displayName`, `singleUse`, `maxValiditySeconds=600` |

The portal chooses how to display a consent from the purpose `type`.

## Consent contract

What the MCP server writes on each consent:

| Field | Value |
|---|---|
| `subjectId` | The customer's ThunderID `sub` |
| `serviceId` | The agent's client ID (`apex-banking-agent`) |
| `language` | `en`. **Always send it**: without it Asgardeo answers 500 |
| `expiryTime` | Epoch ms |
| `authorizations` | `[{userId: <sub>, type: "USER"}]`. Starts the consent as `PENDING` |
| `purposes` | One purpose, and only the elements actually granted |

`properties` (all values are strings):

| Key | When | Shown as |
|---|---|---|
| `subject`, `subjectName` | always | You |
| `applicationId`, `applicationName` | always | App |
| `agentId`, `agentName` | always | Agent |
| `conversationId` | optional | (trace only) |
| `payee`, `payeeAccountNumber`, `payeeBank`, `amount`, `currency`, `reference`, `stepUp` | payments | Payment card |
| `debtorAccountId`, `debtorAccountName`, `debtorAccountNumber` | set on approval | Payment's From account |
| `decidedAt` | set by the portal on approve/reject | Activity timeline |

## Asgardeo behaviour to design around

Each of these was observed against the live API:

- **One live consent per (subject, service, purpose).** Creating a new consent
  revokes the previous one, even if it was `ACTIVE`. Its authorizations keep
  their state, which is how the portal tells *Replaced* apart from *Revoked*.
- **No transition checks.** A PATCH can move a consent from REVOKED to ACTIVE,
  from ACTIVE to REJECTED, or add a new authorizer. Writers must check the
  state themselves before changing it.
- **PATCH `properties` replaces the whole map.** Read the current map, merge
  into it, then write.
- **Mandatory elements are not enforced** when a consent is created.
- **Elements and purposes cannot be deleted** once a consent references them
  (409).
- Listings are oldest first, and cursor `links` are absolute URLs.
