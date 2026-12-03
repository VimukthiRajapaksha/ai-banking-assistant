---
title: How a question flows
description: One question to the assistant followed end to end, from the chat request to the answer, through identity, the model, the MCP server, consent and the bank.
audience: [developers, agents]
last_reviewed: 2026-12-03
---

# How a question flows

This page follows one real question, **"How much did I spend on Netflix this
month?"**, from a customer who has not yet approved account access. It shows
the order of the calls and why each one happens. The requests and responses
themselves are in [Example exchanges](../reference/example-exchanges.md).

## The sequence

The question takes two turns: the first ends with a consent form, the second
starts when the customer approves it.

```mermaid
sequenceDiagram
    autonumber
    participant P as Bank portal
    participant I as Identity provider
    participant A as Agent
    participant L as LLM gateway
    participant M as MCP server
    participant C as Consent service
    participant B as Bank API

    P->>I: Redirect to sign in: code + PKCE, resource = urn:apex
    Note over I: Hosted sign-in page: password or passkey
    I-->>P: Authorization code
    P->>I: Code + PKCE verifier
    I-->>P: Customer token
    P->>A: POST /chat, Prefer: respond-async
    A-->>P: 202 Accepted, turn id
    A->>I: Token exchange: customer token, actor = agent
    A->>M: tools/list (first turn of a session only)
    A->>L: Question + tool definitions
    L-->>A: PLAN line + call get_transactions
    A->>M: tools/call get_transactions (plan in _meta)
    M->>C: Find an active consent: none
    M->>C: Create a PENDING consent
    M-->>A: Input required: consent form + sealed requestState
    P->>A: Poll: awaiting_consent, form
    Note over P: Customer approves
    P->>A: POST /chat, question + approval
    A->>M: tools/call get_transactions + answer + requestState
    M->>C: Approve: consent ACTIVE
    M->>I: Token exchange: delegated token, actor = MCP server
    M->>B: GET /transactions with the bank token
    M-->>A: Trimmed transactions
    A->>L: Question + tool result
    L-->>A: Answer
    P->>A: Poll: ok, answer
```

The diagram numbers every message. The reference page groups them into fewer,
larger steps.

## The stages

**Sign-in.** The portal sends the customer to the identity provider's hosted
sign-in page, where they use a password or a passkey, and receives a code that
it exchanges, with PKCE, for the customer's token. The customer's token carries every scope a later hop may need,
because a token exchange can only narrow scopes. See
[ADR 0001](../decisions/0001-one-resource-server.md).

**The question starts a background turn.** The portal asks for an asynchronous
reply, so the agent answers `202` at once and runs the turn in the background.
The portal polls for the result. This keeps a slow turn under the gateway's
route timeout. See [ADR 0009](../decisions/0009-background-chat-turns.md).

**The agent acts for the customer.** It exchanges the customer's token for one
naming itself as the actor, and presents that token to the MCP server. See
[Delegation chain](delegation-chain.md).

**The model plans and picks a tool.** The agent offers the model the MCP
server's tools, unchanged. The model replies with a plan line naming every tool
the request needs, then calls the first one. See
[Agent behaviour](agent-behaviour.md).

**The tool asks for consent instead of reading.** No consent is on record, so
the MCP server creates a pending one for every permission the plan needs and
returns a form. The turn ends with the form, and the portal shows it. See
[Consent](consent.md).

**The approval resumes the call.** The portal sends the customer's answer with
the original question. The agent replays the same tool call with the answer;
the model is not asked again. The MCP server approves the consent, and later
calls in the session reuse it.

**The MCP server reads the bank as the customer.** It exchanges the delegated
token for a bank token narrowed to this tool's scopes, with its own token as
the actor. The identity provider nests the agent under it, so the bank token
records the customer, the MCP server and the agent. The MCP server returns only
the fields the model needs. See
[ADR 0011](../decisions/0011-tool-design-conventions.md).

**The model answers.** The agent sends the question and the tool result, and
the model writes the reply. The portal's next poll collects it.

## What the second question costs

A later question in the same session skips most of this. The agent reuses the
MCP server's tool list and its delegated token, and the MCP server finds the active consent and reuses its own
token. When the bank token for that tool's scopes is still valid, it is reused
too. A new tool with different bank scopes needs one more exchange.

## Related

- [Example exchanges](../reference/example-exchanges.md)
- [Architecture](architecture.md)
- [Chat API](../reference/chat-api.md)
- [MCP tools](../reference/mcp-tools.md)
