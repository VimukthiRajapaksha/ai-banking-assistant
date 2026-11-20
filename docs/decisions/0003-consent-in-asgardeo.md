---
title: "0003: Store consents in Asgardeo Consent Management"
description: Consents are stored in a dedicated consent service instead of an authorisation engine inside the solution.
status: accepted
date: 2026-11-20
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# 0003: Store consents in Asgardeo Consent Management

## Context and problem

Consents were stored in OpenFGC, an authorisation service run as part of the
solution. That meant one more service to host and secure, and no customer-facing
view of consents.

## Options considered

1. Keep OpenFGC.
2. Asgardeo Consent Management v2 (or WSO2 Identity Server), using its consent
   API: elements, purposes, consents with authorisation states.

## Decision

Option 2. The MCP server creates, approves, reads and revokes consents through
the consent API with its own client credentials. The consent portal reads and
revokes them for the customer.

## Consequences

- **Good:** one less service to run; a standard consent model with states,
  expiry and revocation; customers can see and withdraw consents.
- **Bad:** a new consent for the same subject, service and purpose revokes the
  previous one when it is created. Widening a consent therefore briefly leaves
  the customer with a pending consent and no active one.
- **Bad:** consent elements cannot be added to an existing consent; widening
  creates a new consent.
