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
| [`backends/bank-backend/`](backends/bank-backend/) | Bank backend API | Node.js, Express |
| [`platform/identity/thunderid/`](platform/identity/thunderid/) | Identity bundle: apps, agent, roles, scopes, sign-in flows | ThunderID |
| [`platform/consent/asgardeo/`](platform/consent/asgardeo/) | Consent model seed: elements and purposes | Asgardeo Consent Management |
| [`apps/lending-portal/`](apps/lending-portal/) | Lending web app: business owners apply, credit officers decide | React, Vite |
| [`agents/lending-document/`](agents/lending-document/), [`agents/lending-credit/`](agents/lending-credit/) | Document agent and Credit agent for the SME lending demo | Python, Pydantic AI |
| [`mcp-servers/lending/`](mcp-servers/lending/) | Lending MCP server: the two agents' tools | Python, MCP SDK |
| [`samples/sme-lending/`](samples/sme-lending/) | Sample papers for the lending demo | Python, reportlab |

Each component builds on its own: it has a `Dockerfile`, a `.env.example` and a
README. A component that serves an interface keeps its spec beside its code:
`agents/banking-assistant/openapi.yaml` (chat API),
`mcp-servers/banking/mcp-tools.json` (MCP tools) and
`backends/bank-backend/openapi.yaml` (bank API).

## How it works

A question, from sign-in to the answer. The first question needs the
customer's approval to read their accounts:

```mermaid
sequenceDiagram
    autonumber
    participant P as Bank portal
    participant I as Identity provider
    participant A as Agent
    participant M as MCP server
    participant C as Consent service
    participant B as Bank API

    P->>I: Sign in: code + PKCE (password or passkey)
    I-->>P: Customer token
    P->>A: POST /chat (answer comes by polling)
    A->>I: Token exchange: customer token, actor = agent
    A->>M: tools/call get_transactions
    M->>C: No active consent: create a pending one
    M-->>A: Input required: consent form
    A-->>P: Show the form
    Note over P: Customer approves
    P->>A: Approval
    A->>M: tools/call again, with the answer
    M->>C: Approve: consent active
    M->>I: Token exchange: bank token, actor = MCP server
    M->>B: GET /transactions
    M-->>A: Transactions
    A-->>P: The answer
```

A payment adds a passkey: the card shows the payment, and pressing Approve
opens the device prompt.

```mermaid
sequenceDiagram
    actor U as Customer
    participant P as Bank portal
    participant A as Agent
    participant M as MCP server
    participant I as Identity provider
    participant C as Consent service
    participant B as Bank API

    A->>M: make_payment(payee, amount, reason)
    M->>B: Read payee and accounts
    M->>I: Start the passkey step-up
    M-->>A: Payment card with passkey challenge
    A-->>P: Show payee, amount, account choice
    U->>P: Press Approve
    P->>U: Device passkey prompt
    P->>A: Approval, account, signed assertion
    A->>M: make_payment again, with the answer
    M->>I: Verify the assertion
    M->>B: Re-read payee: unchanged?
    M->>C: Create and approve a single-use consent
    M->>I: Token exchange: bank token
    M->>B: POST payment
    M->>C: Revoke the consent
    M-->>A: Payment record
```

The gateways and the MCP proxy sit between these hops and check tokens and
scopes. For the details, see [How a question flows](docs/explanation/request-flow.md)
and [Payment step-up](docs/explanation/payment-step-up.md).

## SME lending demo

A second demo in the same repository. A small business applies for a loan online. Two AI agents check the papers and
analyse the loan in the background. A credit officer reviews their work and makes the decision. The agents never decide.

```mermaid
flowchart LR
  owner([SME owner]) --> web[Lending web app]
  officer([Credit officer]) --> web
  web --> loan[Loan API<br/>gateway and backend]
  loan -. "gateway starts" .-> doc[Document agent]
  loan -. "gateway starts" .-> cred[Credit agent]
  doc & cred -- MCP tools --> mcp[Lending MCP server]
  mcp --> loan
```

To try it, you need a deployed stack and its demo password (see
[Try the SME lending demo](docs/sme-lending/try-it.md)). Then:

1. Open the lending web app and sign in as Alex Morgan (`alex.morgan.biz`), the owner of GreenLeaf Packaging.
2. Choose **Apply for a business loan**: amount `250000`, term `5` years, purpose `Equipment`, and the three PDFs in
   [`samples/sme-lending/01-approve-greenleaf/`](samples/sme-lending/01-approve-greenleaf/). Within about 45 seconds the
   application is **Under review**.
3. In a private window, sign in as Naomi Whitfield (`naomi.whitfield`), the credit officer, and open the application.
   The Credit agent suggests **Approve**; the calculator shows a repayment of $5,129.13 and a cash cover of 1.18.
4. Choose **Approve**.
5. As Alex, open the offer and accept it.

To see it first, watch the [demo videos](docs/sme-lending/demo-videos.md): four short clips for the owner, the credit
officer and the administrator.

The walkthrough also covers a decline, a business held for screening, a missing paper, an unreadable scan, the file
check and a hostile paper. For a 10 minute presenter script see the [demo script](docs/sme-lending/demo-script.md); for
the architecture, use cases and user stories see the [SME lending docs](docs/sme-lending/index.md).

## Getting started

- **Try it:** [Your first conversation](docs/tutorials/first-conversation.md)
- **Watch it:** the retail assistant's [demo videos](https://drive.google.com/drive/folders/1GUv2nQ_AzSkkgumuUJwXvXFCKT6IfbQN?usp=sharing) (six short clips for customers and admins) and the SME
  lending [demo videos](https://drive.google.com/drive/folders/1IV8sgBYYTF_TB5M53qeXXebwER4RfEV8?usp=sharing) (see the [clip guide](docs/sme-lending/demo-videos.md))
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
| Lending portal (SME loans; see above) | <https://web-apex-lending--development-wc-01a1cfad--823641b8.gateway.dp.dev.cloud.wso2.com> |

These are development URLs. They change if the components are recreated; the
current ones are on each component's endpoint in the WSO2 Cloud console. Sign
in with the demo people below.

### Demo sign-in

The identity bundle creates the demo people. Passwords are not fixed defaults: each deployment sets its own when
you provision identity, so they never appear in the repository. See
[Configure identity](docs/how-to/configure-identity.md).

**Retail assistant** (bank portal and consent portal):

| Username | Name | Password |
|---|---|---|
| `alex.morgan` | Alex Morgan (`alex@apexbank.com`), the retail customer | `APEX_USER_PASSWORD` in `platform/identity/thunderid/apex-thunderid.env` |

**SME lending demo** (lending portal):

| Username | Name and role | Business | Password |
|---|---|---|---|
| `alex.morgan.biz` | Alex Morgan, business owner (the same person as the retail customer) | GreenLeaf Packaging | `APEX_USER_PASSWORD` |
| `priya.nair` | Priya Nair, business owner | Northside Print Co | `APEX_LENDING_USER_PASSWORD` |
| `marcus.webb` | Marcus Webb, business owner | Harbour Foods | `APEX_LENDING_USER_PASSWORD` |
| `naomi.whitfield` | Naomi Whitfield, credit officer | | `APEX_LENDING_USER_PASSWORD` |

Both variables are in `platform/identity/thunderid/apex-thunderid.env`, a git-ignored copy of
`apex-thunderid.env.example`. Which owner suits which scenario, and what to expect, is in
[Try the SME lending demo](docs/sme-lending/try-it.md).

The full map of the documentation is in [docs/index.md](docs/index.md).
Coding agents should start with [AGENTS.md](AGENTS.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see
[SECURITY.md](SECURITY.md).

## License

[Apache License 2.0](LICENSE)
