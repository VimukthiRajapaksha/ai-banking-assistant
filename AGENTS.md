# AGENTS.md

Orientation for coding agents (and people) working in this repository. Read
this first; it tells you where things live, how to build and check them, and
the rules that are easy to break.

## What this repository is

The Apex Banking AI Assistant: a customer chats with an agent that reads their
bank data and makes payments through an MCP server, with delegated tokens,
consent, and a passkey that approves each payment. Start with
[docs/explanation/overview.md](docs/explanation/overview.md) and
[docs/explanation/architecture.md](docs/explanation/architecture.md).

## Layout

| Path | What | Language |
|---|---|---|
| `agents/banking-assistant/` | Chat agent (`/chat` API) | Python 3.12, Pydantic AI, `uv` |
| `mcp-servers/banking/` | Banking MCP server (tools, consent gate, step-up) | Python, MCP SDK, `uv` |
| `mcp-servers/lending/` | Lending MCP server (the Document and Credit agents' tools) | Python, MCP SDK, `uv` |
| `agents/lending-document/` | Document agent (checks a loan application's papers; started by the gateway) | Python 3.12, Pydantic AI, `uv` |
| `agents/lending-credit/` | Credit agent (analyses an application and recommends; started by the gateway) | Python 3.12, Pydantic AI, `uv` |
| `apps/portal/` | Bank portal and chat widget | TypeScript, React, Vite |
| `apps/consent-portal/` | Consent portal | TypeScript, Next.js |
| `apps/lending-portal/` | Lending web app (business owners apply, credit officers decide) | TypeScript, React, Vite |
| `backends/bank-backend/` | Bank backend API | JavaScript, Express |
| `platform/identity/thunderid/` | Identity bundle (YAML, imported into ThunderID) | YAML |
| `platform/consent/asgardeo/` | Consent model seed scripts | Bash |
| `samples/sme-lending/` | Sample papers for the SME lending demo, and the script that makes them | Python (reportlab) |
| `docs/` | Documentation ([map](docs/index.md)) | Markdown |

## Commands

Run each from the component's folder. Every component reads its settings from a
`.env` copied from `.env.example`.

| Component | Install | Run | Check |
|---|---|---|---|
| Agent | `uv sync` | `uv run ai-banking-agent` | `uv run python -m compileall -q src` |
| MCP server | `uv sync` | `uv run ai-banking-mcp-server` | `uv run python -m compileall -q src` |
| Lending MCP server | `uv sync` | `uv run ai-lending-mcp-server` | `uv run python -m compileall -q src && uv run pytest` |
| Document agent | `uv sync` | `uv run ai-lending-document-agent` | `uv run python -m compileall -q src && uv run pytest` |
| Credit agent | `uv sync` | `uv run ai-lending-credit-agent` | `uv run python -m compileall -q src && uv run pytest` |
| Bank portal | `npm ci` | `npm run dev` | `npm run lint && npm run build` |
| Consent portal | `npm ci` | `npm run dev` | `npm run lint && npm run typecheck && npm test` |
| Lending web app | `npm ci` | `npm run dev` | `npm run lint && npm test && npm run build` |
| Bank backend | `npm ci` | `npm run dev` | `npm test` |
| Docs | — | — | `markdownlint-cli2 "**/*.md"` and `vale docs` |

Ports, as set in each `.env.example`: portal 18000, MCP server 18010, agent 18020, bank backend 18030, lending MCP server 18040, Document agent 18050,
consent portal 18060, Credit agent 18070, lending web app 18080.

## Where facts live

Put a fact in one place and link to it. Do not copy it.

| Fact | Single source |
|---|---|
| Environment variables | Each component's `settings` module and `.env.example`; indexed in [docs/reference/configuration.md](docs/reference/configuration.md) |
| Scopes, roles, apps, agent | `platform/identity/thunderid/*.yaml`; explained in [docs/reference/scopes-and-roles.md](docs/reference/scopes-and-roles.md) |
| MCP tools | `mcp-servers/banking/src/ai_banking_mcp_server/tools/`; documented in [docs/reference/mcp-tools.md](docs/reference/mcp-tools.md). The lending server's are in `mcp-servers/lending/src/ai_lending_mcp_server/tools/`; documented in [docs/sme-lending/reference/lending-mcp-tools.md](docs/sme-lending/reference/lending-mcp-tools.md) |
| Bank API | `backends/bank-backend/openapi.yaml`; summarised in [docs/reference/bank-api.md](docs/reference/bank-api.md) |
| Consent model | `platform/consent/asgardeo/seed.sh`; documented in [docs/reference/consent-model.md](docs/reference/consent-model.md) |
| Why something is built a certain way | [docs/decisions/](docs/decisions/) |
| Known limitations | [docs/known-issues.md](docs/known-issues.md) |
| Fixes for known failures | [docs/how-to/troubleshoot.md](docs/how-to/troubleshoot.md) |

## Interface specs

Each interface's spec sits beside the component that serves it. The code is the
source of truth; regenerate the spec in the same change that alters the
interface.

| Interface | Spec | How to regenerate |
|---|---|---|
| Chat API | `agents/banking-assistant/openapi.yaml` (OpenAPI 3.1) | Start the agent and save `GET /openapi.json` as YAML, keeping the header comment. Agent Manager reads this file when it registers the agent. |
| MCP tools | `mcp-servers/banking/mcp-tools.json` and `mcp-servers/lending/mcp-tools.json` (MCP `tools/list`, protocol 2025-06-18) | From the server's folder, run `uv run python -m tests.test_tool_contract`; it lists the tools in process, and `tests/test_tool_contract.py` fails while the snapshot is stale. An MCP server's contract is its tool list, not an OpenAPI file. |
| Document agent API | `agents/lending-document/openapi.yaml` (OpenAPI 3.1) | Start the agent with `AGENT_TASK__API_KEY` set (`POST /tasks` is mounted only then) and save `GET /openapi.json` as YAML, keeping the header comment. The gateway webhook route is internal and left out on purpose. |
| Credit agent API | `agents/lending-credit/openapi.yaml` (OpenAPI 3.1) | As for the Document agent. The Credit agent is its twin: a fix to `server.py`, `identity.py`, `__init__.py` or `settings.py` in one is applied to the other (they differ only in defaults and the Credit agent's run limits). |
| Lending MCP route | `mcp-servers/lending/openapi.yaml` (OpenAPI 3.0.3) | Hand-written. It describes only the HTTP route (`POST`, `GET`, `DELETE /mcp`) so the API Platform can import it; the tool contract is the snapshot above. |
| Bank API | `backends/bank-backend/openapi.yaml` (OpenAPI 3) | Hand-written. Edit it with the bank backend, and re-import it on the API gateway. |

## Rules

- **Never commit secrets.** `.env`, `*.env`, `*.har`, `Config.toml` and `.tmp/`
  are ignored. Never print tokens, cookies or secrets in logs or output. HAR
  files hold session tokens: keep them under `.tmp/`.
- **Tool descriptions are generic.** Describe what a tool does, its inputs,
  outputs and limits. Do not script a single use case into a tool description
  or the system prompt.
- **The username comes from the verified token, never from tool arguments.**
  It decides whose data is read and whose passkey approves a payment.
- **Define a tool only in the MCP server.** The agent builds its tools from the
  server's `tools/list` (`chat_agent.py`, `mcp_tools`), so the name,
  description and input schema come from the server. Do not add hand-written
  tool wrappers to the agent.
- **Do not weaken a control to make something work.** Consent, step-up, scope
  checks and guardrails are the product. If one blocks you, find out why; see
  [docs/explanation/security-model.md](docs/explanation/security-model.md).
- **Record decisions.** A change to the design gets an ADR in
  [docs/decisions/](docs/decisions/).

## Commits

Conventional prefix and an imperative summary, for example
`Fix: Fail a turn that has no MCP tools instead of running the model without them`.
Prefixes in use: `Feat`, `Fix`, `Perf`, `Build`, `Docs`, `Refactor`, `Test`.
Commit only what the task changed; leave unrelated work in the tree alone.

## Before you say a task is done

1. The component builds and its checks pass (see Commands).
2. You exercised the change: run the flow, or the closest check in
   [docs/how-to/verify-deployment.md](docs/how-to/verify-deployment.md).
3. Docs that describe the changed behaviour are updated, including
   `last_reviewed`.
4. No secret is in the diff.
