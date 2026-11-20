# Support scope checks in agent JWT authentication

**Repository:** wso2/agent-manager
**Type:** Feature request

## Problem

JWT authentication on a platform-hosted API agent validates only the token's
issuer, signature, expiry and audience. There is no way to require **scopes**,
so any valid token from a trusted issuer can call every path of the agent.

Agents often need finer control: a token that may read conversation history
should not necessarily be able to start a conversation, and an admin path
should need more than a user token.

## Current behaviour

- Console: **Deploy → Configurations and Secrets → Endpoint Authentication =
  OAuth** offers Identity Providers, Audiences, Header name, Prefix and Forward
  token. There are no scope fields.
- `OAuthPolicy` (`clients/openchoreosvc/client/components.go`) passes only
  `issuers`, `audiences`, `headerName`, `authHeaderPrefix` and `forwardToken`
  to the gateway's `jwt-auth` policy.
- The policy applies to the whole agent (`/*`). The agent's OpenAPI file is
  stored for display only; its `security` section is ignored.

The gateway already supports this. `jwt-auth` accepts
`scopes: { allOf: [...], anyOf: [...] }` (wso2/gateway-controllers,
`policies/jwt-auth/policy-definition.yaml`). AMP just doesn't expose it.

## Proposal

1. **Agent-level scopes.** Add optional **Required scopes** (all of / any of)
   to the OAuth settings and pass them to `jwt-auth` as `scopes`.
2. **Per-operation scopes** (nice to have). Allow different scopes per path
   and method, either in the console or by honouring the `security`
   requirements in the agent's OpenAPI file.

## Examples

**Agent-level:** every request must carry `chat:write`.

```yaml
# jwt-auth params AMP would generate
issuers: [ThunderKeyManager]
audiences: [https://api.example.com]
scopes:
  allOf: [chat:write]
```

```text
Authorization: Bearer <token with scope "openid chat:write">  -> 200
Authorization: Bearer <token with scope "openid">             -> 403
```

**Per-operation:** different paths need different scopes.

| Method | Path | Required scopes |
|---|---|---|
| POST | `/chat` | all of `chat:write` |
| GET | `/conversations/*` | any of `chat:read`, `chat:admin` |
| DELETE | `/conversations/*` | all of `chat:admin` |

The same rules expressed in the agent's OpenAPI file:

```yaml
components:
  securitySchemes:
    oauth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://idp.example.com/oauth2/authorize
          tokenUrl: https://idp.example.com/oauth2/token
          scopes:
            chat:read: Read conversations
            chat:write: Send messages
            chat:admin: Manage conversations
paths:
  /chat:
    post:
      security:
        - oauth: [chat:write]
  /conversations/{id}:
    get:
      security:
        - oauth: [chat:read]
        - oauth: [chat:admin]   # either requirement is enough
    delete:
      security:
        - oauth: [chat:admin]
```

## Workaround today

Enable **Forward token to upstream** and check the `scope` claim in the agent
itself, reading the token from `x-forwarded-authorization`. This works, but
every agent re-implements the same check and the policy isn't visible in AMP.
