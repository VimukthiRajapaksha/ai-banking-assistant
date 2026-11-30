---
title: "0012: Passkeys are set up and used on the identity provider's sign-in page"
description: Customers sign in with a password or a passkey and set up passkeys on ThunderID's hosted sign-in page; the same passkey confirms payments, through a relying party ID shared by the sign-in page and the portal.
status: accepted
date: 2026-11-30
audience: [developers, agents]
last_reviewed: 2026-11-30
---

# 0012: Passkeys are set up and used on the identity provider's sign-in page

## Context and problem

Passkeys confirmed payments only. Customers set one up from the portal's
Settings, through a relay on the agent (`/security/passkey/*`) that held a
ThunderID flow secret for an enrolment app, `apex-security-client`. Three things
were wrong with that:

- Account security was the AI agent's job, and the agent held a credential that
  could start an authentication ceremony for any customer. The agent is the
  component most exposed to prompt injection.
- Customers could not sign in with the passkey, only confirm payments with it.
- Each passkey was bound to the portal's own host, a generated cloud URL that
  changes if the web app is ever recreated.

The obstacle to signing in with a passkey was the relying party ID. A passkey
works only on pages whose host is its relying party ID or a subdomain of it.
Sign-in happens on ThunderID's page (`zh2p3wn6kb-iam.gateway.dp.dev.cloud.wso2.com`
on WSO2 Cloud), the step-up on the portal's
(`web-apex-bank-web-…gateway.dp.dev.cloud.wso2.com`). The standard answer, both
under one custom domain, is not available: neither Web App Hosting nor the
identity platform supports custom domains yet.

## Options considered

1. Keep enrolment on the agent and passkeys for payments only.
2. Move enrolment to a portal back end (BFF) and keep the portal-host relying
   party ID. Sign-in stays password-only.
3. Set up and use passkeys on ThunderID's sign-in page, with a relying party ID
   both pages share.

## Decision

Option 3.

- The sign-in flow (`apex-login`) follows ThunderID's "Basic + Passkey"
  template: password, or a passkey; with no passkey yet, the password and then a
  new passkey. A second action on the passkey screen, "Set up a passkey on this
  device", covers a new device: when the account has a passkey the device does
  not hold, the browser's ceremony fails inside the sign-in page and the flow is
  never told, so only an explicit choice can lead to setting one up.
- The relying party ID is `gateway.dp.dev.cloud.wso2.com`, a parent of both
  hosts. It is not a public suffix, so browsers accept it. ThunderID accepts a
  signed response only from the app's `passkeyAllowedOrigins`: the sign-in
  page's origin for `apex-portal-client` and `apex-consent-portal-client`, and
  the portal's for `apex-mcp-client`.
- The payment step-up (`apex-payment-stepup`) is passkey only. Its password
  fallback is gone, so a completed step-up means a passkey was used.
- The agent's relay, `apex-security-client` and its enrolment flow are removed.

Every step was tested on WSO2 Cloud before the switch, on throwaway copies:
both sign-in paths, setup on the sign-in page, passkey-only sign-in, the
new-device path, and the in-chat step-up completing with a passkey created on
the sign-in page. A response signed on an origin the app does not allow did not
complete.

## Consequences

- **Good:** one passkey signs the customer in and confirms payments. No
  component of ours holds a credential for enrolment.
- **Good:** the relying party ID does not change if the portal is recreated.
- **Bad:** the relying party ID is shared with every other tenant's host under
  `gateway.dp.dev.cloud.wso2.com`. Their pages can raise a prompt for our
  customers' passkeys, though ThunderID rejects what they get back. This is a
  dev-only compromise: once WSO2 Cloud supports custom domains, the relying
  party ID moves to our own domain and customers set up their passkeys again.
- **Bad:** running the services locally against the cloud identity provider,
  the local portal (`localhost`) shares no parent with the sign-in page, so no
  passkey can be set up for the in-chat step-up. Payments are tested on the
  deployed portal.
- **Bad:** ThunderID's tokens still do not say which method was used (no
  `amr`), so neither the portal nor the bank can tell a passkey sign-in from a
  password one.
