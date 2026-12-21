# Apex lending MCP server

The only way the Document agent and the Credit agent reach the loan system. It
is a separate server from the retail one (`../banking`): the caller is a
background agent, there is no customer present, and nothing here moves money.

To see it work end to end, follow [Try the SME lending demo](../../docs/sme-lending/try-it.md).

See [ADR 0020](../../docs/decisions/0020-lending-mcp-server.md) and
[docs/sme-lending/](../../docs/sme-lending/).

## How it behaves

- **The application.** Every tool takes `application_id`, the loan application to
  work on. If the agent's token also carries an `application_id` claim, it must
  equal the argument (an optional binding; the claim is read, not verified, because
  the gateway's MCP proxy has already validated the token). Keep this server
  reachable through the gateways only. No tool takes a business id or a status.
- **Its own token.** It calls the loan system with its own client-credentials
  token (`resource` = `urn:apex:lending`), never the agent's, and never with
  `apex:bank:loans:decide`.
- **No scope checks here.** The proxy's `mcp-authz` rules enforce each tool's
  scope. The tools, the status each works in and the scope each needs are in
  [Lending MCP tools](../../docs/sme-lending/reference/lending-mcp-tools.md); the
  source is `src/ai_lending_mcp_server/tools/catalog.py`.

## Run and check

```text
cp .env.example .env     # then set the client secret
uv sync
uv run ai-lending-mcp-server
uv run python -m compileall -q src
uv run pytest
uv run python -m tests.test_tool_contract    # regenerates mcp-tools.json
```
