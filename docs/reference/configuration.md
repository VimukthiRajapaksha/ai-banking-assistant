---
title: Configuration
description: Every environment variable each component reads, with whether it is required, its default, and what it does.
audience: [developers, agents]
last_reviewed: 2026-11-25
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
- [Mock bank](#mock-bank)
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
| `AGENT_SECURITY__FLOW_SECRET` | Yes, secret | none | Flow secret of `apex-security-client`, for passkey enrolment. |
| `AGENT_SECURITY__APPLICATION_ID` | No | `apex-security-client` | The application that owns the enrolment flow. |
| `AGENT_SECURITY__AUDIENCE` | No | `urn:apex` | Audience a passkey-endpoint access token must carry. |
| `AGENT_SECURITY__PORTAL_CLIENT_ID` | No | `apex-portal-client` | Audience the ID token must carry. |
| `AGENT_SECURITY__MAX_AUTH_AGE_SECONDS` | No | `300` | How recent the sign-in must be to enrol a passkey. |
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
| `MCP_STEPUP__REQUIRE_PASSKEY` | No | `false` | Refuse the password fallback. `.env.example` sets `true`. |
| `MCP_REQUEST_STATE__KEYS` | No, secret | empty | Comma-separated keys (at least 32 random bytes each) that seal `requestState`. The first seals; all unseal. When empty, a per-process key is used: pending approvals are lost on restart and replicas cannot share them. |
| `MCP_REQUEST_STATE__TTL_SECONDS` | No | `3600` | How long a pending form stays answerable. |
| `MCP_ENV` | No | `development` | Profile; selects the env file. |
| `MCP_HOST` | No | `0.0.0.0` | Listen address. |
| `MCP_PORT` | No | `18010` | Listen port. |
| `MCP_ALLOWED_HOSTS` | No | `["localhost:*","127.0.0.1:*","[::1]:*"]` | JSON array of `Host` values the server answers (DNS-rebinding protection). `*` matches any port. Add every name callers use. |
| `MCP_READ_ONLY` | No | `false` | Offer only tools that read. Tools that change anything (`make_payment`) are not registered, so they are absent from the tool list. |
| `MCP_TRACE_CONTENT` | No | `true` | Put tool inputs and outputs on trace spans. |
| `AMP_OTEL_ENDPOINT`, `AMP_AGENT_API_KEY` | No | none | Trace export, as for the agent. |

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
| `VITE_AGENT__BASE_URL` | No | the portal's origin | Agent root. The portal calls `<url>/chat` and `<url>/security/passkey/*`. |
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

## Mock bank

`backends/mock-bank`.

| Variable | Required | Default | Description |
|---|---|---|---|
| `HOST` | No | `127.0.0.1` | Listen address. Use `0.0.0.0` in a container. |
| `PORT` | No | `18030` | Listen port. |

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
| `APEX_PASSKEY_RP_ID` | Bank portal host, without scheme, port or path. Passkeys bind to it. |
| `APEX_SECURITY_FLOW_SECRET` | Flow secret of `apex-security-client`; same value as `AGENT_SECURITY__FLOW_SECRET`. Secret. |
| `APEX_MCP_FLOW_SECRET` | Flow secret of `apex-mcp-client`; same value as `MCP_STEPUP__FLOW_SECRET`. Secret. |
| `APEX_MCP_CLIENT_SECRET` | Same value as `MCP_OUTBOUND_OAUTH__CLIENT_SECRET`. Secret. |
| `APEX_CONSENT_PORTAL_CLIENT_SECRET` | Same value as `AUTH__CLIENT_SECRET` in the consent portal. Secret. |
| `APEX_AGENT_IDENTITY_SECRET` | Same value as `AGENT_IDENTITY__CLIENT_SECRET` and `AGENT_IDENTITY__AGENT_SECRET`. Secret. |
| `APEX_USER_PASSWORD` | The demo customer's password. Secret. |
