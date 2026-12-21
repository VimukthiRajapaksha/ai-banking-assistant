# Apex lending web app

One web app for the SME loan demo, with two areas chosen by who signs in: a **business owner** applies, follows
progress, adds papers when asked and accepts an offer; a **credit officer** sees a queue, reviews what the agents
prepared, edits the recommendation, and approves, declines or sends an application back. It talks only to the loan
API on the gateway, with the signed-in person's own token. It never calls an agent or the MCP server: the gateway
starts the agents, and the app sees the status change. Screens and what was left out of the mockup are in
[SME lending screens](../../docs/sme-lending/explanation/ui-screens.md); the rules the API enforces are in the
[Loan API](../../docs/sme-lending/reference/loan-api.md) and
[ADR 0023](../../docs/decisions/0023-loan-api-ownership-and-roles.md).

To see it work end to end, follow [Try the SME lending demo](../../docs/sme-lending/try-it.md).

## Run and check

```text
npm ci
npm run dev          # http://localhost:18080
npm run lint && npm test && npm run build
```

`npm run build` also fails if the development-only fake sign-in is in `dist/`.

## Run the whole flow on a laptop

There is no gateway locally, so nothing would start the agents. `dev/gateway-shim.mjs` sits in front of the bank
backend and, after each successful write, posts the response to the right agent's webhook, as the gateway's
interceptor does. Run the real bank backend, the lending MCP server and the two agents (see their READMEs: the MCP
server needs its identity client settings `LENDING_MCP_OUTBOUND_OAUTH__*` to get a token for the backend, and each
agent needs `AGENT_MCP__SERVER_URL`, its identity settings and a model, `AGENT_LLM__ANTHROPIC_API_KEY`), then point
the app and the MCP server at the shim:

```text
node ../../backends/bank-backend/src/server.js          # HOST=127.0.0.1 PORT=18030
BACKEND=http://127.0.0.1:18030 PORT=18031 node dev/gateway-shim.mjs
# the lending MCP server: LENDING_MCP_OUTBOUND_API__BASE_URL=http://127.0.0.1:18031
VITE_DEV_FAKE_AUTH=true VITE_LOAN_API__BASE_URL=http://127.0.0.1:18031 npm run dev
```

With `VITE_DEV_FAKE_AUTH=true` (development only) the app offers four demo people and sends an unsigned token; the
backend reads its claims without verifying them, so the ownership rules run for real.

## Settings, build and deployment

Settings are in `.env.example` and `config.js.example` (indexed in
[Configuration](../../docs/reference/configuration.md)). The Dockerfile builds the app and serves it with
`server.mjs`, which sends security headers. On the WSO2 Developer Platform a web application mounts no environment,
so the settings are fixed at build time with `--build-arg PORTAL_CONFIG='{"VITE_AUTH__BASE_URL": ...}'`.
The identity side is `platform/identity/thunderid/05-lending-portal.yaml`.

## Things to know

- Text from agents and papers (summaries, evidence, notes, file names, business names) is shown as plain text:
  no markdown, no HTML, no links. A test fails if the source ever sets inner HTML.
- Papers are downloaded with the token and saved; the app sets the file type itself and never shows a paper inline.
- A submit is never retried automatically: a timeout can still mean the application was saved.
