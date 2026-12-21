# Apex lending Document agent

A background agent that checks the papers of one SME loan application. It reads each
paper, records the figures with the page they came from, and says what is missing. It reaches
the loan system only through the [lending MCP server](../../mcp-servers/lending/README.md) and
never decides anything. The Credit agent is a separate agent; see
[ADR 0021](../../docs/decisions/0021-lending-agents-and-their-trigger.md).

To see it work end to end, follow [Try the SME lending demo](../../docs/sme-lending/try-it.md).

## How it starts

The API gateway's `interceptor-service` policy is attached to the loan API's `POST /applications`
and `PATCH /applications/{id}`. After the loan API answers, the gateway calls this agent's
`POST /webhooks/loan-api/handle-response` (the last segment is fixed by the policy) with the
response. The agent starts a task when the response carries an application whose status is in
`AGENT_TRIGGER__STATUSES`. The route has no credential: it is for the internal address only, it
always answers an empty 200, and the first thing a task does is read the real status itself.

`POST /tasks {"application_id": "app-…"}` starts a task by hand. It needs the header `X-API-Key`
and is not mounted at all unless `AGENT_TASK__API_KEY` is set (at least 16 characters; empty means unset).
It answers 202 when a task started, 401 for a wrong key, 409 when that application already has a task, and
429 when the concurrency cap is reached.

## What a task does

1. Authenticates as the agent (client credentials) and opens an MCP session on the proxy.
2. Fails if any of its three tools (`get_application`, `get_document`, `save_extracted_figures`)
   is not offered.
3. Reads the application by code. If its status is not a trigger status, it stops there.
4. Runs the model with those three tools. Every call carries the task's application id: the
   code overwrites whatever the model sent and logs a security event when it differed.
5. Reads the status again by code and logs it as the outcome.

## Run and check

```text
cp .env.example .env     # then set the secrets
uv sync
uv run ai-lending-document-agent
uv run python -m compileall -q src && uv run pytest
```

Settings are in `src/ai_lending_document_agent/settings.py` and `.env.example`; they are indexed
in [Configuration](../../docs/reference/configuration.md).
