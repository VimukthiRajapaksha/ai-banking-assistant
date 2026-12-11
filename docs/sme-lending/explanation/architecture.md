---
title: SME lending architecture
description: The components of the SME loan demo, how background agents are started, why an event bridge is used, and the safety controls.
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# SME lending architecture

```mermaid
flowchart LR
  classDef person fill:#17223A,stroke:#17223A,color:#FFFFFF
  classDef built fill:#FFF0E6,stroke:#F14E23,stroke-width:2px,color:#17223A
  classDef config fill:#FFFFFF,stroke:#FF6700,stroke-width:2px,color:#17223A
  classDef existing fill:#F2F2F2,stroke:#565656,color:#17223A
  classDef external fill:#FFFFFF,stroke:#565656,stroke-dasharray:4 3,color:#17223A

  owner([SME owner]):::person
  officer([Credit officer]):::person
  admin([Bank admin]):::person

  subgraph choreo[Choreo Cloud]
    subgraph devp[Developer Platform]
      web[Lending web app]:::built
    end
    subgraph idp[Identity Platform]
      ids[Logins,<br/>agent identities, consent]:::config
    end
    subgraph apip[API Platform]
      apigw{{API gateway}}:::config
    end
    subgraph intp[Integration Platform]
      bridge[Event bridge]:::built
      mcp[Lending MCP server]:::built
    end
    subgraph agp[Agent Platform]
      doc[Document agent]:::built
      cred[Credit agent]:::built
      ctl{{MCP proxy, LLM guardrails,<br/>traces, kill switch}}:::config
    end
  end

  subgraph bank[Existing bank systems: mocked in the demo]
    loan[(Loan system)]:::existing
    calc[(Credit calculator)]:::existing
    core[(Core banking)]:::existing
  end

  llm[(AI model)]:::external

  owner & officer --> web
  admin --> ctl
  web -. sign in .-> ids
  web --> apigw --> loan
  loan -- status changed --> bridge
  bridge -- start task --> apigw --> doc & cred
  doc & cred --> ctl
  ctl -- tool calls --> mcp
  ctl -. model calls .-> llm
  mcp --> apigw
  apigw --> calc & core
```

## Components

| Component | What it does | Runs on | Built, configured or existing |
|---|---|---|---|
| Lending web app | Owner side: apply, upload, consent, status, offer. Credit officer side: queue, review, decide | Developer Platform | Built (adapted from the reference portal) |
| Document agent | Reads the uploaded papers, pulls out figures with page references, flags missing or unclear items | Agent Platform | Built |
| Credit agent | Compares figures with bank activity, finds patterns, asks the credit calculator for numbers, writes a recommendation with evidence | Agent Platform | Built |
| Lending MCP server | The only way agents reach bank data and the credit calculator. Works on the one application named in each call, reads the owner's consent record from it, and sets its status | Integration Platform | Built |
| Event bridge | Hears status changes from the loan system and starts the right agent | Integration Platform | Built (small integration flows) |
| API Platform gateway | Checks who is calling and whether they are allowed, in front of every API | API Platform | Configured |
| Identity Platform | Logins, agent identities, consent | Identity Platform | Configured |
| Agent Platform controls | MCP proxy, AI guardrails, traces, kill switch | Agent Platform | Configured |
| Loan system | Stores each application, its papers and its status; announces status changes | Integration Platform (bank backend) | Existing in a bank; mocked |
| Credit calculator | Works out affordability, risk grade, rate and reason codes | Integration Platform (bank backend) | Existing in a bank; mocked |
| Core banking | Accounts and transactions | Integration Platform (bank backend) | Existing in a bank; mocked |
| AI model | The agents' reasoning | External provider, reached through the Agent Platform | External |

## How the agents are started

The two agents are background agents: they are started by an event, not by a person typing. This pattern is often called an "ambient" agent.

1. The SME owner submits. The web app calls the loan system, which saves the application with status Submitted.
2. The loan system sends a short REST message to the event bridge, for example: `POST /events {"applicationId": "123", "status": "SUBMITTED"}`.
3. The event bridge looks up its rule (Submitted means start the Document agent), gets a token, and calls the agent through the API gateway: `POST /tasks {"caseId": "123", "task": "check-papers"}`.
4. The agent replies "202 Accepted" at once and works in the background.
5. When it finishes, the agent sends its result through the Lending MCP server. The loan system saves it, changes the status, and sends the next event.

The agents are deployed on the Agent Platform as Custom API agents, each with a small "start task" endpoint.

## Why the event bridge is there

In a real bank, the loan system is often a vendor product that is slow and risky to change. The event bridge keeps all knowledge of the AI agents out of it. The event bridge:

- Decides which agent handles which status.
- Gets the security token for each agent call.
- Retries a failed agent once, then sends the application to the credit officer for manual work.
- Lets the bank add or change an agent by changing a rule, not the loan system.

In the demo the loan system is a mock, so the bridge is thin. It is kept because it shows the message "your core systems do not change". If time is short, the loan system can call the agents directly and the bridge moves to the roadmap.

## Why the web app never calls an agent

- The agents take minutes. The owner should not wait, and closing the browser must not leave work half done.
- If browsers could call agents, a logged-in user could start an agent on any application or skip steps.
- The order of steps (papers, background refresh, analysis) must be enforced by the loan system, not the browser.
- Someone must handle failures. A browser cannot be trusted to.

## Where status is kept

The loan system is the single record of every application and its status. The web app reads the status from it, through the API gateway, and refreshes it every few seconds. The agents keep no status of their own. The bank backend keeps data in memory today; if applications must survive a restart, store them in a small file or SQLite database.

## Safety controls

| Control | How it works |
|---|---|
| Agent identity | Each agent has its own identity on the Identity Platform, separate from any person |
| One application per call | Each tool call names one application, and the status rules limit what a call can do to it. The model chooses the application, an accepted risk ([ADR 0020](../../decisions/0020-lending-mcp-server.md)) |
| Least access | The Document agent cannot read transactions. The Credit agent cannot contact the owner. Neither can approve, decline or pay |
| Consent | The MCP server checks the owner's consent before handing over accounting or transaction data |
| Numbers from the calculator | Every figure in the recommendation comes from the credit calculator, with its inputs shown |
| People decide | The API gateway accepts approve and decline only from a logged-in person, never from an agent |
| Approval limit | The loan system checks the amount is within the credit officer's approval limit (see the actors in [Use cases](../requirements/use-cases.md)) |
| AI guardrails | The Agent Platform applies safety limits to every AI model call |
| Traces | The Agent Platform records every step, prompt, tool call and timing per application |
| Kill switch | One click stops an agent; its next request is refused and work continues by hand |
