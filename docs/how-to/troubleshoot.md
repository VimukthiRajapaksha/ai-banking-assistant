---
title: Troubleshoot
description: Symptoms seen while running and deploying the assistant, with their causes and fixes.
audience: [developers, operators, agents]
last_reviewed: 2026-12-02
---

# Troubleshoot

Find the symptom, then apply the fix. Entries are grouped by where the symptom
appears. Each one was observed on a real deployment.

## Chat and agent

### The reply names payees or balances that don't exist

**Symptom:** the reply contains text such as `<get_payees>` followed by data
that isn't in the bank.

**Cause:** the agent couldn't reach the MCP server, so the model ran without
tools and wrote a tool call as text.

**Fix:** the agent now fails the turn instead and replies that it can't reach
the banking service. If you see that message, check `AGENT_MCP__SERVER_URL` and
the MCP route. Each hop must forward the customer's token.

### "I can't reach the banking service right now"

**Cause:** the agent couldn't list the MCP server's tools on the session's
first turn.

**Fix:** check, in order:

1. `AGENT_MCP__SERVER_URL` points at the MCP proxy, without `/mcp` (the agent
   appends it).
2. The proxy's upstream URL ends in `/mcp`. The proxy doesn't append it, and
   without it every call gets `404` after authorization.
3. The gateway route in front of the MCP server has `forwardToken: true`.

### The chat request fails with 504 after about 15 seconds

In the browser this shows as "NetworkError when attempting to fetch resource":
the gateway's `504` carries no CORS headers.

**Cause:** the API gateway ends requests at about 15 seconds. A turn that
approves a consent and then reads several accounts takes longer.

**Fix:** use background turns. The portal sends `Prefer: respond-async` and
polls `GET /chat/turns/{turn_id}` (see [Chat API](../reference/chat-api.md#background-turns)).
If you still see this, check that:

1. The deployed portal includes the polling client (`apps/portal/src/api/chatClient.ts`).
2. The gateway route for the agent has the `GET /chat/turns/{turnId}` operation
   and its `OPTIONS`, and allows the `prefer` header in CORS.

### The chat request fails with 503 right after a deployment

**Cause:** the new agent instance isn't ready yet.

**Fix:** wait about two minutes and retry.

### A payment fails with "identity confirmation could not be started"

**Cause:** the identity Data Plane rejects the MCP server's flow secret
(`FES-1012`), so the passkey step-up can't start and no payment card is shown.

**Fix:** re-save `apex-mcp-client`'s flow secret on the Control Plane (the same
value is fine), capture a version, and apply `application/apex-mcp-client`.
Retrying the payment doesn't help.

### A payment says the customer has no passkey

**Cause:** the customer has no passkey that this device holds.

**Fix:** sign out; on the sign-in page choose **Sign in with a passkey**, enter
the username, then **Set up a passkey on this device**.

### The payment card says "Not confirmed with your device"

**Cause:** the customer dismissed the device prompt that **Allow** opened, or
it failed. This does not decline the payment.

**Fix:** press **Try again** on the same card, or **Don't allow** to cancel.

### The payment card says "Timed out" and a new card appears

**Cause:** the card was approved more than 105 seconds after it was shown. The
identity provider keeps a passkey challenge for 120 seconds, so the MCP server
issued the same payment on a fresh card instead of submitting a stale
signature.

**Fix:** approve the new card. The chosen account is kept.

### "Passkey authentication failed. Please try again." on the sign-in page

**Cause:** the account has a passkey, but not on this device.

**Fix:** choose **Set up a passkey on this device** on the same screen.

## MCP server and gateways

### The MCP server answers 401 "Authentication required" through the gateway

**Cause:** the gateway's `jwt-auth` policy removes the `Authorization` header
after validating it.

**Fix:** set `forwardToken: true` and `forwardedTokenHeader: Authorization` on
the policy, and redeploy the API.

### Agent Manager refuses the MCP proxy's upstream: "url host could not be resolved"

**Cause:** Agent Manager checks the upstream from its own network, where
cluster-internal `svc.cluster.local` names don't resolve.

**Fix:** use the API gateway's public route to the MCP server as the
upstream.

### The MCP proxy answers 403 "insufficient permissions"

**Cause:** the token lacks the tool's MCP scope, so `mcp-authz` refuses it.
This is expected for a customer outside the **Apex Bank AI Assistant Users**
group.

**Fix:** add the customer to the group, or check the scope in the tool's
`mcp-authz` rule.

### The browser shows a CORS error on the bank API or the chat

**Cause:** the API lacks a `cors` policy for the portal's origin, or lacks an
`OPTIONS` operation for the path, so the preflight gets `404`.

**Fix:** add both and redeploy. A `504` also shows up in the browser as a CORS
error, because the gateway's timeout response carries no CORS headers.

## Identity

### Sign-in fails with "Invalid well-known response"

**Cause:** the identity server sends no CORS headers for the portal's origin.
Saving the CORS list only updates the Control Plane.

**Fix:** capture a configuration version and apply the `server_config/cors`
key.

### Applying identity changes fails with 502 GTW-5001

**Cause:** applying many changes at once runs past the Data Plane's request
timeout.

**Fix:** apply one change key per call.

### An identity import reports USR-1028 "Credential update not allowed"

**Cause:** the import can't change an existing user's password.

**Fix:** none needed; the rest of the bundle imports. Change the password in
the console if you must.

### An identity import fails with IMP-1002

**Cause:** a scope's `parent:` is ambiguous because the bank and the MCP server
share handles.

**Fix:** write `parent:` as the full path, for example `"apex:bank:accounts"`.

## Deployment

### Console API calls return 500 from several Agent Manager endpoints at once

**Cause:** the console session has expired. Some Agent Manager endpoints report
that as `500` instead of `401`.

**Fix:** sign in to the console again and retry.

### The agent loses its environment variables after a redeploy

**Cause:** a redeploy that sets endpoint security replaces the environment.

**Fix:** set the environment again in one update, with every non-managed
variable and the secrets.

### The bank portal's React preset build fails the security scan

**Cause:** the preset's nginx base image has critical vulnerabilities.

**Fix:** use the Docker preset with `apps/portal/Dockerfile`.

### A web app build fails with "Dockerfile path './Dockerfile' does not exist"

**Cause:** the web app component lost its Docker build settings
(`spec.workflow.parameters.docker`), so the builder looks for a Dockerfile at
the repository root. Renaming a web app through the Integration console's
component update does this. The Web App Hosting API cannot edit build settings.

**Fix:** on the platform API, read the component, set
`spec.workflow.parameters.docker` to `{"context": "<app path>", "filePath":
"<app path>/Dockerfile"}` (paths from the repository root, for example
`apps/portal`), write it back, and build again. Set display names when you
create a web app rather than renaming it later.

### A web app config of type Secret fails with 403

**Cause:** the plan doesn't allow web-app secrets.

**Fix:** store the values as a plain config for now, and restrict who can view
the project.

### Creating a service fails with 402 "Quota limit reached"

**Cause:** the component was created from a console whose plan allows no
services.

**Fix:** create it from the Integration Platform console.

## Related

- [Verify a deployment](verify-deployment.md)
- [Known issues](../known-issues.md)
