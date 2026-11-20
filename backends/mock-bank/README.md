# Apex Mock Bank

A stand-in for the bank's own REST API, exposing only the operations the
assistant and the portal use.

It does no authorization of its own. An API gateway in front of it validates the
bearer token and enforces each operation's scopes. Payments debit the account
and are added to its statement, in memory, so the data resets on restart.
Transaction dates are computed from the current date at run time, so the data
always reads as recent activity.

## Install

Requires Node.js 22.

```bash
npm install
```

## Configuration

Copy `.env.example` to `.env`. It sets `HOST` and `PORT` (default
`127.0.0.1:18030`; use `0.0.0.0` in a container). See
[docs/reference/configuration.md#mock-bank](../../docs/reference/configuration.md#mock-bank).

## Run

```bash
npm start          # or: npm run dev, to restart on changes
```

## Test

There are no automated tests. `GET /health` returns `{"status": "ok", "timestamp": ...}`.

## Interface

- [`openapi.yaml`](openapi.yaml): the bank API contract. Hand-written; update it
  together with `src/server.js`.
- Reference: [docs/reference/bank-api.md](../../docs/reference/bank-api.md).

## Source layout

```text
src/
  server.js       Express app and routes
  logging.js      Request logging, stamped with the session, trace and span ids
  data/
    accounts.js   Accounts and their transactions, stored as day offsets
    payees.js     Saved payees
    products.js   The product catalogue
    utils.js      Date helpers resolved at request time
```

## Documentation

- [Bank API](../../docs/reference/bank-api.md)
- [Documentation index](../../docs/index.md)
