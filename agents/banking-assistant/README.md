# AI Banking Agent

The conversational service behind the chat widget: it runs the LLM loop and
calls the bank's MCP tools for a signed-in customer.

The agent never acts on its own authority. The customer's token becomes the
subject of an RFC 8693 token exchange and the agent's own token the actor, so
every downstream call carries both identities. When a tool needs the customer's
answer, the agent relays the form to the portal and sends the answer back
unchanged.

## Install

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
```

## Configuration

Copy `.env.example` to `.env` and fill it in. Every variable is listed in
[docs/reference/configuration.md#agent](../../docs/reference/configuration.md#agent).

## Run

```bash
uv run ai-banking-agent
```

The service listens on `AGENT_HOST:AGENT_PORT`. `.env.example` sets
`0.0.0.0:18020`.

## Test

There are no automated tests yet. To check a running deployment end to end,
see [Verify a deployment](../../docs/how-to/verify-deployment.md).

## Interface

- HTTP API: [`openapi.yaml`](openapi.yaml), generated from the FastAPI app.
  Agent Manager reads it from this folder. Reference:
  [docs/reference/chat-api.md](../../docs/reference/chat-api.md).
- Regenerating the spec: [AGENTS.md#interface-specs](../../AGENTS.md#interface-specs).

## Source layout

```text
src/ai_banking_agent/
  server.py           FastAPI app and the /chat endpoint
  chat_agent.py       The pydantic-ai agent, its tools, and the PLAN line that
                      names the tools a turn needs, so one consent covers the turn
  mcp_client.py       MCP session and tool calls; raises ConsentRequired
  security.py         Passkey enrolment relay (/security/passkey/*)
  sessions.py         Per-conversation state, bound to the caller's subject
  settings.py         Environment configuration
  telemetry.py        Tracing, and the session/trace/span log stamps
  logging_context.py  Log formatting
  identity/
    self_auth.py        The agent's own actor token
    token_exchange.py   Delegated exchange for an MCP-audience token
    token_verifier.py   Verifies customer tokens (passkey endpoints only)
    jwt_utils.py        Unverified claim decoding, for session binding only
```

## Documentation

- [Agent behaviour](../../docs/explanation/agent-behaviour.md)
- [Delegation chain](../../docs/explanation/delegation-chain.md)
- [Run locally](../../docs/how-to/run-locally.md)
- [Documentation index](../../docs/index.md)
