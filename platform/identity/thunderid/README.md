# Apex Bank on the WSO2 Cloud identity platform

WSO2 Cloud runs ThunderID as a **Control Plane** (the *Identity and Access
Management* console) that keeps configuration per project, and a **Data Plane**
per organization and environment: the identity server that issues tokens.
Resources are imported into the Control Plane, then applied to the Data Plane.

Create `apex-thunderid.env` from `apex-thunderid.env.example` first, and keep it
out of git: it holds the secrets. `APEX_IAM_PROJECT_ID` is the id of the
project the resources belong to (`GET /_api/iam/projects`).

## Order

| Step | What | How |
|---|---|---|
| 1 | OU, customer user type, agent type, theme, layout, resource server, flows | Import `01-foundation.yaml` |
| 2 | Applications and the agent | Import `02-applications.yaml` |
| 3 | The customer and the roles | Import `03-users-and-roles.yaml` |
| 4 | Push to the Data Plane | Capture a configuration version and apply it to the environment |
| 5 | SME lending: OU, agent type, resource server, the lending MCP server's client | Import `04-lending.yaml` into the separate `apex-sme-lending-agent` project (`APEX_LENDING_IAM_PROJECT_ID`), then apply that project to the environment as in step 4 |

Re-importing a file is safe: import updates resources that already exist.

## Importing

The console hides **Import / Export** inside a project, but the import API is
open to an organization administrator (the session carries `iam:system`). Each
file is one call, with the `.env` values as `variables`:

```text
POST /_api/iam/import
{"content": "<the file>", "variables": {"APEX_...": "..."},
 "options": {"upsert": true, "continueOnError": false}}
```

`"dryRun": true` validates without saving, but it does **not** catch a missing
`projectId` ("Project required"), so a clean dry run is no guarantee.

## Applying to the Data Plane

```text
POST /_api/iam/configuration-versions   {}
POST /_api/iam/gateways/<data plane id>/apply
     {"version": "latest", "selection": ["<change key>"], "withDependencies": true}
```

`GET /_api/iam/gateways` lists the Data Planes, and a dry run of the apply
(`"dryRun": true`) lists the change keys. **Apply a few resources at a time.**
The Data Plane is small (200m CPU), and applying everything at once runs past
its gateway's request timeout. The apply then fails after about 17 s with
`502 GTW-5001` ("The gateway could not be reached, or refused the request"),
from the console too. Applied one key per call, each takes 1–15 s.

## Rules the Control Plane enforces

- **Every resource names its project** (`projectId`).
- **Flows name their OU** (`ouId`).
- **An agent must be in its agent type's OU or below** (AGT-1053). The built-in
  `default` type is in the instance's `default` OU, so `01-foundation.yaml`
  defines `apex-agent` in the Apex OU.
- **An agent's `attributes` must satisfy its type's schema** (AGT-1015),
  including the required `name`.

## Resource server: full parent paths

`apex:mcp:accounts:read` reuses handles the bank also has (`accounts`,
`transactions`, `payees`, `payments`). ThunderID allows that, but a bare
`parent: accounts` is then ambiguous and the import fails with IMP-1002. Every
`parent:` in `01-foundation.yaml` is therefore the parent's full path, e.g.
`parent: "apex:bank:accounts"`. Keep it that way when adding resources.

Roles are checked against the resource server when they are created, so
`03-users-and-roles.yaml` must come after `01-foundation.yaml`.

## If an import reports a failure

An import with `continueOnError: false` stops at the **first** failed resource
and skips everything after it. The response's `results` names it, with a `code`
and `message`.
