---
title: Architecture
description: The assistant's components, how a chat request flows through them, and how they are deployed.
audience: [developers, operators, agents]
last_reviewed: 2026-12-02
---

# Architecture

The assistant has five services of its own and depends on three external
services. This page describes them with the
[C4 model](https://c4model.com/): first the system in its context, then the
containers inside it.

## System context

```mermaid
flowchart TB
  customer([Bank customer])
  subgraph apex[Apex Banking AI Assistant]
    system[Portals, agent, MCP server, bank API]
  end
  idp[(Identity provider<br/>ThunderID)]
  consent[(Consent store<br/>Asgardeo Consent Management)]
  llm[(LLM<br/>Anthropic Claude)]
  customer -- signs in, chats, approves --> apex
  apex -- tokens, token exchange, passkeys --> idp
  apex -- create, approve, read, revoke consents --> consent
  apex -- model calls --> llm
```

| External system | What the assistant uses it for |
|---|---|
| Identity provider (ThunderID) | Customer sign-in with a password or passkey, passkey setup, token exchange for each hop, the agent's identity, and the payment step-up |
| Consent store (Asgardeo Consent Management v2) | Storing consents and their state |
| LLM (Anthropic Claude) | The agent's reasoning and tool selection |

## Containers

```mermaid
flowchart LR
  customer([Customer])
  subgraph web[Browser]
    portal[Bank portal<br/>React]
    cportal[Consent portal<br/>Next.js]
  end
  gw{{API gateway<br/>JWT and scope checks}}
  agent[Banking agent<br/>Python, Pydantic AI]
  proxy{{MCP proxy<br/>per-tool scope checks}}
  mcp[Banking MCP server<br/>Python, MCP SDK]
  bank[Bank API<br/>mock, Node.js]
  customer --> portal & cportal
  portal -- "/chat" --> gw --> agent
  portal -- "/accounts …" --> gw
  agent -- "MCP tools" --> proxy --> mcp
  mcp -- "bank calls" --> gw --> bank
  agent -. model .-> llm[(LLM)]
  mcp -. consents .-> cs[(Consent store)]
  cportal -. consents .-> cs
```

| Container | Responsibility | Talks to |
|---|---|---|
| Bank portal (`apps/portal`) | Signs the customer in; shows accounts; hosts the chat; shows consent and payment prompts | Gateway (bank API, chat), identity provider |
| Consent portal (`apps/consent-portal`) | Lists, approves and withdraws the customer's consents (server-side session) | Identity provider, consent store |
| Banking agent (`agents/banking-assistant`) | Runs a chat turn: plans, calls MCP tools, relays approval prompts; exchanges the customer token for an MCP token | MCP server (through the proxy), LLM, identity provider |
| Banking MCP server (`mcp-servers/banking`) | Exposes the tools; checks the token and scopes; gates reads on consent; runs the payment step-up; exchanges for a bank token | Bank API (through the gateway), consent store, identity provider |
| Bank API (`backends/bank-backend`) | Accounts, transactions, payees, payments (in-memory sample data) | — |

The gateway and the MCP proxy are deployment infrastructure, not code in this
repository. They check every token before it reaches a service; the services
check it again.

## A chat turn, step by step

1. The customer signs in to the bank portal and gets an access token for the
   assistant's resource (`urn:apex`) carrying the scopes their roles allow.
2. The portal sends the message to the agent's `/chat` endpoint with that
   token. The gateway checks the token's audience and the chat scope.
3. The agent exchanges the customer token for an MCP token (customer as
   subject, agent as actor) and lists the MCP tools.
4. The model plans the turn, names the tools it needs, and calls them.
5. The MCP proxy checks the scope for that tool; the MCP server checks the token
   again.
6. For a read, the MCP server looks for an active consent that covers it. If
   none exists, it creates one and returns an approval prompt; the agent passes
   it to the portal, and the customer approves it. The turn then resumes.
7. The MCP server exchanges the token again for a bank token (adding itself to
   the `act` chain) and calls the bank API.
8. The agent answers from the tool results.

Payments add one round before step 7: a payment card the customer approves with
their passkey, as one answer. See [Payment step-up](payment-step-up.md).

## Deployment

Each component ships as a container image built from its own `Dockerfile`, with
settings from environment variables. Ports, as set in each `.env.example`:

| Component | Port |
|---|---|
| Bank portal | 18000 |
| MCP server | 18010 |
| Agent | 18020 |
| Bank backend | 18030 |
| Consent portal | 18060 |

Supported targets:

- **Your machine:** [Run locally](../how-to/run-locally.md).
- **WSO2 Cloud:** the portals as web apps, the bank and MCP server as platform
  components, the agent on Agent Manager, identity on the ThunderID Data Plane,
  and gateways in front. See [Deploy to WSO2 Cloud](../how-to/deploy-to-wso2-cloud.md).

## Related

- [How a question flows](request-flow.md): one question, end to end
- [Delegation chain](delegation-chain.md)
- [Security model](security-model.md)
- [Scopes and roles](../reference/scopes-and-roles.md)
