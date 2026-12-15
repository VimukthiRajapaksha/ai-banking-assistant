---
title: "0024: One web app with two role-routed areas, built to be safe in a browser"
description: The lending web app serves business owners and credit officers from one app, chosen by the token's scopes, with a plain-text rule for agent text, a content security policy, and a development-only fake sign-in.
status: accepted
date: 2026-12-15
audience: [developers, agents]
last_reviewed: 2026-12-15
---

# 0024: One web app with two role-routed areas, built to be safe in a browser

## Context

The SME demo needs screens for a business owner (apply, follow progress, add papers, accept an offer) and a credit
officer (queue, review, decide). [ADR 0023](0023-loan-api-ownership-and-roles.md) fixed what the loan API enforces. The
app is the part a person types into, and it shows text written by agents and taken from applicants' papers.

## Decision

- **One app, `apps/lending-portal`, two areas.** The two audiences share the sign-in, the API client, the status words
  and the look. The area is chosen from the token's scopes (any `own:` scope owner, otherwise `staff:read` officer, neither a
  "no access" page: the same precedence as the backend). This is navigation only: the loan API refuses what a token may not do.
- **It talks only to the loan API** with the signed-in person's own token. It never calls an agent or the MCP server.
- **Text from agents and papers is plain text.** Summaries, evidence, notes, file names and business names are rendered
  by React's escaping only: no markdown, no HTML, no auto-links. A test fails if the source ever sets inner HTML.
- **Papers are downloads, not inline views.** The app fetches a paper with the token and saves it as a PDF Blob whose type
  it sets itself, never the response header's. The server sends a content security policy (own scripts only, no inline
  script or eval, requests only to itself, the identity server and the bank API) and `nosniff`; it is tested in a
  browser, because the policy has to allow the app's own styles and embedded fonts.
- **What an owner is told is fixed wording.** "What to fix" comes from the required papers and their status; the Document
  agent's free-text notes are shown to officers only. Owners never see why an application is under review.
- **A submit is never retried automatically.** A timeout can still mean the application was saved, so the owner is
  told to check their list.
- **Development has a fake sign-in.** With `VITE_DEV_FAKE_AUTH=true`, only under `npm run dev`, the app offers demo people
  and sends an unsigned token to the local backend, which reads claims without verifying them, so the real ownership
  rules run locally. It is read from the build-time environment only, and `npm run build` fails if its code is in `dist/`.
  A small gateway stand-in (`dev/gateway-shim.mjs`) starts the agents locally the way the gateway's interceptor does.

## Consequences

- **Good:** one codebase to keep right; the same loan API rules whatever the screen shows; hostile text cannot become markup.
- **Bad, accepted:** an officer's edit is hidden (not lost) after a send-back, because the Credit agent's new summary
  replaces the one it was written for. "Both versions are kept" holds for the agent's text and the officer's edit, not
  across a re-run.
- **Bad, accepted:** the sign-in uses the project's default flow, theme and layout until a password-only flow of the
  project's own is derived (it needs a live identity session).
- **Bad, accepted:** papers are PDFs only until the Document agent can read images.
- **Bad, open:** the third Credit run for one application in an hour is refused (its run limit), so a third send-back in
  an hour does nothing; the app says so after a while.
