# Consent Portal

Where an Apex Bank customer sees what they have allowed the AI assistant to do,
approves or rejects pending requests, and revokes access.

Consents are stored in Asgardeo's Consent Management API v2. The customer signs
in with ThunderID through the same sign-in flow as the bank portal, so a
customer coming from the bank portal is not asked to sign in again.

## How it fits together

```text
Bank portal ──"Consents"──► this app (Next.js)
                             ├─ /auth/*        ThunderID sign-in (confidential client, PKCE)
                             ├─ pages          server-rendered from Asgardeo, scoped to the customer
                             └─ /api/consents  approve · reject · revoke
                                      │
                                      └─► Asgardeo /consent-mgt/v2.0  (client credentials)
```

- **Tokens stay on the server.** ThunderID tokens are kept in an encrypted,
  httpOnly session cookie. The Asgardeo client secret is used only on the
  server.
- **Every query is limited to the signed-in customer.** Asgardeo is queried
  with `userId=<sub>&relation=SUBJECT`, where `<sub>` comes from the verified
  ThunderID access token. A single consent is also checked against
  `subjectId`. Another customer's consent returns *not found*, never
  *forbidden*.
- **This app enforces the state rules.** Asgardeo does not check transitions,
  so `/api/consents/:id/:action` re-reads the consent and allows only:
  - approve or reject, while the consent is `PENDING` and the customer's
    authorization is still pending;
  - revoke, while the consent is `ACTIVE`.
- **"Used" and "Replaced" are not "Revoked".** A revoke the customer asks for
  also sets the authorizations to `REVOKED`. A `REVOKED` consent whose
  authorizations were left alone was revoked by someone else:
  - *Used*: an approved payment. The MCP server revokes a payment consent as
    soon as the payment goes through.
  - *Replaced*: anything else. Asgardeo keeps one live consent per customer,
    service and purpose.

## What a consent shows

- A title and the status. A payment is titled by payee and amount ("Pay Sam Lee
  $240.75"); account access by the most revealing thing it grants ("View your
  transactions").
- **Who:** the app, the agent, and the customer.
- For a payment: payee, amount, reference, and the account it is paid from.
- **Validity:** when it was requested, decided, and when it ends.
- **Permissions:** each element's name and description.
- **Activity:** a timeline of what happened.
- **About this consent:** its kind, the purpose's description, and a reference
  ID for support.

The consent record fields are in
[docs/reference/consent-model.md](../../docs/reference/consent-model.md).

## Install

Requires Node.js 22.

```bash
npm install
```

## Configuration

Copy `.env.example` to `.env`. Every value is read on the server at run time,
so one build serves every environment. The only build-time setting is
`BASE_PATH`. Every variable is listed in
[docs/reference/configuration.md#consent-portal](../../docs/reference/configuration.md#consent-portal).

## Run

```bash
npm run dev        # http://localhost:18060
```

Production: `npm run build`, then `npm start`. The `Dockerfile` builds a
standalone server on port 18060.

## Test

```bash
npm test           # view-model and state rules (vitest)
npm run lint && npm run typecheck && npm run build
```

To see data before the MCP server writes consents, seed some with
`platform/consent/asgardeo/sample-consents.sh`.

## Source layout

```text
src/
  app/
    (portal)/         Signed-in pages: overview, consents, consents/[id]
    auth/             Login, callback, logout
    api/              Consent actions, health
    signed-out/       Where a failed sign-in lands
  lib/
    auth/             OIDC (openid-client), session cookie (iron-session)
    asgardeo/         Token cache, API client, customer-scoped consent calls
    consent/          View model and the status and action rules (unit-tested)
  components/         Shell, consent list, detail and actions
  theme/theme.ts      Apex theme; keep in sync with apps/portal/src/theme.ts
  proxy.ts            Session guard and token refresh for every request
```

## Documentation

- [Consent](../../docs/explanation/consent.md)
- [Consent model](../../docs/reference/consent-model.md)
- [Documentation index](../../docs/index.md)
