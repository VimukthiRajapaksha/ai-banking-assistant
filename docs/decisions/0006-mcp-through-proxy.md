---
title: "0006: The agent reaches the MCP server through an MCP proxy"
description: An MCP-aware proxy checks the customer token and per-tool scopes before the MCP server.
status: accepted
date: 2026-11-20
audience: [developers, agents]
last_reviewed: 2026-11-20
---

# 0006: The agent reaches the MCP server through an MCP proxy

## Context and problem

A plain HTTP gateway in front of the MCP server can check a token's audience, but
not which tool is being called. Scope checks per tool then exist only inside the
MCP server.

## Options considered

1. A plain REST route on the API gateway.
2. An MCP proxy that understands MCP and checks scopes per tool.

## Decision

Option 2, on WSO2 Cloud: an Agent Manager MCP proxy validates the customer token
(`mcp-auth`, forwarding the token to the server) and requires a scope per tool
(`mcp-authz`). The proxy's upstream is the REST route, because the proxy must
resolve its upstream from outside the cluster.

## Consequences

- **Good:** a tool call without its scope is refused before the MCP server;
  per-tool rate limits and allow-lists can be added without code.
- **Bad:** one more hop and one more place to keep per-tool scopes in step with
  the server's catalogue.
