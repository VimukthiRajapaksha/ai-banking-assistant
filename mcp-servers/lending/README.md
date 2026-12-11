# Apex lending MCP server

The only way the Document agent and the Credit agent reach the loan system. It
is a separate server from the retail one (`../banking`): the caller is a
background agent, there is no customer present, and nothing here moves money.

Status: work in progress. See the plan in the project notes and
[docs/sme-lending/](../../docs/sme-lending/).

## How it behaves

- **The application pass.** The agent's token carries an `application_id` claim.
  The server reads it from the forwarded `Authorization` header and does **not**
  verify the signature: the gateway's MCP proxy has already validated the token.
  Keep this server reachable through the gateways only. No tool takes an
  application id, a business id or a status.
- **Its own token.** It calls the loan system with its own client-credentials
  token (`resource` = `urn:apex:lending`), never the agent's, and never with
  `apex:bank:loans:decide`.
- **No scope checks here.** The proxy's `mcp-authz` rules enforce each tool's
  scope. They must match this table:

| Tool | Agent | Scope the proxy requires |
|---|---|---|
| `get_application` | both | `apex:mcp:applications:read` |
| `get_document` | Document | `apex:mcp:documents:read` |
| `save_extracted_figures` | Document | `apex:mcp:figures:write` |
| `get_business` | Credit | `apex:mcp:business:read` |
| `assess_affordability` | Credit | `apex:mcp:assessment:run` |
| `save_recommendation` | Credit | `apex:mcp:recommendation:write` |

## Run and check

```text
cp .env.example .env     # then set the client secret
uv sync
uv run ai-lending-mcp-server
uv run python -m compileall -q src
uv run pytest
uv run python -m tests.test_tool_contract    # regenerates mcp-tools.json
```
