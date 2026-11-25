---
title: "0011: Tool design conventions"
description: MCP tools report failures as execution errors, return strict results with only the fields a model needs, close their input schemas, and keep verb_object names.
status: accepted
date: 2026-11-25
audience: [developers, agents]
last_reviewed: 2026-11-25
---

# 0011: Tool design conventions

## Context and problem

Adding a product catalogue tool was the occasion to audit the existing tools
against three guides: the MCP
[writing effective tools](https://modelcontextprotocol.info/docs/tutorials/writing-effective-tools/)
tutorial, Anthropic's
[writing tools for agents](https://www.anthropic.com/research/writing-tools-for-agents),
and Anthropic's
[code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp).
The audit found five gaps:

| Gap | Guide | What the tools did |
|---|---|---|
| Failures were not errors | MCP spec, via the MCP guide: execution errors carry `isError` | Every failure, including a declined payment, came back as a successful result whose text happened to be bad news |
| No real output schema | MCP spec: declare `outputSchema` and conform to it; Anthropic: strict data models for inputs and outputs | The SDK's catch-all `{result: array of objects or string}` |
| Low-signal fields | Anthropic: return only high-signal information, and avoid technical identifiers | Every transaction repeated its account's id, name and full number, plus its own id. Payees carried an id and a third party's account number that no tool takes |
| Open input schemas | MCP spec: a tool with no parameters should use `additionalProperties: false` | `get_accounts` and `get_payees` published `{"type": "object", "properties": {}}`, which accepts anything |
| No paging, one account per call | Anthropic: pagination, filtering or truncation with sensible defaults; consolidate multi-step flows | "Recent activity" took one call per account, and nothing said whether rows had been cut off |

## Options considered

1. Fix each gap in the existing tools, and keep their names.
2. Also rename to a namespaced, object-first scheme such as `bank_accounts_list`.
3. Also add a `response_format` (`concise` or `detailed`) parameter to each tool.

## Decision

Option 1.

- **Errors:** every failure raises `ToolError`, so the client receives
  `isError: true` with the existing actionable message. Customer declines and
  payments that did not go through count as errors too: the requested
  operation did not happen. Argument validation (for example `limit` above
  100) is rejected by the schema and reported the same way.
- **Results:** each tool returns a closed Pydantic model from
  `tools/results.py`, and the SDK publishes its schema as `outputSchema`. A
  field is included only if a tool takes it as input or it answers a customer's
  question. Field names keep the bank's camelCase, because the gateway's
  masking guardrail matches `accountNumber` by name.
- **Inputs:** `server.close_input_schemas` adds `additionalProperties: false`
  to every tool, since the SDK has no option for it.
- **Transactions:** `account_id` is optional, so one call reads every account.
  `offset` pages, and the result says `total` and `nextOffset`.
- **Descriptions:** each says when to use the tool and which neighbour to use
  instead, as the MCP guide recommends.

Option 2 was rejected. The MCP guide's naming rule is verb plus object in one
style, which `get_accounts` already is, and its generic-name warning applies
only to a name made of generic words alone. Anthropic's guide says to choose a
namespacing scheme by evaluation, and this server is the agent's only tool
source, so there is no collision to avoid. A rename would also ripple into the
MCP proxy's per-tool rules, the content-safety monitor's pattern and every
plan line, for no measured gain.

Option 3 was rejected. The results are already small (the largest page is 100
transactions of six fields each), and the one identifier a later call needs,
an account's `id`, is always returned. A format switch would be one more
argument for the model to get wrong.

`evals/tool_selection.py` records which tool a request in the customer's words
reaches first, so a new tool or a reworded description that pulls requests
away from the right tool shows up before release.

## Consequences

- **Good:** a client, a trace or a monitor can tell a failed call from a
  successful one. The output schema is the contract, and a result that drifts
  from it fails on the server instead of reaching the model.
- **Good:** fewer tokens per call, and a third party's account number no
  longer reaches the model.
- **Bad:** a monitor that counts `isError` results now counts customer
  declines as tool failures.
- **Bad:** pagination puts one more decision on the model; the default of 10
  rows with `nextOffset` keeps the common case to one call.
