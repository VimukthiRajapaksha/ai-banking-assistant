# Apex Bank Backend

A stand-in for the bank's own REST API. It serves the retail assistant (accounts,
transactions, payees, payments, products) and the SME loan demo (loan
applications, business customers, a credit calculator).

It does little authorization of its own. An API gateway in front of it validates the
bearer token and enforces each operation's scopes. The loan operations add the rules
the gateway cannot express, read from the token the gateway forwards (the signature is
not checked here, so this service must be reachable only through the gateway):

- **Who is calling.** A token with a scope under `apex:bank:loans:own:` is an *owner*; one
  under `apex:bank:loans:staff:` is *staff* (a credit officer); the older scopes
  `apex:bank:loans:create|read|update` are *system* (the lending MCP server). Owner wins
  over everything else in one token, and a token that is none of them is refused.
- **An owner** creates an application for their own business (the token's `business_id`),
  reads only their own, and changes one only through `POST /applications/{id}/papers` (while
  it waits for papers) and `POST /applications/{id}/acceptance` (while it is approved). They get
  an owner view: nothing the agents wrote, and the internal statuses shown as `IN_REVIEW`.
- **Staff** read everything and may only edit the recommendation's `officerEdit`, send an
  application back (with a note), approve or decline (these two need
  `apex:bank:loans:decide`, and the backend builds the terms and stamps who decided), each
  from the right status. Nobody can decide on their own application.
- **System** callers keep the original behaviour: whoever does a step PATCHes the status that
  follows. Setting `APPROVED` or `DECLINED`, or writing `decision`, needs the decide scope.
- Papers are PDFs only, up to 5,000,000 bytes each, and are served as downloads.

**Deploy with the gateway change.** A loan request with no forwarded token is now refused, including a system caller's, so the bank API's `jwt-auth` must set `forwardToken: true` on every loan operation (today only `PATCH /applications/{id}` does) before or with this backend, or the lending MCP server's reads fail.

For a local run without a gateway, set `BANK_BACKEND_ALLOW_NO_TOKEN=true`: a request with no
token then counts as a system caller, but only while `HOST` is a loopback address.
`BANK_BACKEND_REQUIRED_PAPERS` (default `annual_accounts,tax_return,bank_statements`) names the
papers an owner is asked for; keep it in step with the lending MCP server's
`LENDING_MCP_REQUIRED_PAPERS`. Run the tests with `npm test`.

All data is in memory. Payments debit the account and are added to its
statement, and each loan application is a single document with its papers,
figures, recommendation and decision inside it. `POST /reset` puts everything back
to its defaults, with no applications, so a walkthrough can be run again.
Transaction dates are computed from the current date at run time, so the data
always reads as recent activity.

## Credit calculator

`POST /credit/assessment` takes the amount, the term in years and the monthly
cash the business has left. It uses three simple rules:

1. **Monthly repayment:** the standard loan formula at a fixed 8.5% a year.
   $250,000 over 7 years is $3,959 a month.
2. **Cash cover:** the monthly cash left, divided by the monthly repayment,
   rounded to two decimals. It answers "how many times over can the business
   pay this?"
3. **Verdict:** 1.5 or more is `COMFORTABLE`, 1.1 up to 1.5 is `TIGHT`, and
   below 1.1 is `NOT_AFFORDABLE` (reason code `CASH_COVER_BELOW_1_1`).

There is no risk grade and no rate table. Every number in a recommendation comes
from this endpoint, never from an AI model.

## Sample data

| Business | Asks for | Cash left each month | Result |
|---|---|---|---|
| GreenLeaf Packaging Ltd (`biz-greenleaf`) | $250,000 | about $6,055, one large one-off sale set aside | 1.18 (tight) over 5 years, 1.53 (comfortable) over 7 |
| Northside Print Co (`biz-northside`) | $400,000 | about $4,990, three overdraft fees | below 1.1 at any term |
| Harbour Foods (`biz-harbour`) | none | none | carries a watch-list match |

Each of the first two has 12 months of account activity (about 70 transactions).
All figures are invented.

## Install

Requires Node.js 22.

```bash
npm install
```

## Configuration

Copy `.env.example` to `.env`. It sets `HOST` and `PORT` (default
`127.0.0.1:18030`; use `0.0.0.0` in a container). See
[docs/reference/configuration.md#bank-backend](../../docs/reference/configuration.md#bank-backend).

## Run

```bash
npm start          # or: npm run dev, to restart on changes
```

## Test

There are no automated tests. `GET /health` returns `{"status": "ok", "timestamp": ...}`.
After a change, call the operations you touched and compare the retail
responses with their earlier values; `POST /reset` clears what a run leaves behind.

## Interface

- [`openapi.yaml`](openapi.yaml): the bank API contract. Hand-written; update it
  together with `src/server.js`.
- Reference: [docs/reference/bank-api.md](../../docs/reference/bank-api.md).

## Source layout

```text
src/
  server.js       Express app, the retail routes and the error handler
  store.js        All mutable state (accounts, payments, applications), the
                  functions that read or change it, the shared transaction
                  filter, and reset()
  logging.js      Request logging, stamped with the session, trace and span ids.
                  Request bodies are not logged
  routes/
    loans.js      Loan applications: create, list, get, PATCH, download a paper
    businesses.js Business customer record and transactions
    credit.js     The credit calculator
    reset.js      POST /reset
  data/           Seed data only
    accounts.js   Accounts and their transactions, stored as day offsets
    payees.js     Saved payees
    products.js   The product catalogue
    businesses.js Business customer records
    business-transactions.js  12 months of activity per business, from a few recurring items
    utils.js      Date helpers resolved at request time
```

## Documentation

- [Bank API](../../docs/reference/bank-api.md)
- [Documentation index](../../docs/index.md)
