---
title: "0017: Two agents, each with only the access its job needs"
description: A Document agent reads and checks the papers, and a Credit agent does the analyst's investigation. Each reaches data only through the lending MCP server, with a pass for one application.
status: accepted
date: 2026-12-10
audience: [developers, agents]
last_reviewed: 2026-12-11
---

# 0017: Two agents, each with only the access its job needs

## Context and problem

One agent could read the papers and analyse the loan. The two jobs run at different times and need different data.

## Options considered

1. One agent with two kinds of task
2. Two agents with separate identities and tools

## Decision

Use two agents. The Document agent reads the papers and never sees transactions. The Credit agent works from the extracted figures and the transactions and never contacts the owner. Neither can approve, decline or pay. Both are background agents deployed on the Agent Platform. Their tools are defined only by the lending MCP server, as in [0005](0005-tools-defined-by-mcp-server.md), and follow the conventions in [0011](0011-tool-design-conventions.md). How the one-application pass is issued is open (overview question Q7).

## Consequences

- **Good:** Least access is easy to show, and the same control layer serves both agents.
- **Bad:** Two agents to build, deploy and monitor. If time is short, one agent with two task types works, with the pass deciding which tools each task may use. [ADR 0020](0020-lending-mcp-server.md) amends the pass: the tools take the application id as an argument.
