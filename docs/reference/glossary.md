---
title: Glossary
description: Terms used in the Apex Banking AI Assistant documentation.
audience: [developers, operators, agents]
last_reviewed: 2026-12-02
---

# Glossary

| Term | Meaning |
|---|---|
| `act` claim | A JWT claim naming the party acting for the subject. Nested `act` claims record a chain of actors ([RFC 8693](https://www.rfc-editor.org/rfc/rfc8693#section-4.1)). |
| Actor token | A token that identifies the caller in a token exchange; its subject becomes the `act` of the new token. |
| Agent Manager (AMP) | WSO2's platform for hosting, governing and observing AI agents. |
| Approval prompt | A form the MCP server asks the customer to answer: a consent, or a payment card approved with a passkey. |
| Consent | The customer's recorded agreement that the assistant may read certain data or make one payment. |
| Consent element | One kind of data a consent covers, such as balances or transactions. |
| Consent purpose | A named group of elements with a type and validity, such as "Account information". |
| Control Plane | Where the identity platform's configuration is managed. Changes take effect only when applied to the Data Plane. |
| Data Plane | The identity server that signs customers in and issues tokens at run time. |
| Delegation chain | The sequence of tokens from the customer to the bank, each naming who acted. |
| Elicitation | An MCP request for input from the user, used here for approval prompts. |
| Flow secret | A server-side credential an application presents to start an authentication flow directly, such as the payment step-up. |
| Guardrail | A policy at the LLM gateway that inspects or changes model traffic, such as PII masking. |
| MCP | Model Context Protocol: how the agent discovers and calls tools on the MCP server. |
| MCP proxy | A gateway in front of the MCP server that checks the token and the scope each tool needs. |
| Monitor | A scheduled or one-off job that scores agent traces with evaluators. |
| Multi-round-trip request | An MCP tool call that returns "input required" and is called again with the answer; used for approvals. |
| Passkey | A phishing-resistant credential (WebAuthn) bound to one relying party ID. |
| Plan line | The first line of the model's reply, naming the tools the turn needs; removed before the customer sees it. |
| Relying party ID | The host a passkey is bound to. It must match the page where the passkey is used. |
| Resource server | The API a token is issued for. The assistant uses one: `urn:apex`. |
| Step-up | A fresh authentication for a sensitive action, here a passkey that approves a payment after the customer has seen it. |
| Token exchange | Trading one token for another with a different audience, scopes or actor ([RFC 8693](https://www.rfc-editor.org/rfc/rfc8693)). |
