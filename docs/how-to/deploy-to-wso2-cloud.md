---
title: Deploy to WSO2 Cloud
description: Deploy every Apex Banking AI Assistant component to a WSO2 Cloud organization, in dependency order.
audience: [developers, operators, agents]
last_reviewed: 2026-12-18
---

# Deploy to WSO2 Cloud

This guide deploys the assistant to one WSO2 Cloud organization and its
development environment. Follow the steps in order: each step needs a host or
credential that an earlier step creates.

For what each component does, see [Architecture](../explanation/architecture.md).
To run everything on your laptop instead, see [Run locally](run-locally.md).

## Where each component runs

| Component | Source | Runs on | Component type |
|---|---|---|---|
| Bank backend | `backends/bank-backend/` | WSO2 Integration Platform | `deployment/integration-as-api` |
| Banking MCP server | `mcp-servers/banking/` | WSO2 Integration Platform | `deployment/mcp-server` |
| Identity | `platform/identity/thunderid/` | Identity Platform (ThunderID Control Plane and Data Plane) | Import bundle |
| Consent store | `platform/consent/asgardeo/` | Asgardeo Consent Management API v2 | Seed script |
| Bank API, agent API, MCP route | `backends/bank-backend/openapi.yaml`, `agents/banking-assistant/openapi.yaml` | API Platform gateway | REST APIs |
| Agent | `agents/banking-assistant/` | WSO2 Agent Manager | Platform-hosted Custom API agent |
| MCP proxy | none (configuration only) | Agent Manager gateway | MCP proxy |
| Bank portal | `apps/portal/` | WSO2 Developer Platform | `deployment/web-application` |
| Consent portal | `apps/consent-portal/` | WSO2 Developer Platform | `deployment/service` |

## Before you begin

- A WSO2 Cloud organization with a **WSO2 Integration** subscription. Create
  the bank backend and the MCP server from the **Integration Platform** console:
  quota is checked against the plan of the console you create a component
  from, and the WSO2 Cloud plan alone allows no services (`402`).
- This repository on GitHub, public or connected to the organization. The
  examples use the `development` branch.
- `platform/identity/thunderid/apex-thunderid.env`, created from
  `apex-thunderid.env.example`. It holds secrets, so keep it out of git.

Write down these hosts as you find them. The rest of the guide uses these names:

| Placeholder | What it is |
|---|---|
| `<IAM_HOST>` | The identity Data Plane that issues tokens (its `/.well-known/openid-configuration` returns it as `issuer`) |
| `<API_GATEWAY_HOST>` | The API Platform gateway of the development environment |
| `<AMP_GATEWAY_HOST>` | The Agent Manager gateway of the development environment |
| `<PLATFORM_API_HOST>` | The platform API's host (`development-wso2cloud.gateway.dev.cloud.wso2.com` on the development cloud) |
| `<BANK_PORTAL_URL>`, `<CONSENT_PORTAL_URL>` | Each portal's public URL (the consent portal's includes its path, `/apex-consent-portal-web`) |

## 1. Create the project

Create a project named **Apex Digital Banking** (handle `apex-digital-banking`).
Every component goes in it.

## 2. Deploy the bank backend

The bank backend is a Node service on port `18030`. It runs as UID `10014`,
because the platform requires a numeric, non-root UID between 10000 and 20000.

1. In the Integration Platform console, create a component:

   | Setting | Value |
   |---|---|
   | Name | `apex-bank-backend` (display name *Apex Bank Backend*) |
   | Type | `deployment/integration-as-api` |
   | Repository and branch | this repository, `development` |
   | App path | `/backends/bank-backend` |
   | Docker context and Dockerfile | `backends/bank-backend`, `backends/bank-backend/Dockerfile` |

2. Build it and deploy the build to **development**.
3. Note its internal service address (`http://<service>.svc.cluster.local:18030`).
   An `integration-as-api` component has no public route, so only the gateway
   in step 4 reaches it.

## 3. Provision identity

Identity lives in the Identity Platform. The **Control Plane** keeps the
configuration per project. The **Data Plane** (`<IAM_HOST>`) issues the tokens.
You import into the Control Plane, then apply to the Data Plane. For the
bundle's contents, see [Configure identity](configure-identity.md).

1. In `apex-thunderid.env`, set `APEX_IAM_PROJECT_ID` and the secrets. Leave the
   portal origins for step 9.
2. Import `01-foundation.yaml`, `02-applications.yaml` and
   `03-users-and-roles.yaml`, in that order, with `POST /_api/iam/import`
   (body: the file as `content`, the `.env` values as `variables`).
3. Capture a configuration version with `POST /_api/iam/configuration-versions`.
4. List the pending changes with a dry run of
   `POST /_api/iam/gateways/{dataPlaneId}/apply`, then **apply them one change
   key at a time**. Applying everything at once times out with
   `502 GTW-5001`.

The bundle creates one resource server, `urn:apex`, which holds every scope the
bank, the MCP server, the agent and the consent portal check. See
[Scopes and roles](../reference/scopes-and-roles.md).

## 4. Publish the bank API on the gateway

The bank backend does no authorization itself. The API Platform gateway checks
the token before a request reaches it.

1. In API Management, create a REST API by importing `backends/bank-backend/openapi.yaml`:

   | Setting | Value |
   |---|---|
   | Name and ID | *Apex Bank API*, `apex-bank-api` |
   | Context and version | `/apex-bank`, `v1.0` |
   | Upstream | the bank backend's internal address from step 2 |

2. Add a `jwt-auth` policy to every secured operation, with audience
   `urn:apex` and the scopes under **all of**:

   | Operation | Scopes |
   |---|---|
   | `GET /accounts` | `apex:bank:accounts:read`, `apex:bank:accounts:balances:read` |
   | `GET /transactions` | `apex:bank:accounts:read`, `apex:bank:accounts:transactions:read` |
   | `GET /payees` | `apex:bank:payees:read` |
   | `POST /accounts/{accountId}/payments` | `apex:bank:payments:write` |

   The gateway does not enforce the spec's `security` section, so without these
   policies every operation is open. `/health` and `/products` stay public.
3. Deploy the API to the development gateway.

## 5. Seed the consent store

Consents live in an Asgardeo organization's Consent Management API v2.

1. Create a machine-to-machine application in Asgardeo, authorized for the
   Consent Management API (element and purpose view and create; consent view,
   create and update).
2. Run `platform/consent/asgardeo/seed.sh`. It prints the two purpose IDs the
   MCP server needs. See [Change consent purposes](change-consent-purposes.md).

## 6. Deploy the MCP server

The MCP server is a Python service on port `18010`.

1. In the Integration Platform console, create a component:

   | Setting | Value |
   |---|---|
   | Name | `apex-bank-mcp` (display name *Apex Bank MCP Server*) |
   | Type | `deployment/mcp-server` |
   | App path | `/mcp-servers/banking` |
   | Docker context and Dockerfile | `mcp-servers/banking`, `mcp-servers/banking/Dockerfile` |

2. Build and deploy it. It cannot start until step 3 below is done.
3. On the development environment, add two environment groups:
   - A plain group with the settings that point at your organization:
     the identity discovery URL, the bank API
     (`https://<API_GATEWAY_HOST>/apex-bank`), the consent store and its
     purpose IDs, and `MCP_ALLOWED_HOSTS` with the service's internal host.
   - A group **marked sensitive**, which the platform stores as a secret:
     `MCP_OUTBOUND_OAUTH__CLIENT_SECRET`, `MCP_STEPUP__FLOW_SECRET`,
     `MCP_CONSENT__CLIENT_SECRET` and `MCP_REQUEST_STATE__KEYS`.

   You can save environment groups only after the first deployment. For every
   setting, see [Configuration](../reference/configuration.md).

   To switch payments off, set `MCP_READ_ONLY=true`, and the assistant stops
   offering them. The setting can also be added as a plain entry in the
   component's release binding (`spec.workloadOverrides.container.env`) on the
   platform API, where the environment groups are stored.

## 7. Put the MCP server behind the gateways

The agent reaches the MCP server through two hops. The MCP server has only an
internal address, and Agent Manager cannot resolve internal addresses.

1. **API Platform route.** Create a REST API `apex-bank-mcp-api` with context
   `/apex-bank-mcp` and the MCP server's internal address as upstream. Add
   operations `POST`, `GET` and `DELETE` on `/mcp`, each with `jwt-auth`
   (audience `urn:apex`, `forwardToken: true`,
   `forwardedTokenHeader: Authorization`). Add a public
   `GET /.well-known/oauth-protected-resource`. Deploy it.

   Without `forwardToken`, the gateway removes the `Authorization` header and
   the MCP server answers `401`.

2. **Agent Manager MCP proxy.** In Agent Manager, create an MCP proxy:

   | Setting | Value |
   |---|---|
   | ID and name | `apex-bank-mcp-proxy`, *Apex Bank MCP Proxy* |
   | Context | `/apex-bank-mcp-proxy` |
   | Upstream | `https://<API_GATEWAY_HOST>/apex-bank-mcp/mcp`, including `/mcp` |
   | Security | off (the policies below do it) |
   | Environment | development |

   Add two policies to the endpoint:
   - `mcp-auth`: issuer `ThunderKeyManager`, `forwardToken: true`,
     `forwardedTokenHeader: Authorization`. `ThunderKeyManager` is the
     organization's identity Data Plane, so the proxy accepts customer tokens.
   - `mcp-authz`: one rule per tool with its scope under `scopes.allOf`, for
     example `make_payment` needs `apex:mcp:payments:write`. See
     [MCP tools](../reference/mcp-tools.md).

## 8. Deploy the agent

The agent is a platform-hosted **Custom API** agent on port `18020`.

1. Add an Anthropic LLM provider in Agent Manager. Its gateway takes the key in
   an `API-Key` header.
2. Create the agent:

   | Setting | Value |
   |---|---|
   | Name | `apex-banking-assistant` (display name *Apex Bank AI Assistant*) |
   | App path | `/agents/banking-assistant` |
   | Build | Docker, Dockerfile `/Dockerfile` |
   | Endpoint | HTTP, port `18020`, base path `/`, schema `/openapi.yaml` |
   | LLM | the Anthropic provider, exposed as `AGENT_LLM__BASE_URL` and `AGENT_LLM__ANTHROPIC_API_KEY` |
   | Endpoint security | API key |

3. Set the environment variables, with secrets marked sensitive. The key ones:

   | Variable | Value |
   |---|---|
   | `AGENT_IDENTITY__DISCOVERY_URL` | `https://<IAM_HOST>/.well-known/openid-configuration` |
   | `AGENT_IDENTITY__CLIENT_ID`, `AGENT_IDENTITY__AGENT_ID` | `apex-banking-agent` |
   | `AGENT_IDENTITY__CLIENT_SECRET`, `AGENT_IDENTITY__AGENT_SECRET` | `APEX_AGENT_IDENTITY_SECRET` (sensitive) |
   | `AGENT_MCP__SERVER_URL` | `https://<AMP_GATEWAY_HOST>/apex-bank-mcp-proxy` (the agent appends `/mcp`) |
   | `AGENT_MCP__AUDIENCE` | `urn:apex` |
   | `AGENT_LLM__API_KEY_HEADER` | `API-Key` |
   | `AGENT_FRONTEND__ORIGIN` | `<BANK_PORTAL_URL>` |

   For the full list, see [Configuration](../reference/configuration.md).

4. Check the deployment's endpoint security. A redeploy that sets security
   fields replaces the environment variables, so after any such redeploy, set
   them again in one update.

## 9. Publish the agent on the gateway

Customers call the agent through the API Platform gateway, which checks their
token. The agent's own endpoint accepts only the gateway's API key.

1. Create a REST API `apex-agent-api` with context `/apex-agent`, imported from
   `agents/banking-assistant/openapi.yaml`, with the agent's Agent Manager URL
   as upstream.
2. On `POST /chat` and `GET /chat/turns/{turnId}`, add `jwt-auth` (audience
   `urn:apex`, scope `apex:agent:chat:write`) and `set-headers` with the agent's
   API key as `X-API-Key`. The portal polls the second operation for background
   turns; without it, slow turns fail at the gateway's 15-second limit. The REST API's upstream `auth` setting is
   ignored on deploy, so `set-headers` is what sends the key.
3. Deploy it.

## 10. Deploy the portals

The console has no option for these component types, so create, build and
release the portals through the platform API
(`https://<PLATFORM_API_HOST>/platform-api-service-platform-api-endpoint`).
Call it with a Sample console token, and give each component the label
`cloud.wso2.com/product-name: sample-product`. That is the plan its quota is
checked against; created under the WSO2 Cloud plan, it fails with `402`.

| Component | Type | App path | Docker context and Dockerfile | Build argument |
|---|---|---|---|---|
| `apex-bank-portal` (*Apex Bank Portal*) | `deployment/web-application` | `/apps/portal` | `apps/portal`, `apps/portal/Dockerfile` | `PORTAL_CONFIG` |
| `apex-consent-portal` (*Apex Consent Portal*) | `deployment/service` | `/apps/consent-portal` | `apps/consent-portal`, `apps/consent-portal/Dockerfile` | `BASE_PATH=/apex-consent-portal-web` |

Both build with the `dockerfile-builder` workflow, and each reads its endpoint
from the `workload.yaml` in its app path.

1. **Bank portal.** A web-application component gets a host of its own and
   is served from the root, but no environment reaches its container. Pass the
   portal's settings at build time instead: `PORTAL_CONFIG` is one JSON object
   of the `VITE_*` keys in `apps/portal/config.js.example`, and the image
   serves it as `config.js`. None of it may be secret. Set it on the
   component's `spec.workflow.parameters.buildArgs`, so every build carries it.
2. **Consent portal.** It needs its secrets at run time, so it runs as a
   service. A service is reached at `/<component>-<endpoint>` on a host the
   organization's services share, here `/apex-consent-portal-web`, and is built
   with that path as `BASE_PATH`.
3. Build each (`POST /workflowruns`), generate a release
   (`POST /components/<name>/generate-release`), and bind it to the
   development environment (`/releasebindings`).
4. On the consent portal's release binding, set the plain settings from
   `apps/consent-portal/.env.example` in `spec.workloadOverrides.container.env`.
   `APP__BASE_URL` is `<CONSENT_PORTAL_URL>`, path included.
5. Add the consent portal's secrets in the Integration console, as an
   environment group **marked sensitive** on the development environment:
   `AUTH__CLIENT_SECRET`, `ASGARDEO__CLIENT_SECRET` and `SESSION__SECRET`.
   The platform stores them as a secret and adds them to the release binding.

> The image is tagged by commit, not by build. To change `PORTAL_CONFIG`,
> update it on the component and build a new commit: rebuilding the same
> commit pushes the same tag, the release names the same image, and nothing
> redeploys.

## 11. Point identity and CORS at the portals

1. In `apex-thunderid.env`, set `APEX_PORTAL_ORIGIN` to `<BANK_PORTAL_URL>`,
   `APEX_CONSENT_PORTAL_ORIGIN` to `<CONSENT_PORTAL_URL>` (with its path),
   `APEX_IDENTITY_ORIGIN` to the identity Data Plane's URL, and
   `APEX_PASSKEY_RP_ID` to the host suffix they share
   (`gateway.dp.dev.cloud.wso2.com`).
2. Re-import `02-applications.yaml`, then capture and apply the changed keys.
3. Add the bank portal's origin to the identity server's CORS list
   (`PUT /_api/iam/server-config/cors`). The `writable.allowedOrigins` list is
   replaced as a whole. **Then capture a version and apply
   `server_config/cors`.** Until you apply it, the browser gets no CORS headers
   and sign-in fails with "Invalid well-known response". The consent portal
   signs in from its server, so it needs no entry.
4. On `apex-bank-api` and `apex-agent-api`, add an API-level `cors` policy that
   allows the bank portal's origin, methods `GET`, `POST`, `OPTIONS` and headers
   `authorization`, `content-type`, `traceparent`, `baggage`, plus `prefer` on
   `apex-agent-api` (exposing `location` and `preference-applied`). Add an `OPTIONS`
   operation, without policies, for every path. Without it the preflight gets
   `404`. Redeploy both APIs.

## 12. Add guardrails and monitors

Add the agent's guardrails and evaluation monitors. See
[Add guardrails and monitors](add-guardrails-and-monitors.md).

## Add the SME lending MCP server

The lending use case has its own MCP server (`mcp-servers/lending`, port `18040`)
in its own project, `apex-sme-lending-agent`. It follows steps 6 and 7 with the
differences below. The server verifies no token, and reads an optional
`application_id` claim of the forwarded one without verifying it, so it must be
reachable **only** through the route
and the MCP proxy.

1. **Bind the project to the environment first.** A project created from the
   identity console has no data-plane namespace in the development environment,
   and the component's release binding then fails with `namespaces "dp-…" not
   found`. Create a `ProjectReleaseBinding` named `apex-sme-lending-agent-development`
   (environment `development`, the project's latest release, and the
   `cloud.wso2.com/orguuid` namespace label), copied from
   `apex-digital-banking-development`. A project created from the Integration
   console gets it already.
2. **Create the component** `apex-lending-mcp` (type `deployment/mcp-server`, app
   path `/mcp-servers/lending`) from the Integration console. Build it with the
   Docker context `mcp-servers/lending` and the Dockerfile
   `mcp-servers/lending/Dockerfile`; a console rebuild fails without them (see
   the memory note on Docker paths).
3. **Keep the endpoint internal.** `workload.yaml` has no `external` visibility.
   After the first deployment, confirm that nothing answers on the component's
   host: `/apex-lending-mcp-server-api/mcp`, `/apex-lending-mcp-api/mcp` and
   `/apex-lending-mcp/mcp` on both gateway hosts all return `404`.
4. **Save two environment groups, then redeploy.** The first deployment
   crash-loops, because the client secret is required. A sensitive group holds
   `LENDING_MCP_OUTBOUND_OAUTH__CLIENT_SECRET`; a plain group holds
   `LENDING_MCP_ALLOWED_HOSTS`, which must list the service's internal host
   (from the binding's endpoint status) with `:*`, or the route's calls get
   `421`.
5. **Check that the platform created no route of its own** for the component: no
   REST API in the project and no MCP proxy other than yours. A second way in
   would have different authentication.
6. **Publish the route.** Import `mcp-servers/lending/openapi.yaml` as the REST
   API `apex-lending-mcp-api` (context `/apex-lending-mcp`, version `v1.0`,
   upstream the internal address on port `18040`). Then attach `jwt-auth` to each
   of `POST`, `GET` and `DELETE /mcp` by hand: audience `urn:apex:lending`,
   `forwardToken: true`, `forwardedTokenHeader: Authorization`, and
   `scopes.anyOf` set to the six `apex:mcp:*` scopes. Without the scope rule the
   public route accepts the server's own outbound token, which has the same
   audience, and anyone holding it could call tools without the proxy's per-tool
   rules. Deploy it to the development gateway.
7. **Create the MCP proxy** `apex-lending-mcp-proxy` in Agent Manager: context
   `/apex-lending-mcp-proxy`, upstream the route's public URL ending in `/mcp`,
   security off, on the development environment. `mcp-auth`: issuer
   `ThunderKeyManager`, `forwardToken: true`, `forwardedTokenHeader: Authorization`.
   The policy has no audience setting, so the audience is enforced by the route's
   `jwt-auth` behind it. To show the tools in the console, store the server's
   tool list (`mcp-servers/lending/mcp-tools.json`) under the endpoint's
   `capabilities.tools`. `mcp-authz`: one rule per tool, with
   its scope under `scopes.allOf` (the table in
   [Lending MCP tools](../sme-lending/reference/lending-mcp-tools.md)).
8. **Test it** with a client that holds the six scopes and then a subset. A
   subset token is refused with `403` at the proxy for each tool it lacks the
   scope for. A token for the retail audience gets `401`, and the server's own
   token gets `403`. A tool name with no `mcp-authz` rule is forwarded to the
   server, so **every new tool needs a rule**.

9. **Keep the route private.** The proxy's per-tool rules protect nothing if a
   caller can reach the route (`apex-lending-mcp-api`) directly, because the route
   accepts any one of the six scopes and its host is public. Close it with an API
   key that only the proxy sends:
   1. Mint a long random key and register it on the route:
      `POST /api/v0.9/rest-apis/apex-lending-mcp-api/api-keys` with
      `{"id": "lending-mcp-proxy", "displayName": "Lending MCP proxy", "apiKey": "<key>"}`
      (the platform stores a hash).
   2. Add `api-key-auth` (`key: X-Lending-Route-Key`, `in: header`) beside `jwt-auth`
      on each of `GET`, `POST` and `DELETE /mcp`, and deploy the route.
   3. Give the proxy endpoint `upstream.main.auth` =
      `{"type": "api-key", "header": "X-Lending-Route-Key", "value": "<key>"}`. The value
      is write-only.
   Then check with a token that holds only `apex:mcp:documents:read`: through the
   proxy `get_document` works and `save_recommendation` gets `403`; the same two
   requests sent to the route get `401 Valid API key required`, and so does a call
   with the token but no key, or the key but no token. The key lives only in the
   platform and the proxy; rotate it by registering a new key and updating the proxy.
   This is a precondition for deploying the Credit agent
   ([ADR 0022](../decisions/0022-credit-agent.md)).

Updating a proxy redeploys its gateway artifact. On 14 December every update left
the deployment status `Failed` although the earlier artifact kept serving (the
gateway had been updated the day before); check the status after any change.

What this does not show: a token bound to one loan (the identity platform cannot
issue the claim, see [ADR 0017](../decisions/0017-two-agents-least-access.md);
the tools take the application id as an argument instead), any write through the
gateway (the server's client has no create scope), and a paper read within the
route's 15-second limit.

### Deploy the lending agents and start them from the gateway

The Document and Credit agents are platform-hosted **Custom API** agents in the
lending project ([ADR 0021](../decisions/0021-lending-agents-and-their-trigger.md)).

1. **Import the agents' identities** (`04-lending.yaml`, with
   `APEX_LENDING_DOCUMENT_AGENT_SECRET` and `APEX_LENDING_CREDIT_AGENT_SECRET` in the
   git-ignored env file). The import applies by itself, but the Data Plane can take
   a minute: a token request fails with `invalid_client` until it has them. Check that
   each token carries exactly its own scopes and that the Credit agent cannot get a
   documents scope.
2. **Create each agent** in Agent Manager
   (`POST /orgs/<org>/projects/apex-sme-lending-agent/agents`). A name is at most 25
   characters: `apex-lending-doc-agent` and `apex-lending-credit-agent`.

   | Setting | Document agent | Credit agent |
   |---|---|---|
   | App path | `/agents/lending-document` | `/agents/lending-credit` |
   | Build | Docker, `/Dockerfile` | the same |
   | Endpoint | HTTP, port `18050`, base path `/`, schema `/openapi.yaml` | port `18070` |
   | LLM | the `anthropic` provider, exposed as `AGENT_LLM__BASE_URL` and `AGENT_LLM__ANTHROPIC_API_KEY` | the same |

   The build starts at once from the branch and takes about fifteen minutes. A later
   build is `POST .../agents/<agent>/builds`.
3. **Deploy each image** (`POST .../agents/<agent>/deployments`) with the environment
   variables in the same request, and endpoint security off: the gateway's interceptor
   cannot send a credential, so the webhook cannot sit behind the agent's API key. The
   variables are `AGENT_IDENTITY__DISCOVERY_URL`, `AGENT_IDENTITY__AGENT_ID`,
   `AGENT_IDENTITY__AGENT_SECRET` (sensitive), `AGENT_MCP__SERVER_URL` (the proxy's full URL
   ending `/mcp`), `AGENT_LLM__API_KEY_HEADER=API-Key`, `AGENT_TASK__API_KEY` (sensitive; the
   operator key for `POST /tasks`), `AGENT_TRACE_CONTENT=false` (`AMP_TRACE_CONTENT` matters only if the platform's auto-instrumentation is on, which it is not).
   Leave `enableAutoInstrumentation` **off**. The platform's auto-instrumentation (an init container that starts
   tracing through `sitecustomize`) published nothing for these agents on 18 Dec, and fails without a word when it
   cannot start. The agents start their own exporter instead, with `amp_instrumentation.init_otel()` (the package's
   documented manual path), from the `AMP_OTEL_ENDPOINT` and `AMP_AGENT_API_KEY` the platform injects. Their log says
   "Traces go to Agent Manager" at start, or "will send no traces" with the reason. Check
   the console's Observability → Traces, or the observer API (`GET /api/v1/traces`), for a trace after a run.
   `/health` answers once the pod is up (503 for a minute or two before that).
4. **Attach the interceptor policy** to the bank API (`apex-bank-api`): `interceptor-service`
   on `POST /applications` with the Document agent's address, and on
   `PATCH /applications/{id}` with the Credit agent's. For each: `endpoint` =
   `https://<AMP_GATEWAY_HOST>/<agent>/webhooks/loan-api`, `response` with
   `includeResponseBody: true`, `includeRequestBody`, `includeRequestHeaders` and
   `includeResponseHeaders` false and `passthroughOnError: true`, `timeoutMillis: 3000`.
   Send the whole API with `PUT /rest-apis/apex-bank-api` (read it without redaction, so the
   `forwardedTokenHeader` values survive) and deploy it. The PUT can answer `504` after the
   change is stored; read the API back. Check `/apex-bank/products` still answers 200.
5. **Check the chain** with a temporary client that holds `apex:bank:loans:create`, `read` and
   `update` (never `decide`): submit an application with three generated papers; it goes
   Submitted, Papers complete, Analysis and Ready for decision in under a minute. Also try a
   watch-listed business (Manual work, no recommendation), an unaffordable amount (a decline
   with the server's numbers), a missing paper (Waiting for owner), a send-back
   (`PATCH status: ANALYSIS` with a note), and a forged webhook call (nothing changes). Then
   delete the client and its role and confirm a token request fails.

### Publish the lending web app

Order matters: the gateway goes first, then the backend, then the app.

1. **Identity.** Import `04-lending.yaml` (the six new scopes) and `05-lending-portal.yaml` (roles, groups, people and
   the client), with `APEX_LENDING_PORTAL_ORIGIN` and `APEX_LENDING_USER_PASSWORD` set. Check that an owner's token has
   `sub` and `business_id`, that an officer's has the `staff` scopes, and that an owner asking for a `staff` scope or a
   system scope does not get it. Add the app's origin to the identity server's CORS list.
2. **The bank API on the gateway.** Re-import `backends/bank-backend/openapi.yaml` (it adds
   `POST /applications/{id}/papers` and `/acceptance`), then set on every loan operation: `jwt-auth` with audience
   `urn:apex:lending`, `forwardToken: true`, and the scopes from the table in [Bank API](../reference/bank-api.md) as
   `scopes.anyOf`. Add the Document agent's `interceptor-service` to `POST /applications/{id}/papers` (as on
   `POST /applications`). Add the app's origin to the API-level `cors` policy, allow `PATCH`, and add an `OPTIONS`
   operation for each path the app calls (the five `/applications` paths and `/businesses/{id}`, plus the retail paths `/accounts`, `/transactions`, `/payees`, `/products` and `/accounts/{accountId}/payments`. **Re-importing the OpenAPI file replaces the operations and drops every OPTIONS route**, which on 11 Dec left the bank portal showing "Failed to fetch" until 16 Dec: re-add them after any re-import; a missing one shows up as a
   CORS error on that page only). Deploy the API.
3. **The backend.** Only now deploy the new bank backend (it refuses a loan request with no forwarded token). Check that
   the backend component's own host does not answer.
4. **The app.** Build the Docker image with `--build-arg PORTAL_CONFIG='{...}'` (the keys of `config.js.example`) and
   deploy it as a web application from `apps/lending-portal`. Check that an upload of a PDF near 5 MB, and a body of
   about 13.5 MB, reach the backend within the gateway's 15 second limit. (Measured on 16 Dec 2026: 4.9 MB in 0.5 s,
   13.6 MB in 1.8 s.)
   The app's own address is part of `PORTAL_CONFIG` (the sign-in redirect) but is only known once the component is
   bound. So create the component and bind a first build with placeholder addresses, read the host from the release
   binding's `status.endpoints`, then put the real address in `PORTAL_CONFIG` and build again from a **new commit**
   (the image is tagged by commit, so the same commit would redeploy nothing).
   Identity applies on its own when a version is captured (`POST /_api/iam/configuration-versions {}`). If an import
   leaves the environment on an older version, apply it one key at a time (`selection: [key]`,
   `withDependencies: true`): a full apply answers `GTW-5001`. A client's role grants reach the token only after the
   apply, so a token with no scopes just after an import means the apply is missing.
5. **Check in a browser:** sign in as an owner and as an officer; apply, watch the steps advance, review, approve, accept;
   check that an owner cannot open another owner's application.

## Verify

Run the checks in [Verify a deployment](verify-deployment.md). For limits that
still apply, see [Known issues](../known-issues.md).

## Related

- [Troubleshoot](troubleshoot.md)
- [Architecture](../explanation/architecture.md)
- [Security model](../explanation/security-model.md)
