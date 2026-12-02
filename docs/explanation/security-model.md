---
title: Security model
description: The assistant's trust boundaries, the threats it is designed against, the controls at each hop, and the risks accepted for now.
audience: [developers, operators, agents]
last_reviewed: 2026-12-02
---

# Security model

The assistant puts a language model between a customer and their bank account.
The model is useful and untrusted: it can be confused, manipulated by what it
reads, or simply wrong. The security model therefore assumes the model, and the
agent around it, may misbehave, and puts every control that protects the
customer's money and data outside it.

## Assets

| Asset | Why it matters |
|---|---|
| The customer's money | A payment cannot be undone |
| The customer's financial data | Balances, transactions and payees are private |
| The customer's identity and tokens | Whoever holds them can act as the customer |
| Secrets (client secrets, flow secrets, API keys) | They let a component act as itself |

## Trust boundaries

```mermaid
flowchart LR
  subgraph untrusted[Untrusted]
    browser[Browser]
    llm[LLM]
  end
  subgraph semi[Constrained by delegation]
    agent[Agent]
  end
  subgraph trusted[Enforces the controls]
    gw[Gateways and MCP proxy]
    mcp[MCP server]
    bank[Bank API]
    idp[(Identity provider)]
    cs[(Consent store)]
  end
  browser --> gw --> agent --> gw --> mcp --> gw --> bank
  agent <--> llm
```

- **The browser and the model are untrusted.** Nothing they send is believed
  without a check.
- **The agent is constrained, not trusted with decisions.** It holds the
  customer's delegated token and nothing more powerful. The model cannot approve
  consents or payments; the agent process relays the customer's answers and is
  trusted to relay them honestly.
- **The MCP server, gateways, identity provider and consent store enforce the
  controls.** The MCP server is trusted to record consent approvals (see
  [ADR 0002](../decisions/0002-mcp-server-records-approvals.md)).

## Threats and controls

| Threat | Control | Where |
|---|---|---|
| A component acts with the customer's full access | Token exchange narrows scopes at each hop; the `act` chain records who acted | Identity provider, every hop |
| The model reads data the customer did not agree to share | Consent checked per element before each read | MCP server |
| The model pays without the customer | One payment card, approved with a passkey; payee, amount and reason come from the arguments the sealed state is bound to, the account from the customer's answer; the payment consent is single-use | MCP server |
| The model pays from the wrong account | The account is chosen by the customer on the payment card, never a tool argument, and checked against their own accounts | MCP server |
| The model acts for a different customer | The customer is taken from the verified token, never from arguments | MCP server |
| A replayed or forged approval | Sealed request state bound to tool, arguments, principal and stage | MCP server |
| The model invents data | Answers only from tool results; a turn fails if tools are unavailable; groundedness monitored | Agent, monitors |
| A tool is called without the right scope | Per-tool scope check at the MCP proxy, again at the MCP server | MCP proxy, MCP server |
| The agent endpoint is called directly | The agent accepts only gateway traffic (API key injected by the gateway) and the customer's JWT | Gateway, agent |
| Prompt injection or off-topic use | A scope instruction added at the LLM gateway; output grounded in tools | LLM gateway (partial) |
| Sensitive data sent to the model provider | Account numbers, emails, phone numbers masked before the model sees them | LLM gateway |
| Runaway cost or loops | Token-rate and cost-budget limits; iteration and latency monitors | LLM gateway, monitors |
| Secrets leak | Secrets only in `.env` or the platform's secret store; HAR files and configs ignored by git | Repository, platform |

## Accepted risks

These are known and accepted for now. Each is tracked in
[Known issues](../known-issues.md).

- **The agent can bypass the MCP server.** Token exchange grants any scope the
  customer's token holds, without checking the actor's roles. A compromised
  agent could therefore obtain a bank token and call the bank API directly,
  skipping consent and step-up. A gateway rule allowing bank tokens only from
  the MCP server's client would close it; it is not applied.
- **Approvals are relayed and recorded by the solution.** The agent relays the
  customer's answer and the MCP server records it, so a compromised agent
  process or MCP server could approve on the customer's behalf.
- **The passkey prompt does not show the payment.** It signs the identity
  provider's random challenge, so the customer authenticates after seeing the
  payment, not over its details (this is not PSD2 dynamic linking). The payment
  consent is a record for the consent portal and audit; nothing downstream
  (gateway or bank) checks a payment against it. The MCP server alone binds
  what is paid to what was approved.
- **The scope instruction is advisory.** The model may still answer some
  off-topic questions; there is no classifier-based prompt-injection guardrail.
- **Unmasked account numbers in replies.** Masking hides them from the model
  provider, not from the customer's reply.

## Related

- [Delegation chain](delegation-chain.md)
- [Consent](consent.md)
- [Payment step-up](payment-step-up.md)
- [SECURITY.md](../../SECURITY.md): reporting a vulnerability
