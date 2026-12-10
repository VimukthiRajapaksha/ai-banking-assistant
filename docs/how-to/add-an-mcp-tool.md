---
title: Add an MCP tool
description: Add a new banking tool end to end, from the MCP server to the scope, consent, agent prompt and gateway rule.
audience: [developers, agents]
last_reviewed: 2026-11-25
---

# Add an MCP tool

A tool touches five places: the MCP server, the identity bundle, the consent
model, the agent's prompt and the MCP proxy. This guide adds a hypothetical
read-only tool, `get_standing_orders`, as the example.

## Before you begin

- Read [MCP tools](../reference/mcp-tools.md) and
  [Consent](../explanation/consent.md).
- Know which bank API operation the tool calls, and the bank scope that
  operation needs (see [Bank API](../reference/bank-api.md)).

## 1. Declare what the tool needs

In `mcp-servers/banking/src/ai_banking_mcp_server/tools/catalog.py`, add a
constant for the tool name and a `CATALOG` entry:

| Field | Meaning |
|---|---|
| `mcp_scope` | The scope the inbound token must carry to call the tool, for example `apex:mcp:standing-orders:read` |
| `bank_scope` | The scopes of the bank token the MCP server requests for the call |
| `permissions` | The consent elements the call needs. Include transitive needs: a tool that takes an account ID also needs the account permissions |

Leave `permissions` empty only if the data needs no customer approval. If a
permission is sensitive, add it to `RESTRICTED_PERMISSIONS`, so an agent can't
obtain it by naming the tool in a plan without calling it.

## 2. Implement the tool

Add a module under `tools/` with a `register(...)` function, modelled on
`tools/payees.py`:

1. Decorate the function with `@mcp.tool(...)`, give it a `title`, and set
   `ToolAnnotations` (`read_only_hint`, `idempotent_hint`).
2. Call `consent_gate.clear(...)` first. It checks the scope and the consent,
   asks for consent when needed, and returns the bank token. Return its result
   unchanged if it is an `InputRequiredResult`.
3. Call the bank API with `gate.bank_token`.
4. Return a model from `tools/results.py`, holding only the fields a tool takes
   as input or a customer would ask about. On failure, raise `ToolError` with
   a message from `tools/messages.py`.
5. Register the module in `REGISTRATIONS` in `server.py`.

Write the docstring as the tool's description for the model: what it does,
when to use it, which neighbouring tool to use instead, what it returns, and
its limits. Describe the capability in general terms; don't script it for one
conversation. [ADR 0011](../decisions/0011-tool-design-conventions.md) records
these conventions.

Then regenerate the tool list snapshot, `mcp-servers/banking/mcp-tools.json`,
with `uv run python -m tests.test_tool_contract` from `mcp-servers/banking`. If the tool calls
a new bank operation, update `backends/bank-backend/openapi.yaml` too.

## 3. Add the scopes to identity

In the identity bundle:

1. Add the MCP scope and the bank scope to the `urn:apex` resource server in
   `01-foundation.yaml`.
2. Add the MCP scope to the **Apex Bank AI Assistant User** role and the
   **Apex Bank AI Assistant Agent** role, and the bank scope to the
   **Apex Bank Customer** and **Apex Bank MCP Client** roles.
3. Add the MCP scope to `apex-banking-agent`'s `scopes`, and the bank scope to
   `apex-mcp-client`'s.
4. Import and apply. See [Configure identity](configure-identity.md).

Then add the new scopes to `VITE_AUTH__LOGIN_SCOPES` (bank portal) and to the
agent's `AGENT_MCP__SCOPES`. A scope missing at sign-in can never appear later
in the chain.

## 4. Add the consent element

If the tool needs a new permission, add the element to a purpose. See
[Change consent purposes](change-consent-purposes.md).

## 5. Tell the agent about the tool

The agent discovers tools from the MCP server, so it needs no new code, and
its system prompt names no tool. Add requests in the customer's words that
should reach the new tool, and one that a neighbour should take, to
`agents/banking-assistant/evals/tool_selection.py`, then run it:

```bash
cd agents/banking-assistant
uv run python evals/tool_selection.py 5
```

## 6. Authorize the tool on the MCP proxy

Add an `mcp-authz` rule on `apex-bank-mcp-proxy` for the tool, with its MCP
scope under `scopes.allOf`. Tools without a rule are allowed by default.

## 7. Add a monitor check (optional)

If the agent should always use the tool for certain questions, add it to a
**Tool Coverage** evaluator. See
[Add guardrails and monitors](add-guardrails-and-monitors.md).

## Verify

1. List the MCP server's tools and confirm the new tool appears.
2. Ask the assistant a question that needs the tool. Confirm a consent form
   appears if the tool needs a permission, and the reply uses real data.
3. Sign in with a token that lacks the tool's MCP scope and call the tool
   through the proxy. Expect `403`.

## Related

- [Agent behaviour](../explanation/agent-behaviour.md)
- [Scopes and roles](../reference/scopes-and-roles.md)
