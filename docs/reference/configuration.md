---
title: Configuration
description: Every environment variable each component reads, with whether it is required, its default, and what it does.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# Configuration

Each component reads its settings from environment variables. For local runs,
copy the component's `.env.example` to `.env`. In a deployment, set them as
environment variables or secrets. Never commit a filled-in `.env`.

Variables marked secret must be stored as secrets. **Required** means the
component fails to start without the variable.

- [Agent](#agent)
- [MCP server](#mcp-server)
- [Bank portal](#bank-portal)
- [Consent portal](#consent-portal)
- [Bank backend](#bank-backend)
- [Consent model seed scripts](#consent-model-seed-scripts)
- [Identity bundle](#identity-bundle)

## Agent

`agents/banking-assistant`. Settings are in `src/ai_banking_agent/settings.py`,
namespaced `AGENT_<GROUP>__<FIELD>`. `AGENT_ENV` selects the env file:
`development` → `.env`, `staging` → `.env.staging`, `production` → `.env.production`.

| Variable | Required | Default | Description |
|---|---|---|---|
| `AGENT_IDENTITY__DISCOVERY_URL` | Yes | none | ThunderID OIDC discovery URL. The token endpoint, issuer, JWKS and flow base URL derive from it. |
| `AGENT_IDENTITY__CLIENT_ID` | Yes | none | The agent's OAuth client (`apex-banking-agent`). Used for the delegated exchange. |
| `AGENT_IDENTITY__CLIENT_SECRET` | Yes, secret | none | Its secret. |
| `AGENT_IDENTITY__AGENT_ID` | Yes | none | The agent identity; appears as `act.sub`. Used for the agent's own actor token. |
| `AGENT_IDENTITY__AGENT_SECRET` | Yes, secret | none | Its secret. |
| `AGENT_IDENTITY__SELF_RESOURCE` | No | `urn:apex` | Resource indicator on the actor token. |
| `AGENT_IDENTITY__SELF_SCOPE` | No | `openid` | Scopes on the actor token. Set it to `openid` plus the four `apex:mcp:*` scopes. |
| `AGENT_MCP__SERVER_URL` | Yes | none | MCP server root. The agent calls `<url>/mcp`. |
| `AGENT_MCP__AUDIENCE` | Yes | none | Resource indicator of the delegated MCP token (`urn:apex`). |
| `AGENT_MCP__SCOPES` | No | `openid` | Scopes requested on the delegated token. Only those also on the customer's token are granted. |
| `AGENT_LLM__ANTHROPIC_API_KEY` | Yes, secret | none | Key for the model endpoint. |
| `AGENT_LLM__MODEL` | No | `claude-haiku-4-5-20251001` | Model name. |
| `AGENT_LLM__BASE_URL` | No | `api.anthropic.com` | Anthropic-compatible endpoint, for example an LLM gateway. |
| `AGENT_LLM__API_KEY_HEADER` | No | `x-api-key` | Header that endpoint reads the key from, for example `API-Key`. |
| `AGENT_FRONTEND__ORIGIN` | No | `http://localhost:3000` | Browser origin allowed by CORS. |
| `AGENT_ENV` | No | `development` | Profile; selects the env file. |
| `AGENT_HOST` | No | `0.0.0.0` | Listen address. |
| `AGENT_PORT` | No | `8010` | Listen port. `.env.example` sets `18020`. |
| `AGENT_LOG_LEVEL` | No | `INFO` | Log level. |
| `AGENT_TRACE_CONTENT` | No | `true` | Put prompts, replies and tool arguments on trace spans. Set `false` to keep chat content out of traces. |
| `AMP_OTEL_ENDPOINT` | No | none | OTLP endpoint. Tracing export is off when unset. Agent Manager injects it. |
| `AMP_AGENT_API_KEY` | No, secret | none | Key sent with trace exports. Agent Manager injects it. |
| `AMP_AGENT_NAME` | No | `ai-banking-agent` | Agent name on traces. |

## MCP server

`mcp-servers/banking`. Settings are in `src/ai_banking_mcp_server/settings.py`.
`MCP_ENV` selects the env file the same way as `AGENT_ENV`.

| Variable | Required | Default | Description |
|---|---|---|---|
| `MCP_INBOUND_OAUTH__DISCOVERY_URL` | Yes | none | Discovery URL of the identity provider that issues inbound tokens. |
| `MCP_INBOUND_OAUTH__AUDIENCE` | Yes | none | Audience inbound tokens must carry (`urn:apex`). |
| `MCP_INBOUND_OAUTH__REQUIRED_SCOPES` | No | empty | Comma-separated scopes every inbound token must carry. |
| `MCP_INBOUND_OAUTH__RESOURCE_SERVER_URL` | Yes | none | This server's public URL, published in its protected-resource metadata. |
| `MCP_OUTBOUND_OAUTH__DISCOVERY_URL` | Yes | none | Discovery URL of the identity provider for bank tokens. |
| `MCP_OUTBOUND_OAUTH__CLIENT_ID` | Yes | none | This server's client (`apex-mcp-client`). |
| `MCP_OUTBOUND_OAUTH__CLIENT_SECRET` | Yes, secret | none | Its secret. |
| `MCP_OUTBOUND_OAUTH__REDIRECT_URI` | Yes | none | This server's OAuth callback. |
| `MCP_OUTBOUND_OAUTH__SCOPE` | Yes | none | Scopes for the bank token. Each tool narrows its token to its own scopes. |
| `MCP_OUTBOUND_OAUTH__AUDIENCE` | Yes | none | Resource indicator of the bank token (`urn:apex`). |
| `MCP_OUTBOUND_API__BASE_URL` | Yes | none | Bank API root: the API gateway, not the backend. |
| `MCP_OUTBOUND_API__VERIFY_TLS` | No | `true` | Verify the gateway's TLS certificate. Set `false` only for a local self-signed gateway. |
| `MCP_CONSENT__BASE_URL` | Yes | none | Consent API root, `<org>/api/identity/consent-mgt/v2.0`. |
| `MCP_CONSENT__DISCOVERY_URL` | Yes | none | That organization's discovery URL, for its token endpoint. |
| `MCP_CONSENT__CLIENT_ID` | Yes | none | Machine-to-machine app authorized for the consent API. |
| `MCP_CONSENT__CLIENT_SECRET` | Yes, secret | none | Its secret. |
| `MCP_CONSENT__ACCOUNT_ACCESS_PURPOSE_ID` | Yes | none | ID of `account_information_access`, printed by `seed.sh`. |
| `MCP_CONSENT__PAYMENT_PURPOSE_ID` | Yes | none | ID of `payment_initiation`, printed by `seed.sh`. |
| `MCP_CONSENT__LANGUAGE` | No | `en` | Consent language. The API needs it. |
| `MCP_CONSENT__AGENT_NAME` | No | `Apex Bank AI Assistant` | Agent name shown in the consent portal. |
| `MCP_CONSENT__APPLICATION_ID` | No | `apex-portal-client` | Application recorded on consents. |
| `MCP_CONSENT__APPLICATION_NAME` | No | `Apex Bank` | Application name shown in the consent portal. |
| `MCP_CONSENT__VALIDITY_SECONDS` | No | `3600` | Account-consent lifetime. |
| `MCP_CONSENT__PAYMENT_VALIDITY_SECONDS` | No | `600` | Payment-consent lifetime. |
| `MCP_STEPUP__BASE_URL` | Yes | none | ThunderID root; the step-up flow runs at `<url>/flow/execute`. |
| `MCP_STEPUP__APPLICATION_ID` | No | `apex-mcp-client` | The application that owns the step-up flow. |
| `MCP_STEPUP__FLOW_SECRET` | Yes, secret | none | Its flow secret. |
| `MCP_REQUEST_STATE__KEYS` | No, secret | empty | Comma-separated keys (at least 32 random bytes each) that seal `requestState`. The first seals; all unseal. When empty, a per-process key is used: pending approvals are lost on restart and replicas cannot share them. |
| `MCP_REQUEST_STATE__TTL_SECONDS` | No | `3600` | How long a pending form stays answerable. |
| `MCP_ENV` | No | `development` | Profile; selects the env file. |
| `MCP_HOST` | No | `0.0.0.0` | Listen address. |
| `MCP_PORT` | No | `18010` | Listen port. |
| `MCP_ALLOWED_HOSTS` | No | `["localhost:*","127.0.0.1:*","[::1]:*"]` | JSON array of `Host` values the server answers (DNS-rebinding protection). `*` matches any port. Add every name callers use. |
| `MCP_READ_ONLY` | No | `false` | Offer only tools that read. Tools that change anything (`make_payment`) are not registered, so they are absent from the tool list. |
| `MCP_TRACE_CONTENT` | No | `true` | Put tool inputs and outputs on trace spans. |
| `AMP_OTEL_ENDPOINT`, `AMP_AGENT_API_KEY` | No | none | Trace export, as for the agent. |

## Lending MCP server

`mcp-servers/lending`. Settings are in `src/ai_lending_mcp_server/settings.py`;
`.env.example` is the source for the defaults. `LENDING_MCP_ENV` selects the env
file the same way as `MCP_ENV`. The server has no inbound token settings: the
MCP proxy validates the agent's token.

| Variable | Required | Default | Description |
|---|---|---|---|
| `LENDING_MCP_OUTBOUND_OAUTH__DISCOVERY_URL` | Yes | none | Discovery URL of the identity provider that issues this server's own token. |
| `LENDING_MCP_OUTBOUND_OAUTH__CLIENT_ID` | Yes | none | This server's client (`apex-lending-mcp-client`). |
| `LENDING_MCP_OUTBOUND_OAUTH__CLIENT_SECRET` | Yes, secret | none | Its secret. |
| `LENDING_MCP_OUTBOUND_OAUTH__AUDIENCE` | Yes | none | Sent as the `resource` parameter; becomes the token's audience (`urn:apex:lending`). |
| `LENDING_MCP_OUTBOUND_OAUTH__SCOPE` | Yes | none | Space-separated scopes. The server refuses to start if it contains `apex:bank:loans:decide`. |
| `LENDING_MCP_OUTBOUND_API__BASE_URL` | Yes | none | Bank API root: the API gateway, not the backend. |
| `LENDING_MCP_OUTBOUND_API__VERIFY_TLS` | No | `true` | Verify the gateway's TLS certificate. |
| `LENDING_MCP_ENV` | No | `development` | Profile; selects the env file. |
| `LENDING_MCP_HOST` | No | `0.0.0.0` | Listen address. |
| `LENDING_MCP_PORT` | No | `18040` | Listen port. |
| `LENDING_MCP_ALLOWED_HOSTS` | No | `["localhost:*","127.0.0.1:*","[::1]:*"]` | JSON array of `Host` values the server answers. Add the gateway's host when deployed. |
| `LENDING_MCP_APPLICATION_CLAIM` | No | `application_id` | The claim of the forwarded token that may bind it to one loan. If present it must equal the call's `application_id`. Read, not verified. |
| `LENDING_MCP_REQUIRE_APPLICATION_CLAIM` | No | `false` | Refuse a call whose token has no such claim. Turn on once the identity platform issues it. |
| `LENDING_MCP_REQUIRED_PAPERS` | No | annual accounts, tax return, bank statements | JSON array of the paper names every application needs. |
| `LENDING_MCP_MAX_DOCUMENT_BYTES` | No | `5000000` | Largest paper `get_document` reads. |
| `LENDING_MCP_MAX_PAGES` | No | `30` | Most pages `get_document` reads. |
| `LENDING_MCP_MAX_CHARACTERS` | No | `60000` | Longest text `get_document` returns; it cuts at a page boundary. |
| `LENDING_MCP_CACHE_ENTRIES` | No | `32` | Converted papers kept in memory. |
| `LENDING_MCP_CONVERSION_SLOTS` | No | `2` | Papers converted at the same time. |
| `LENDING_MCP_TRACE_CONTENT` | No | `true` | Put tool inputs and outputs on trace spans. |
| `AMP_OTEL_ENDPOINT`, `AMP_AGENT_API_KEY` | No | none | Trace export, as for the agent. |

## Document agent

`agents/lending-document`. Settings are in `src/ai_lending_document_agent/settings.py`; `.env.example` is
the source for the defaults. `AGENT_ENV` selects the env file the same way as for the retail agent. Lists are
JSON arrays.

| Variable | Required | Default | Description |
|---|---|---|---|
| `AGENT_IDENTITY__DISCOVERY_URL` | Yes | none | Discovery URL of the identity provider. |
| `AGENT_IDENTITY__AGENT_ID` | Yes | none | This agent's client id (`apex-lending-document-agent`). |
| `AGENT_IDENTITY__AGENT_SECRET` | Yes, secret | none | Its secret. |
| `AGENT_IDENTITY__SELF_RESOURCE` | No | `urn:apex:lending` | Sent as the `resource` parameter; without it the token carries no scopes. |
| `AGENT_IDENTITY__SELF_SCOPE` | No | the three Document-agent MCP scopes | Space-separated. Never an assessment, business, recommendation, decide or create scope. |
| `AGENT_MCP__SERVER_URL` | Yes | none | The lending MCP proxy's full URL, ending in `/mcp`. |
| `AGENT_LLM__ANTHROPIC_API_KEY` | Yes, secret | none | The model provider's key. |
| `AGENT_LLM__MODEL` | No | `claude-haiku-4-5-20251001` | Keep in step with the agent's `attributes.model` in the identity bundle. |
| `AGENT_LLM__BASE_URL`, `AGENT_LLM__API_KEY_HEADER` | No | none | AMP's per-agent LLM proxy, which reads the key from the header `API-Key`. |
| `AGENT_TRIGGER__STATUSES` | No | `["SUBMITTED"]` | JSON list of loan API statuses that start a task. |
| `AGENT_TASK__MAX_CONCURRENT` | No | `3` | Tasks at once; a trigger over the cap is dropped with a warning. |
| `AGENT_TASK__MAX_TOOL_CALLS` | No | `20` | Tool calls per task. |
| `AGENT_TASK__TIMEOUT_SECONDS` | No | `600` | Time limit per task. |
| `AGENT_TASK__API_KEY` | No, secret | none | Key for `POST /tasks` (header `X-API-Key`), at least 16 characters. When unset or empty, that route is not mounted. |
| `AGENT_ENV` | No | `development` | Profile; selects the env file. |
| `AGENT_HOST` | No | `0.0.0.0` | Listen address. |
| `AGENT_PORT` | No | `18050` | Listen port. |
| `AGENT_LOG_LEVEL` | No | `INFO` | Log level. |
| `AGENT_TRACE_CONTENT` | No | `false` | Put paper text and figures on trace spans. When `false` the agent also sets `TRACELOOP_TRACE_CONTENT=false` for the platform's own instrumentation; `AMP_TRACE_CONTENT` is read only by the platform's own auto-instrumentation, which these agents leave off. |
| `AMP_OTEL_ENDPOINT` | Injected by the platform | none | Where traces go. The agent starts its exporter (`amp_instrumentation.init_otel()`) only when this and `AMP_AGENT_API_KEY` are set; otherwise it logs "will send no traces" and runs untraced. |
| `AMP_AGENT_API_KEY` | Injected by the platform, secret | none | The agent's key for the trace endpoint (header `x-amp-api-key`). |
| `OTEL_SERVICE_NAME` | No | `apex-lending-document-agent` | The service name on every span. Set by the agent when unset. |

## Credit agent

`agents/lending-credit`. Settings are in `src/ai_lending_credit_agent/settings.py`; `.env.example` is
the source for the defaults. `AGENT_ENV` selects the env file the same way as for the retail agent. Lists are
JSON arrays.

| Variable | Required | Default | Description |
|---|---|---|---|
| `AGENT_IDENTITY__DISCOVERY_URL` | Yes | none | Discovery URL of the identity provider. |
| `AGENT_IDENTITY__AGENT_ID` | Yes | none | This agent's client id (`apex-lending-credit-agent`). |
| `AGENT_IDENTITY__AGENT_SECRET` | Yes, secret | none | Its secret. |
| `AGENT_IDENTITY__SELF_RESOURCE` | No | `urn:apex:lending` | Sent as the `resource` parameter; without it the token carries no scopes. |
| `AGENT_IDENTITY__SELF_SCOPE` | No | the four Credit-agent MCP scopes (`apex:mcp:applications:read`, `business:read`, `assessment:run`, `recommendation:write`) | Space-separated. Never a papers, figures, decide, create or `loans:update` scope. |
| `AGENT_MCP__SERVER_URL` | Yes | none | The lending MCP proxy's full URL, ending in `/mcp`. |
| `AGENT_LLM__ANTHROPIC_API_KEY` | Yes, secret | none | The model provider's key. |
| `AGENT_LLM__MODEL` | No | `claude-haiku-4-5-20251001` | Keep in step with the agent's `attributes.model` in the identity bundle. |
| `AGENT_LLM__BASE_URL`, `AGENT_LLM__API_KEY_HEADER` | No | none | AMP's per-agent LLM proxy, which reads the key from the header `API-Key`. |
| `AGENT_TRIGGER__STATUSES` | No | `["PAPERS_COMPLETE","ANALYSIS"]` | JSON list of loan API statuses that start a task. |
| `AGENT_TASK__MAX_CONCURRENT` | No | `3` | Tasks at once; a trigger over the cap is dropped with a warning. |
| `AGENT_TASK__MAX_TOOL_CALLS` | No | `10` | Tool calls per task (a normal run needs 4 to 6). |
| `AGENT_TASK__MAX_TOKENS` | No | `200000` | Token limit per task. |
| `AGENT_TASK__MAX_RUNS_PER_APPLICATION` | No | `3` | Runs the gateway may start for one application per hour; an operator's `POST /tasks` is not held to it. |
| `AGENT_TASK__TIMEOUT_SECONDS` | No | `600` | Time limit per task. |
| `AGENT_TASK__API_KEY` | No, secret | none | Key for `POST /tasks` (header `X-API-Key`), at least 16 characters. When unset or empty, that route is not mounted. |
| `AGENT_ENV` | No | `development` | Profile; selects the env file. |
| `AGENT_HOST` | No | `0.0.0.0` | Listen address. |
| `AGENT_PORT` | No | `18070` | Listen port. |
| `AGENT_LOG_LEVEL` | No | `INFO` | Log level. |
| `AGENT_TRACE_CONTENT` | No | `false` | Put the business's figures and the model's analysis on trace spans. When `false` the agent also sets `TRACELOOP_TRACE_CONTENT=false` for the platform's own instrumentation; `AMP_TRACE_CONTENT` is read only by the platform's own auto-instrumentation, which these agents leave off. |
| `AMP_OTEL_ENDPOINT` | Injected by the platform | none | Where traces go. The agent starts its exporter (`amp_instrumentation.init_otel()`) only when this and `AMP_AGENT_API_KEY` are set; otherwise it logs "will send no traces" and runs untraced. |
| `AMP_AGENT_API_KEY` | Injected by the platform, secret | none | The agent's key for the trace endpoint (header `x-amp-api-key`). |
| `OTEL_SERVICE_NAME` | No | `apex-lending-credit-agent` | The service name on every span. Set by the agent when unset. |

## Bank portal

`apps/portal`. `src/config.ts` reads `window.configs` from `/config.js` first,
then the build-time `.env`. In the container, `server.mjs` serves every `VITE_*`
environment variable as `/config.js`, so one image serves any environment.
Everything here reaches the browser: no secrets.

| Variable | Required | Default | Description |
|---|---|---|---|
| `VITE_AUTH__BASE_URL` | Yes | none | ThunderID base URL. Sign-out uses `<url>/oauth2/logout`. |
| `VITE_AUTH__CLIENT_ID` | Yes | none | `apex-portal-client`. |
| `VITE_AUTH__AFTER_SIGN_IN_URL` | Yes | none | Redirect URI after sign-in, for example `https://portal.example.com/oauth/callback`. Must be registered on the client. |
| `VITE_AUTH__AFTER_SIGN_OUT_URL` | Yes | none | Where sign-out returns. Must be registered. |
| `VITE_AUTH__LOGIN_SCOPES` | Yes | none | Space-separated scopes requested at sign-in. Include every scope a downstream hop needs; see [Scopes and roles](scopes-and-roles.md). |
| `VITE_AUTH__AUDIENCE` | Yes | none | Resource indicator at sign-in (`urn:apex`). |
| `VITE_BANK_API__BASE_URL` | Yes | none | Bank API root, called from the browser. |
| `VITE_AGENT__BASE_URL` | No | the portal's origin | Agent root. The portal calls `<url>/chat`. |
| `VITE_CONSENT__PORTAL_URL` | No | none | Consent portal link in the account menu. Hidden when unset. |
| `PORT` | No | `18000` | Port `server.mjs` listens on. |
| `BASE_PATH` | No | empty | Path prefix to serve under. Also a Docker build argument, because Vite needs it at build time. |

## Consent portal

`apps/consent-portal`. Read on the server at run time. None reaches the browser.

| Variable | Required | Default | Description |
|---|---|---|---|
| `APP__BASE_URL` | Yes | none | Public URL. `<url>/auth/callback` and `<url>/` must be registered on `apex-consent-portal-client`. |
| `AUTH__BASE_URL` | Yes | none | ThunderID base URL. |
| `AUTH__CLIENT_ID` | Yes | none | `apex-consent-portal-client`. |
| `AUTH__CLIENT_SECRET` | Yes, secret | none | Its secret. |
| `AUTH__AUDIENCE` | Yes | none | `urn:apex:consent-portal`. |
| `AUTH__SCOPES` | No | `openid profile email portal:consents:read:self portal:consents:write:self` | Scopes at sign-in. |
| `SESSION__SECRET` | Yes, secret | none | At least 32 characters. Encrypts the session cookie. |
| `ASGARDEO__BASE_URL` | Yes | none | `https://api.asgardeo.io/t/<org>`. |
| `ASGARDEO__CLIENT_ID` | Yes | none | Machine-to-machine app authorized for the consent API. |
| `ASGARDEO__CLIENT_SECRET` | Yes, secret | none | Its secret. |
| `ASGARDEO__SCOPES` | No | `internal_consent_mgt_consent_view internal_consent_mgt_consent_update internal_consent_mgt_purpose_view` | Scopes for the consent API. |
| `BANK_PORTAL__URL` | No | none | "Back to banking" link. Hidden when unset. |
| `BASE_PATH` | No | empty | Path prefix. A build argument: set it when building the image. |
| `PORT` | No | `18060` | Listen port (container). |

## Lending web app

`apps/lending-portal`. `src/config.ts` reads `window.configs` (served as `/config.js`, fixed at build time on the WSO2 Developer Platform with `--build-arg PORTAL_CONFIG`) and then Vite's build-time `.env`. Everything here reaches the browser: no secrets. See `config.js.example` and `.env.example`.

| Variable | Required | Default | Description |
|---|---|---|---|
| `VITE_AUTH__BASE_URL` | Yes | none | Identity server base URL. |
| `VITE_AUTH__CLIENT_ID` | Yes | none | `apex-lending-portal-client`. |
| `VITE_AUTH__AFTER_SIGN_IN_URL` | Yes | none | `<app URL>/oauth/callback`; registered on the client. |
| `VITE_AUTH__AFTER_SIGN_OUT_URL` | Yes | none | The app's URL; registered on the client. |
| `VITE_AUTH__LOGIN_SCOPES` | Yes | none | The scopes asked for at sign-in: the eight loan and business scopes (see [Roles and scopes](../sme-lending/reference/roles-and-scopes.md)). The identity server grants only what the role allows. |
| `VITE_AUTH__AUDIENCE` | Yes | none | `urn:apex:lending`. |
| `VITE_LOAN_API__BASE_URL` | Yes | none | The bank API's root on the gateway; must allow CORS from the app's origin, including `PATCH`. |
| `VITE_DEV_FAKE_AUTH` | No | off | Development only: sign in as a demo person with an unsigned token. Read from the build-time env only and ignored by a production build, which a check fails if it contains the fake sign-in. |
| `PORT` | No | `18080` | Port of `server.mjs`. |
| `BASE_PATH` | No | empty | Path the app is served under (build argument and run-time variable). |

## Bank backend

`backends/bank-backend`.

| Variable | Required | Default | Description |
|---|---|---|---|
| `HOST` | No | `127.0.0.1` | Listen address. Use `0.0.0.0` in a container. |
| `PORT` | No | `18030` | Listen port. |
| `BANK_BACKEND_ALLOW_NO_TOKEN` | No | off | Local runs only: a request with no token counts as a system caller. Refused unless `HOST` is a loopback address. |
| `BANK_BACKEND_REQUIRED_PAPERS` | No | `annual_accounts,tax_return,bank_statements` | The papers an owner is asked for. Keep in step with `LENDING_MCP_REQUIRED_PAPERS` on the lending MCP server. |

## Consent model seed scripts

`platform/consent/asgardeo/`, read by `seed.sh` and `sample-consents.sh`.

| Variable | Required | Description |
|---|---|---|
| `ASGARDEO__BASE_URL` | Yes | `https://api.asgardeo.io/t/<org>`. |
| `ASGARDEO__CLIENT_ID` | Yes | Machine-to-machine app authorized for element and purpose view and create, and consent view, create and update. |
| `ASGARDEO__CLIENT_SECRET` | Yes, secret | Its secret. |
| `SUBJECT` | For `sample-consents.sh` | The customer's ThunderID `sub`. |

## Identity bundle

`platform/identity/thunderid/apex-thunderid.env`, gitignored. Supplies the
`{{.VAR}}` values when the bundle is imported. See
[Configure identity](../how-to/configure-identity.md).

| Variable | Description |
|---|---|
| `APEX_IAM_PROJECT_ID` | Identity project every resource belongs to. |
| `APEX_PORTAL_ORIGIN` | Bank portal base URL; redirect URIs and passkey origins derive from it. |
| `APEX_CONSENT_PORTAL_ORIGIN` | Consent portal base URL. |
| `APEX_IDENTITY_ORIGIN` | The identity provider's sign-in page origin (scheme and host). It is the allowed passkey origin of the two portals' apps. |
| `APEX_PASSKEY_RP_ID` | A host suffix shared by the sign-in page and the bank portal, without scheme or port (`gateway.dp.dev.cloud.wso2.com` on WSO2 Cloud). Passkeys bind to it, so changing it means setting passkeys up again. |
| `APEX_MCP_FLOW_SECRET` | Flow secret of `apex-mcp-client`; same value as `MCP_STEPUP__FLOW_SECRET`. Secret. |
| `APEX_MCP_CLIENT_SECRET` | Same value as `MCP_OUTBOUND_OAUTH__CLIENT_SECRET`. Secret. |
| `APEX_CONSENT_PORTAL_CLIENT_SECRET` | Same value as `AUTH__CLIENT_SECRET` in the consent portal. Secret. |
| `APEX_AGENT_IDENTITY_SECRET` | Same value as `AGENT_IDENTITY__CLIENT_SECRET` and `AGENT_IDENTITY__AGENT_SECRET`. Secret. |
| `APEX_USER_PASSWORD` | The demo customer's password. Secret. |
| `APEX_LENDING_PORTAL_ORIGIN` | The lending web app's base URL, no trailing slash; the client's redirect URIs derive from it. |
| `APEX_LENDING_USER_PASSWORD` | The lending demo people's password (`05-lending-portal.yaml`). Secret. |
