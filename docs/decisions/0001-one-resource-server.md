---
title: "0001: One identity resource server for every hop"
description: All tokens target the single resource server urn:apex so scopes survive token exchange.
status: accepted
date: 2026-11-20
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# 0001: One identity resource server for every hop

## Context and problem

The assistant first used four resource servers, one per service
(`urn:apex:portal`, `urn:apex:agent`, `urn:apex:mcp`, `urn:apex:bank`). On
ThunderID that cannot work. A token request names one resource, and scopes not
owned by that resource are dropped. Token exchange then only grants scopes that
are both in the subject token and owned by the target resource. Across a change
of resource, nothing satisfies both, so every hop after sign-in received only
OIDC scopes and failed authorisation further down the chain.

## Options considered

1. Keep four resource servers and find a cross-audience exchange.
2. One resource server, `urn:apex`, holding every scope.

## Decision

Option 2. Every token's audience is `urn:apex`, and scopes are namespaced by
service: `apex:agent:*`, `apex:mcp:*`, `apex:bank:*`, `apex:portal:*`.

## Consequences

- **Good:** exchanges keep the scopes each hop needs.
- **Bad:** the sign-in token must carry every scope any later hop needs, because
  an exchange can only narrow. The agent's requested scopes include bank scopes
  it never uses itself, so the MCP server can narrow from them.
- **Bad:** audience no longer distinguishes services; scopes do. Resource
  handles must be unique across the whole resource server.
