---
title: Agent behaviour
description: How the banking agent runs a turn — planning, tool use, approvals, grounding and failure handling — and why.
audience: [developers, agents]
last_reviewed: 2026-11-20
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

## The plan line

The model starts every reply with a line naming every tool the request needs,
for example `PLAN: get_accounts, get_transactions`. The line is removed before
the customer sees the reply. It exists for consent: the MCP server asks for
approval once for everything the plan declares, so "show recent activity on my
checking account" produces one approval prompt, not two. The plan is advisory;
the MCP server clamps it to the token's scopes and never pre-authorises a
payment from it, so a wrong plan costs an extra prompt, never extra access.

## Rules the model follows

The system prompt (`chat_agent.py`, `SYSTEM_PROMPT`) sets these rules:

| Rule | Why |
|---|---|
| Everything about the customer's money comes from tool results; if a tool did not return it, say so | The customer may act on the answer |
| Resolve accounts and payees from tool results; ask only when the choice is genuinely ambiguous | Customers describe things in words, not identifiers |
| Make dependent calls in order and pass real values; never guess an argument | A guessed account ID reads the wrong data |
| Never answer an approval for the customer | Only the customer can approve, and outside the conversation |
| Pay only when the payee and amount are known; never ask which account to pay from | The customer picks the account in the confirmation step |
| Pass the payment's purpose as `reason` | It appears on the approval and the statement |
| Report a declined or failed tool plainly and follow its next step; do not retry alone | Retrying a payment could pay twice |
| Short, plain replies, amounts with currency | Banking answers should be unambiguous |

## Approvals and resumed turns

When a tool returns an approval prompt (consent, passkey or payment
confirmation), the agent ends the turn with status `awaiting_consent` and passes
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
