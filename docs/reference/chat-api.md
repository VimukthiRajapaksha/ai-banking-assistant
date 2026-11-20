---
title: Chat API
description: The agent's HTTP API — the /chat endpoint, consent forms, and the passkey enrolment relay.
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# Chat API

The banking agent (`agents/banking-assistant`) serves three HTTP endpoints. The
bank portal calls them from the browser with the customer's access token.

The machine-readable contract is
[`agents/banking-assistant/openapi.yaml`](../../agents/banking-assistant/openapi.yaml),
generated from the FastAPI app. [Interface specs](../../AGENTS.md#interface-specs)
describes how it is regenerated.

| Method | Path | Purpose | Token handling |
|---|---|---|---|
| `POST` | `/chat` | Send a message, or answer a form | Forwarded, not verified |
| `POST` | `/security/passkey/start` | Start passkey enrolment | Verified by the agent |
| `POST` | `/security/passkey/finish` | Finish passkey enrolment | Verified by the agent |

## Authentication

Every request carries the customer's ThunderID access token, issued for the
`urn:apex` resource server.

| Header | Use |
|---|---|
| `x-forwarded-authorization: Bearer <token>` | Read first. A gateway that validates the token and strips `Authorization` forwards it here. |
| `Authorization: Bearer <token>` | Read when `x-forwarded-authorization` is absent. The passkey endpoints read only this header. |

`/chat` does not verify the token's signature. It expects a gateway in front of
it to do that, and uses the token only as the subject of a token exchange. The
`openapi.yaml` declares the scope the gateway must enforce:

| Endpoint | Required scope |
|---|---|
| `/chat` | `apex:agent:chat:write` |
| `/security/passkey/*` | None beyond audience `urn:apex`. The agent verifies the token itself. |

See [Scopes and roles](scopes-and-roles.md) and
[Delegation chain](../explanation/delegation-chain.md).

## POST /chat

### Request body

| Field | Type | Required | Description |
|---|---|---|---|
| `session_id` | string | No | Conversation id from an earlier response. Omit it to start a new conversation. |
| `message` | string | No | The customer's message. When it is empty or omitted, the agent returns a greeting and does nothing else. |
| `elicitation_response` | object | No | The customer's answer to a form the previous response returned. See [Answering a form](#answering-a-form). |

`elicitation_response` fields:

| Field | Type | Required | Description |
|---|---|---|---|
| `key` | string | Yes | The `elicitation.key` of the form being answered. |
| `action` | string | No | `accept` (default), `decline` or `cancel`. |
| `content` | object | No | Field values for the form, keyed by the form's `schema.properties`. |

### Response body

| Field | Type | Description |
|---|---|---|
| `session_id` | string | The conversation id. Send it on every later request in the conversation. |
| `reply` | string | Text to show the customer. |
| `status` | string | `ok` or `awaiting_consent`. |
| `elicitation` | object or null | The form to show. Set only when `status` is `awaiting_consent`. |

`elicitation` fields:

| Field | Type | Description |
|---|---|---|
| `key` | string | Form identifier. Echo it back as `elicitation_response.key`. |
| `message` | string | The question, for the form's heading. |
| `schema` | object | JSON Schema of the form's fields (`type`, `properties`, `required`). Each property carries only `type`, `title`, `description` and `default`. |
| `consent_id` | string or null | The pending consent record, when the MCP server sends one as `x-consent-id` in the schema. The current MCP server does not, so this is `null`. |

### Status values

| `status` | Meaning | What the client does |
|---|---|---|
| `ok` | The turn finished. `reply` is the answer, or a message explaining a failure. | Show `reply`. |
| `awaiting_consent` | A tool needs the customer's answer before it can run. | Render `elicitation`, then send the answer with the same `session_id`. |

`awaiting_consent` covers every form, not only consent: the account-access
consent, the payment step-up and the payment confirmation. Tell them apart by
`elicitation.key`:

| `key` | Raised by | Form |
|---|---|---|
| `account_access_consent` | `get_accounts`, `get_transactions` | One boolean per permission, plus a `grant_limits` line stating the consent's duration. |
| `payment_step_up` | `make_payment`, round 1 | Passkey (`passkey_challenge`, `passkey_response`) or password (`password`). |
| `payment_authorization` | `make_payment`, round 2 | `beneficiary`, `amount_due`, optional `reason`, `accountId`, `approve`. |

See [MCP tools](mcp-tools.md) for the form fields and
[Payment step-up](../explanation/payment-step-up.md) for the rounds.

### Answering a form

Send a request with the same `session_id`, the original `message`, and
`elicitation_response`. The agent sends the answer back to the tool that asked,
with the arguments that tool was called with, and does not let the model choose
again. The agent forwards the answer unchanged; it never answers a form itself.

An answer whose `key` the session did not ask for is ignored.

### Sessions

| Property | Value |
|---|---|
| Storage | In the agent's memory. Lost on restart and not shared between replicas. |
| Binding | A session belongs to the `sub` of the token that created it. |
| Idle expiry | 3600 seconds. |
| Concurrency | One turn at a time per session. |

### Errors

| HTTP status | `detail` | Cause |
|---|---|---|
| `401` | `Missing bearer token` | No bearer token in either header. |
| `401` | `Token has no subject` | The token has no `sub` claim. |
| `403` | `Session does not belong to this user` | `session_id` was created under a different `sub`. |
| `422` | Validation errors | The body does not match the request schema. |

Failures inside a turn return `200` with `status: ok` and an explanatory
`reply`:

| `reply` starts with | Cause |
|---|---|
| `Agent is unable to authenticate itself:` | The agent could not get its own actor token. |
| `Agent is unable to act on your behalf:` | The token exchange for an MCP token failed. |
| `I can't reach the banking service right now, so nothing was done.` | The MCP server could not be reached. |
| `Sorry, something went wrong:` | Any other failure. |

On the first turn of a conversation, if the MCP server cannot be reached the
turn fails with the "can't reach" reply. The agent never runs the model without
its tools.

### CORS

The agent allows the origin in `AGENT_FRONTEND__ORIGIN`, method `POST`, and the
headers `Authorization`, `Content-Type`, `traceparent`, `tracestate` and
`baggage`.

## POST /security/passkey/start

Starts enrolment of a passkey on the signed-in customer's account. The agent
relays the ThunderID enrolment flow because starting it needs a flow secret
that must not reach the browser.

The access token is verified against the identity provider's JWKS, issuer and
audience (`AGENT_SECURITY__AUDIENCE`).

Request body:

| Field | Type | Description |
|---|---|---|
| `id_token` | string | The ID token from a sign-in at most `AGENT_SECURITY__MAX_AUTH_AGE_SECONDS` ago (default 300). Its audience must be `AGENT_SECURITY__PORTAL_CLIENT_ID` and its subject must match the access token. |

Response body:

| Field | Type | Description |
|---|---|---|
| `creation_options` | string | WebAuthn creation options from ThunderID, for `navigator.credentials.create()`. |
| `execution_id` | string | Flow handle. Send it back on finish. |
| `challenge_token` | string | Flow handle. Send it back on finish. |

## POST /security/passkey/finish

Request body:

| Field | Type | Description |
|---|---|---|
| `execution_id` | string | From `start`. |
| `challenge_token` | string | From `start`. |
| `credential_id` | string | The new credential's id. |
| `client_data_json` | string | From the WebAuthn attestation response. |
| `attestation_object` | string | From the WebAuthn attestation response. |

On success the response is `{"status": "enrolled"}`.

## Passkey endpoint errors

| HTTP status | `detail` | Cause |
|---|---|---|
| `401` | `Missing bearer token` | No `Authorization` header. |
| `401` | `Invalid token` | The access token failed verification. |
| `401` / `403` | `Please sign in again to add a passkey.` | The ID token is missing, invalid, too old, or for another subject. |
| `403` | `This session cannot enrol a passkey.` | The token carries no usable username. |
| `400` | `That passkey could not be registered.` | ThunderID rejected the attestation. |
| `502` | `Passkey enrolment is unavailable.` / `Passkey setup could not be started.` | The ThunderID flow call failed, for example because the flow secret is rejected. |

## Related

- [MCP tools](mcp-tools.md)
- [Configuration](configuration.md#agent)
- [Agent behaviour](../explanation/agent-behaviour.md)
