# Apex Bank Portal

The customer-facing bank portal: sign-in, account dashboard, and the chat
widget that talks to the AI banking agent.

It signs the customer in with ThunderID, reads accounts and transactions from
the bank API with the customer's own token, and sends chat messages to the
agent. When the agent returns a form (account consent or payment card), the
chat widget renders it inline and returns the customer's answer. A payment card
carries a passkey challenge: pressing **Allow** runs the WebAuthn ceremony in
that click's handler (Safari needs the user gesture) and sends the signature
with the approval. Dismissing the device prompt leaves the card open to retry.

## Install

Requires Node.js 22.

```bash
npm install
```

## Configuration

Locally, copy `.env.example` to `.env`. In a container, set the same `VITE_*`
names as environment variables: `server.mjs` serves them to the browser as
`/config.js`, so one image serves every environment. `config.js.example`
shows the shape. Every variable is listed in
[docs/reference/configuration.md#bank-portal](../../docs/reference/configuration.md#bank-portal).

## Run

Development server:

```bash
npm run dev -- --port 18000
```

Production build, served by `server.mjs`:

```bash
npm run build
PORT=18000 node server.mjs
```

The `Dockerfile` builds the same thing. Pass `--build-arg BASE_PATH=/<prefix>`
to serve under a path prefix.

## Test

```bash
npm run lint
npm run build    # type-checks with tsc -b
```

There are no unit tests.

## Source layout

```text
src/
  api/            bankClient, chatClient, httpClient (W3C traceparent), session (baggage)
  auth/           Sign-in, sign-out, ID-token profile, and passkey.ts (WebAuthn step-up)
  chat-widget/    Chat panel, messages, inline forms
  components/     Brand wordmark, dashboard, glass surfaces, layout, settings (passkeys)
  hooks/          useBankData
  pages/          Dashboard
  bankEvents.ts   Refreshes the dashboard after a payment in chat
  config.ts       Reads and validates the VITE_* settings
  theme.ts        Apex theme; keep in sync with apps/consent-portal/src/theme/theme.ts
  vendor/         Stub for the unused MUI X data grid (aliased in vite.config.ts)
scripts/          precompress.mjs: .br and .gz copies of dist/ text files, at build time
server.mjs        Static server for dist/: compressed copies, ETags, /config.js from VITE_* env
```

## Documentation

- [Chat API](../../docs/reference/chat-api.md)
- [Payment step-up](../../docs/explanation/payment-step-up.md)
- [Documentation index](../../docs/index.md)
