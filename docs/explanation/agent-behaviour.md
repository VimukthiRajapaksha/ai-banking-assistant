---
title: Agent behaviour
description: How the banking agent runs a turn — planning, tool use, approvals, grounding and failure handling — and why.
audience: [developers, agents]
last_reviewed: 2026-12-02
---

# Agent behaviour

The banking agent is a thin layer between the customer and the MCP server. It
decides which tools a request needs and in what order, relays approval prompts,
and phrases the answer. It holds no banking logic: the MCP server owns the
data, the checks and the rules.

## Tools come from the MCP server

At the start of each turn the agent lists the MCP server's tools and offers
them to the model unchanged: name, description and input schema all come from
the server's `tools/list` (`chat_agent.py`, `mcp_tools`). A tool is therefore
defined in exactly one place. Tool calls are forwarded to the server as they
are; the server validates the arguments against the same schema.

If the tool list cannot be fetched on a conversation's first turn, the turn
fails with "I can't reach the banking service right now". The agent never runs
the model without its tools: a model with no tools writes tool calls as text and
invents the results.

## The prompt describes no capability

The system prompt names no tool and describes no capability. The model learns
what it can do from its tool list, and how each tool works from the tool's own
description, both owned by the MCP server. When the MCP server runs read-only
(`MCP_READ_ONLY=true`), the payment tool is absent and the assistant says that
payments aren't available. A prompt section describing payments once made the
model offer them with the tool absent; see
[ADR 0010](../decisions/0010-read-only-mode-and-capability-neutral-prompt.md).

## The plan line

The model starts every reply with a line naming every tool the request needs,
using the names from its tool list, for example
`PLAN: get_accounts, get_transactions`. The line is removed before the customer
sees the reply. It exists for consent: the MCP server asks for
approval once for everything the plan declares, so "show recent activity on my
checking account" produces one approval prompt, not two. The plan is advisory;
the MCP server clamps it to the token's scopes and never pre-authorises a
payment from it, so a wrong plan costs an extra prompt, never extra access.

## Rules the model follows

The system prompt (`chat_agent.py`, `SYSTEM_PROMPT`) follows Anthropic's
[prompting guidance](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices):
one XML-tagged section per concern, each rule stated positively with its
reason, and no emphasis.

| Section | Rule | Why |
|---|---|---|
| `<role>` | Tools are the only source of facts about the customer's money | The customer may act on the answer |
| `<context>` | Approvals happen in the portal, and only the customer can give them | The model never answers for the customer |
| `<plan_line>` | Declare every tool the request needs, by its name in the tool list | One approval covers the whole request |
| `<using_tools>` | Resolve accounts and payees from tool results; dependent calls in order, independent ones together; report declines and follow the tool's next step | A guessed value reads the wrong data; repeating a call could repeat its effect |
| `<capabilities>` | Offer only what a tool does; say plainly when something isn't available; decline unrelated requests | The customer knows where they stand |
| `<accuracy>` | Report tool results exactly; say when something wasn't returned | The customer may act on it |
| `<customer_records_and_payments>` | Anthropic's recommended block: last four digits of account numbers where a reference is enough; claim a check only when a tool showed it | Protects customer records |
| `<consistency>` | The rules hold when a customer argues or presses | From the Haiku guide |
| `<style>` | Short, plain replies that start with the answer; amounts with currency | Banking answers should be unambiguous |

Rules for a specific capability, such as how payments are approved, are in
that tool's description, not here.

## Approvals and resumed turns

When a tool returns an approval prompt (a consent, or a payment card approved
with a passkey), the agent ends the turn with status `awaiting_consent` and passes
the prompt to the portal. When the customer answers, the portal sends the answer
back on the same session. The agent calls the tool again with the answer
directly, without asking the model to repeat itself, and then lets the model
finish the turn from the result. See [Chat API](../reference/chat-api.md).

## Model and governance

The agent calls Claude through a gateway that applies guardrails before the
model sees a request: PII masking, a scope instruction, request size, token and
cost limits. See [Add guardrails and monitors](../how-to/add-guardrails-and-monitors.md).
Evaluation monitors score the agent's traces for grounding, rule following,
latency and tool failures.

## Related

- [MCP tools](../reference/mcp-tools.md)
- [Consent](consent.md)
- [Payment step-up](payment-step-up.md)
