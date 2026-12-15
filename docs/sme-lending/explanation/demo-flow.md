---
title: SME lending demo flow
description: The approval flow and the happy path of the SME loan demo, step by step, with the other paths.
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# SME lending demo flow

## Approval flow

```mermaid
flowchart TD
  classDef person fill:#17223A,stroke:#17223A,color:#FFFFFF
  classDef agent fill:#FFF0E6,stroke:#F14E23,stroke-width:2px,color:#17223A
  classDef rule fill:#F2F2F2,stroke:#565656,color:#17223A
  classDef state fill:#FFFFFF,stroke:#565656,stroke-dasharray:4 3,color:#17223A

  A([SME owner applies]):::person --> S1[/Submitted/]:::state
  S1 --> B[Document agent verifies the application]:::agent
  B --> Q1{Anything missing<br/>or unclear?}
  Q1 -- Yes --> S2[/Waiting for owner/]:::state --> C([SME owner fixes and re-uploads]):::person --> S1
  Q1 -- No --> SP[/Papers complete/]:::state --> D[Background refresh<br/>fixed rules]:::rule
  D --> Q2{Watch-list match?}
  Q2 -- Yes --> S3[/Manual work/]:::state
  Q2 -- No --> SA[/Analysis/]:::state --> E[Credit agent analyses<br/>and recommends]:::agent
  E --> S4[/Ready for decision/]:::state
  S4 --> F([Credit officer reviews the agent's work]):::person
  F --> Q3{Satisfied?}
  Q3 -- "No, send back with a note" --> E
  Q3 -- "Yes, or after editing" --> G([Credit officer approves/declines]):::person
  G -- Approved --> S5[/Offer ready/]:::state --> H([SME owner sees the offer and accepts]):::person
  G -- Declined --> S6[/Not approved/]:::state --> I([SME owner sees reasons and Talk to us]):::person
  B -. "agent fails or is stopped" .-> M([Credit officer does it by hand]):::person
  E -. "agent fails or is stopped" .-> M
```

## Happy path, step by step

```mermaid
sequenceDiagram
  autonumber
  actor Owner as SME owner
  participant Web as Lending web app
  participant Loan as Loan system
  participant GW as API gateway
  participant Doc as Document agent
  participant Cred as Credit agent
  participant MCP as Lending MCP server
  participant Calc as Credit calculator
  actor Officer as Credit officer

  Owner->>Web: Fill form, upload papers, give consent
  Web->>Loan: Submit application
  Loan-->>Web: Status: Submitted
  Loan-->>GW: Response: Submitted
  GW->>Doc: Webhook after the response
  Doc->>MCP: Get papers (tool call)
  MCP->>Loan: Fetch papers
  Doc->>MCP: Submit extracted figures (tool call)
  MCP->>Loan: Save figures, nothing missing
  Loan->>Loan: Status: Papers complete
  Loan-->>GW: Response: Papers complete
  GW->>Cred: Webhook after the response
  Cred->>MCP: Get application, figures, business (tool calls)
  MCP->>Loan: Fetch data
  Cred->>MCP: Assess affordability (tool call)
  MCP->>Loan: Screen the business, read its history (status: Analysis)
  MCP->>Calc: Affordability, rate
  Calc-->>Cred: Numbers (via MCP)
  Cred->>MCP: Submit recommendation (tool call)
  MCP->>Loan: Save recommendation with evidence
  Loan-->>Web: Status: Ready for decision
  Officer->>Web: Open case, review agent's work
  Officer->>Web: Approve (confirms the terms)
  Web->>Loan: Record approval
  Loan-->>Web: Status: Offer ready
  Owner->>Web: View offer and accept
  Web->>Loan: Record acceptance
```

1. The SME owner fills in the form, uploads papers and gives consent in the lending web app.
2. The web app submits the application to the loan system. Status: Submitted.
3. After the loan system answers, the API gateway calls the Document agent's webhook with the response.
4. The Document agent fetches the papers through the Lending MCP server, pulls out the figures and sends them back. Nothing is missing. Status: Papers complete.
5. After the loan system answers, the API gateway calls the Credit agent's webhook with the response (see [Architecture](architecture.md)).
6. The Credit agent reads the application with its stored figures and the business record, then asks the MCP server for the affordability assessment. The server screens the business with fixed rules, reads the account history, and runs the credit calculator. No match. Status: Analysis.
7. The calculator returns the monthly repayment, the rate and the cash cover. The server calculates every number; the agent cannot change one.
8. The Credit agent saves its recommendation with evidence. The server stores its own numbers beside the agent's words. Status: Ready for decision.
9. The credit officer opens the application, reviews the agents' work and approves after confirming the terms.
10. The loan system records the decision. Status: Offer ready.
11. The SME owner sees the offer and accepts it.

## Other paths

Status names are defined in [Application status](../reference/application-status.md).

| Situation | What happens |
|---|---|
| Papers missing, unreadable or conflicting | Status: Waiting for owner. The owner sees an "Action needed" banner, fixes the papers, and the Document agent runs again |
| Possible watch-list match | The application is held for a compliance officer (roadmap). The owner sees "Under review" |
| Credit officer not satisfied | The officer sends the application back with a note; the Credit agent runs again |
| Agent fails or is stopped | The application stays in its status and a log line says so; an operator re-runs the agent. There is no automatic retry yet (see [Known issues](../../known-issues.md)) |
| Credit officer sends back again and again | The demo sets no limit on send-backs. A limit is on the roadmap |
| Owner does not reply | The application stays in Waiting for owner. Closing it after 14 days is on the roadmap |
| Credit officer declines | Status: Not approved. The owner sees plain-language reasons and a "Talk to us" option |
