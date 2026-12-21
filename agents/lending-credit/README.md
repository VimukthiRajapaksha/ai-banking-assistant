# Apex lending Credit agent

A background agent that analyses one SME loan application whose papers are complete. It reads the
application and the figures already recorded from the papers, checks the business, runs the bank's
calculator, and saves a recommendation (approve or decline) with reasons and evidence for the credit
officer. It reaches the loan system only through the [lending MCP server](../../mcp-servers/lending/README.md),
never reads a paper, and never decides anything: a person does. The numbers in a recommendation are
the server's own, calculated and stored beside the agent's words. The Document agent is its twin;
see [ADR 0021](../../docs/decisions/0021-lending-agents-and-their-trigger.md) and
[ADR 0022](../../docs/decisions/0022-credit-agent.md).

To see it work end to end, follow [Try the SME lending demo](../../docs/sme-lending/try-it.md).

**Twin of `agents/lending-document/`.** `server.py`, `identity.py`, `__init__.py` and `settings.py`
are copies apart from the package name, defaults and the run limits (`max_tokens`,
`max_runs_per_application`, the limiter in `server.py`). A fix in one is applied to the other.

## How it starts

The API gateway's `interceptor-service` policy is attached to the loan API's `PATCH /applications/{id}`
(the Document agent's is on `POST /applications`). After the loan API answers, the gateway calls this
agent's `POST /webhooks/loan-api/handle-response` (the last segment is fixed by the policy) with the
response. The agent starts a task when the response carries an application whose status is in
`AGENT_TRIGGER__STATUSES`: `PAPERS_COMPLETE` (the Document agent finished) or `ANALYSIS` (a person sent
it back, or an operator re-run). Its own move to `ANALYSIS` while a task runs is ignored, because one
task runs per application. The route has no credential: it is for the internal address only, it always
answers an empty 200, and the first thing a task does is read the real status itself.

`POST /tasks {"application_id": "app-…"}` starts a task by hand. It needs the header `X-API-Key` and is
not mounted at all unless `AGENT_TASK__API_KEY` is set (at least 16 characters; empty means unset). It
answers 202 when a task started, 401 for a wrong key, 409 when that application already has a task, and
429 when the concurrency cap is reached. A trigger from the gateway is also held to
`AGENT_TASK__MAX_RUNS_PER_APPLICATION` runs per application per hour; an operator's re-run is not.

## What a task does

1. Authenticates as the agent (client credentials) and opens an MCP session on the proxy.
2. Fails if any of its four tools (`get_application`, `get_business`, `assess_affordability`,
   `save_recommendation`) is not offered.
3. Reads the application by code. If its status is not a trigger status, it stops there.
4. Runs the model with those four tools, within limits on tool calls, tokens and time. Every call
   carries the task's application id: the code overwrites whatever the model sent and logs a security
   event when it differed.
5. Reads the status again by code and logs it as the outcome: `READY_FOR_DECISION` (recommended),
   `MANUAL_WORK` (referred to a person), or a warning when the application is still in
   `PAPERS_COMPLETE` or `ANALYSIS` (nothing was recommended or referred; re-run with `POST /tasks`).

## Run and check

```text
cp .env.example .env     # then set the secrets
uv sync
uv run ai-lending-credit-agent
uv run python -m compileall -q src && uv run pytest
```

Settings are in `src/ai_lending_credit_agent/settings.py` and `.env.example`; they are indexed
in [Configuration](../../docs/reference/configuration.md).
