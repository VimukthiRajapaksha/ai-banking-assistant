---
title: Architecture decision records
description: Index of the decisions that shaped the assistant, in MADR format.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# Architecture decision records

Each record explains one decision: the context, the options considered, the
choice, and its consequences. Records use the [MADR](https://adr.github.io/madr/)
format. Read the relevant record before changing a design it covers; if you
change the decision, add a new record that supersedes it.

| ADR | Decision | Status |
|---|---|---|
| [0001](0001-one-resource-server.md) | One identity resource server for every hop | Accepted |
| [0002](0002-mcp-server-records-approvals.md) | The MCP server records consent approvals | Accepted |
| [0003](0003-consent-in-asgardeo.md) | Store consents in Asgardeo Consent Management | Accepted |
| [0004](0004-payment-step-up-in-mcp.md) | Payment step-up runs inside the MCP tool | Accepted |
| [0005](0005-tools-defined-by-mcp-server.md) | Tools are defined only by the MCP server | Accepted |
| [0006](0006-mcp-through-proxy.md) | The agent reaches the MCP server through an MCP proxy | Accepted |
| [0007](0007-guardrails-on-agent-binding.md) | Guardrails on the agent's model binding, not the provider | Accepted |
| [0008](0008-agent-bypass-accepted.md) | Accept that the agent can exchange for bank scopes | Accepted |
| [0009](0009-background-chat-turns.md) | Run chat turns in the background when the client asks | Accepted |
| [0010](0010-read-only-mode-and-capability-neutral-prompt.md) | Read-only mode, and a system prompt that describes no capability | Accepted |
| [0011](0011-tool-design-conventions.md) | Tool design conventions | Accepted |
| [0012](0012-passkeys-on-the-sign-in-page.md) | Passkeys are set up and used on the identity provider's sign-in page | Accepted |
| [0013](0013-approve-payments-with-the-passkey.md) | A payment is approved with the passkey, on the card that shows it | Accepted |
| [0014](0014-sme-lending-in-this-repository.md) | The SME lending demo lives in this repository and reuses the shared platform | Accepted |
| [0015](0015-loan-system-and-calculator-are-mocks.md) | The loan system and credit calculator are mocks in the bank backend | Accepted |
| [0016](0016-event-bridge-starts-agents.md) | An event bridge starts the agents when an application changes status | Superseded by 0021 |
| [0017](0017-two-agents-least-access.md) | Two agents, each with only the access its job needs | Accepted |
| [0018](0018-one-human-reviewer.md) | One human reviewer decides, with no passkey step | Accepted |
| [0019](0019-application-is-one-document.md) | A loan application is one document, changed with PATCH | Accepted |
| [0020](0020-lending-mcp-server.md) | The lending MCP server reads a pass, calls with its own token, and sets the status | Accepted |
| [0021](0021-lending-agents-and-their-trigger.md) | The lending agents start from a gateway interceptor and the code sets the application id | Accepted |
| [0022](0022-credit-agent.md) | The Credit agent recommends from the server's numbers and holds four scopes | Accepted |
| [0023](0023-loan-api-ownership-and-roles.md) | The loan API knows who owns an application, and the portal has its own roles and scopes | Accepted |
| [0024](0024-lending-web-app.md) | One web app with two role-routed areas, built to be safe in a browser | Accepted |

To add a record, copy [template.md](template.md) to the next number.
