---
title: "0015: The loan system and credit calculator are mocks in the bank backend"
description: Banks already own a loan system and a credit engine, so the demo adds both as endpoints of the existing bank backend instead of building a case service or credit engine.
status: accepted
date: 2026-12-10
audience: [developers, agents]
last_reviewed: 2026-12-10
---

# 0015: The loan system and credit calculator are mocks in the bank backend

## Context and problem

A first design built a Case Service (application state, authority checks, release) and a Credit Engine (every number, rating and reason). Banks already have both, so building them adds no value to the demo.

## Options considered

1. Build a Case Service and a Credit Engine
2. Add a loan-application endpoint with status events, and a credit calculator endpoint, to `backends/bank-backend`

## Decision

Extend the bank backend. The loan system stores each application, its papers and its status, and announces status changes. The credit calculator is a few fixed formulas: repayment, affordability, risk grade bands, a rate table and reason codes. Every number in a recommendation comes from the calculator, never from the AI.

## Consequences

- **Good:** Little to build; any amount or term gets an answer, so live what-if questions work; the architecture slide shows both as the bank's existing systems.
- **Bad:** The bank backend keeps data in memory, so applications reset on restart. Whether to add a file or SQLite store is open (overview question Q3).
