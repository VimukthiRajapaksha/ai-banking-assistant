---
title: "0010: Read-only mode, and a system prompt that describes no capability"
description: The MCP server can leave out every tool that changes anything, and the agent's prompt names no tool and describes no capability, so the tool list alone decides what the assistant offers.
status: accepted
date: 2026-11-25
audience: [developers, agents]
last_reviewed: 2026-11-25
---

# 0010: Read-only mode, and a system prompt that describes no capability

## Context and problem

Payments cannot work on WSO2 Cloud until the identity platform carries flow
secrets to its Data Plane, so every payment failed at the step-up with a
confusing "temporary issue". The assistant should stop offering payments while
that is so, the way the GitHub MCP server's `--read-only` flag offers only
read tools.

Leaving the payment tool out was not enough on its own. With the tool absent,
Claude Haiku 4.5 still asked customers which account to pay from in 4 of 10
runs. An ablation (one input changed at a time, 10 runs each) found the cause:
the system prompt's `<money_movement>` section and its mention of payment
confirmation described a payment workflow, and the model trusted that
description over the tool list.

| Variant | Offered to pay |
|---|---|
| Prompt with `<money_movement>` | 4 of 10 |
| No system prompt | 0–1 of 10 |
| Prompt without `<money_movement>` | 0 of 10 |
| Also without payment wording in `<context>` | 0 of 20 |

With the payment tool present, the prompt without those sections still paid
correctly in every run: the payment tool's own description already carries
the rules (cannot be undone, one call per payment, identity check and approval,
account chosen at approval).

## Options considered

1. Leave the payment tool registered and let it fail.
2. Block the tool at the MCP proxy (`mcp-acl-list`). Config only, but it covers
   proxied traffic only and may still list the tool.
3. `MCP_READ_ONLY` on the MCP server, plus an instruction telling the model
   payments are off.
4. `MCP_READ_ONLY` on the MCP server, and a system prompt that names no tool
   and describes no capability.

## Decision

Option 4. Tools that change anything are marked `writes` in the catalogue and
not registered when `MCP_READ_ONLY=true`. The system prompt names no tool and
describes no capability; how a capability works lives in its tool's
description. Option 3's instruction worked, but only by contradicting the
prompt's own description of payments, so the cause was removed instead.

## Consequences

- **Good:** the tool list is the single statement of what the assistant can do;
  switching a capability off or on needs no prompt change.
- **Good:** `evals/capability_claims.py` measures both modes, and a unit test
  keeps payment wording out of the prompt.
- **Bad:** the model still occasionally fills the optional payment reason from
  the payee's type (about 1 run in 10 for a utility payee). The confirmation
  form shows the reason and the customer can change it before approving.
