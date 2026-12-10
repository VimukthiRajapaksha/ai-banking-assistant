---
title: "0014: The SME lending demo lives in this repository and reuses the shared platform"
description: The lending demo is added beside the retail assistant, reusing its identity setup, consent screen, bank backend and deployment patterns.
status: accepted
date: 2026-12-10
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# 0014: The SME lending demo lives in this repository and reuses the shared platform

## Context and problem

The lending demo can live in this repository or in a new one. The retail assistant already has the identity bundle, the consent portal, the bank backend and the deployment guide the lending demo needs. The demo also has to show that one control layer serves several agents.

## Options considered

1. A new repository for the lending demo
2. New folders in this repository, leaving the retail assistant where it is

## Decision

Add the lending demo to this repository. Documentation goes in `docs/sme-lending/`; code folders are added beside the existing ones. Nothing existing is moved, because the retail assistant is deployed from its current paths.

## Consequences

- **Good:** The reuse of identity, consent and the bank backend is visible, and nothing breaks.
- **Bad:** The repository now holds two demos, so its name and index understate it. Shared code, such as agent identity and tracing, is copied at first and should move to a shared package later.
