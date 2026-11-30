---
title: Configure identity
description: Edit, import and apply the ThunderID bundle that defines the assistant's applications, agent, scopes, roles and users.
audience: [developers, operators, agents]
last_reviewed: 2026-11-20
---

# Configure identity

All identity configuration lives in one bundle, `platform/identity/thunderid/`.
You change identity by editing the bundle and importing it again, not by
editing resources in a console. That keeps the repository the source of truth.

## What the bundle contains

| File | Resources |
|---|---|
| `01-foundation.yaml` | The `apex-bank` organization unit, the `apex-customer` user type, the `apex-agent` agent type, theme and layout, the `urn:apex` resource server with every scope, and the sign-in (password or passkey) and payment step-up flows |
| `02-applications.yaml` | The applications (`apex-portal-client`, `apex-consent-portal-client`, `apex-mcp-client`) and the agent (`apex-banking-agent`) |
| `03-users-and-roles.yaml` | The demo customer, the groups, and the roles that grant scopes |
| `apex-thunderid.env.example` | The variables the files use. Copy it to `apex-thunderid.env`, which is gitignored |

For every scope and who holds it, see
[Scopes and roles](../reference/scopes-and-roles.md).

## Variables

The files reference variables as `{{.NAME}}`. Only values that differ per
environment, or are secret, are variables:

| Variable | Meaning |
|---|---|
| `APEX_IAM_PROJECT_ID` | The Identity Platform project the resources belong to |
| `APEX_PORTAL_ORIGIN`, `APEX_CONSENT_PORTAL_ORIGIN` | Each portal's base URL. Redirect and sign-out URLs are built from them |
| `APEX_IDENTITY_ORIGIN` | The identity provider's sign-in page origin, where passkey sign-in and setup run |
| `APEX_PASSKEY_RP_ID` | The passkey relying party ID: a parent of the sign-in page's and the bank portal's hosts (`gateway.dp.dev.cloud.wso2.com` on WSO2 Cloud) |
| `APEX_*_SECRET`, `APEX_USER_PASSWORD` | Client secrets, flow secrets and the demo customer's password |

Resource IDs, such as the organization unit's, are fixed in the files. The
bundle creates those resources itself, so the IDs are the same in every
project and need no variable.

## Change the configuration

1. Edit the YAML file that owns the resource.
2. Import that file with `POST /_api/iam/import`. Send the file as `content`
   and the `.env` values as `variables`. Import updates resources that already
   exist, so you can import a file again safely.
3. Capture a configuration version with `POST /_api/iam/configuration-versions`.
4. Run the apply as a dry run
   (`POST /_api/iam/gateways/{dataPlaneId}/apply` with `"dryRun": true`) to list
   the change keys, such as `application/apex-portal-client`.
5. Apply only the keys your change needs, **one key per call**, with
   `"selection": ["<key>"]`. Applying many keys at once times out with
   `502 GTW-5001`.

Import the files in order. Roles in `03-users-and-roles.yaml` are checked
against the resource server in `01-foundation.yaml`.

## Common changes

### Give a role to the agent

The agent's scopes come from a role assigned to it. The role
`apex-role-banking-agent` grants the four `apex:mcp:*` scopes and is assigned
with `type: agent`:

```yaml
assignments:
  - id: apex-banking-agent
    type: agent
```

A role only shapes the tokens the agent gets for itself. When the agent
exchanges a customer's token, the identity server grants the requested scopes
that the customer's token also holds. See
[Delegation chain](../explanation/delegation-chain.md).

### Let a customer use the assistant

Add the customer to the **Apex Bank AI Assistant Users** group. That group's
role grants the `apex:mcp:*` scopes; without it, the customer's token carries
no MCP scopes and the agent can't call any tool.

### Add a scope

1. Add the scope under the `urn:apex` resource server in `01-foundation.yaml`.
   Write every `parent:` as the full path, for example
   `parent: "apex:bank:accounts"`. Short parents are ambiguous because the bank
   and the MCP server share handles, and the import fails with `IMP-1002`.
2. Add the scope to the roles that should hold it, in
   `03-users-and-roles.yaml`.
3. Add it to the requesting application's `scopes` in `02-applications.yaml`.
4. Import all three files in order, then apply.

### Move a portal to a new URL

1. Update the origin variables in `apex-thunderid.env`.
2. Import `02-applications.yaml` and apply the two portal applications.
3. Update the identity server's CORS list (`PUT /_api/iam/server-config/cors`),
   then capture a version and apply `server_config/cors`.

## Rules the import enforces

- Every resource names its project (`projectId`).
- Every flow names its organization unit (`ouId`).
- An agent must be in its agent type's organization unit or below (`AGT-1053`).
- An agent's `attributes` must match its agent type's schema, including the
  required `name` (`AGT-1015`).
- Credentials of existing users can't be changed by import (`USR-1028`). The
  import reports this as a failure; the rest still imports when
  `continueOnError` is `true`.

## Verify

1. Request a token for the agent with the client credentials grant, resource
   `urn:apex`, and scopes `apex:mcp:accounts:read apex:bank:accounts:read`.
   The token should carry only `apex:mcp:accounts:read`.
2. Sign in to the bank portal as the demo customer.

## Related

- [Deploy to WSO2 Cloud](deploy-to-wso2-cloud.md)
- [Troubleshoot](troubleshoot.md)
