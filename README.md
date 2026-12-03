# Apex Banking AI Assistant

An AI banking assistant for the fictional **Apex Bank**. A customer signs in to
the bank portal and chats with an agent that reads their accounts, balances,
transactions and saved payees, and pays saved payees for them.

The assistant never holds more access than the customer gave it:

- **Delegated access.** Every call carries the customer's own identity. The
  agent and the MCP server act *for* the customer, and each hop is recorded in
  the token's `act` claim.
- **Consent before data.** The customer approves which data the assistant may
  read, and can review and withdraw that approval in the consent portal.
- **A passkey before money moves.** Each payment is shown in full and
  approved with a fresh passkey, in one press.

```mermaid
flowchart LR
  customer([Customer]) --> portal[Bank portal]
  customer --> cportal[Consent portal]
  portal -- chat --> agent[Banking agent]
  agent -- MCP tools --> mcp[Banking MCP server]
  mcp --> bank[Bank API]
  portal -- reads --> bank
  mcp -. consents .-> consent[(Consent store)]
  cportal -. consents .-> consent
  idp{{Identity provider}} -. tokens .- portal & agent & mcp & bank
```

## Components

| Path | Component | Stack |
|---|---|---|
| [`apps/portal/`](apps/portal/) | Bank portal with the chat widget | React, Vite |
| [`apps/consent-portal/`](apps/consent-portal/) | Consent portal: review, approve and withdraw consents | Next.js |
| [`agents/banking-assistant/`](agents/banking-assistant/) | Chat agent: plans, calls MCP tools, relays approvals | Python, Pydantic AI |
| [`mcp-servers/banking/`](mcp-servers/banking/) | Banking MCP server: tools, consent gate, payment step-up | Python, MCP SDK |
| [`backends/mock-bank/`](backends/mock-bank/) | Mock bank API | Node.js, Express |
| [`platform/identity/thunderid/`](platform/identity/thunderid/) | Identity bundle: apps, agent, roles, scopes, sign-in flows | ThunderID |
| [`platform/consent/asgardeo/`](platform/consent/asgardeo/) | Consent model seed: elements and purposes | Asgardeo Consent Management |

Each component builds on its own: it has a `Dockerfile`, a `.env.example` and a
README. A component that serves an interface keeps its spec beside its code:
`agents/banking-assistant/openapi.yaml` (chat API),
`mcp-servers/banking/mcp-tools.json` (MCP tools) and
`backends/mock-bank/openapi.yaml` (bank API).

## Getting started

- **Try it:** [Your first conversation](docs/tutorials/first-conversation.md)
- **Run it on your machine:** [Run locally](docs/how-to/run-locally.md)
- **Deploy it:** [Deploy to WSO2 Cloud](docs/how-to/deploy-to-wso2-cloud.md)
- **Understand it:** [Overview](docs/explanation/overview.md) and
  [Architecture](docs/explanation/architecture.md)

### Live demo

The development deployment on WSO2 Cloud:

| Portal | URL |
|---|---|
| Bank portal (chat with the assistant) | <https://web-apex-bank-por-development-wc-01a1cfad--372d46e6.gateway.dp.dev.cloud.wso2.com> |
| Consent portal (review and withdraw consents) | <https://xhgdmq9g96-gw-p1.gateway.dp.dev.cloud.wso2.com/apex-consent-portal-web> |

These are development URLs. They change if the components are recreated; the
current ones are on each component's endpoint in the WSO2 Cloud console. Sign
in with the demo customer below.

### Demo sign-in

The identity bundle creates one demo customer, used for both portals:

| Field | Value |
|---|---|
| Username | `alex.morgan` |
| Email | `alex@apexbank.com` |
| Password | The value of `APEX_USER_PASSWORD` in `platform/identity/thunderid/apex-thunderid.env`, set when you provision identity |

The password is not a fixed default: each deployment sets its own, so it
never appears in the repository. See [Configure identity](docs/how-to/configure-identity.md).

The full map of the documentation is in [docs/index.md](docs/index.md).
Coding agents should start with [AGENTS.md](AGENTS.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see
[SECURITY.md](SECURITY.md).

## License

[Apache License 2.0](LICENSE)
