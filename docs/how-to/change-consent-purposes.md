---
title: Change consent purposes
description: Add or change the consent elements and purposes the assistant asks customers to approve, and point the MCP server at them.
audience: [developers, operators, agents]
last_reviewed: 2026-11-20
---

# Change consent purposes

The assistant asks for consent in terms of **elements** (one permission each,
such as `ReadBalances`) grouped into **purposes** (what the customer approves,
such as *Account information*). They live in the Asgardeo Consent Management
API v2. `platform/consent/asgardeo/seed.sh` creates them, and the MCP server
refers to each purpose by its ID.

For the model itself, see [Consent model](../reference/consent-model.md) and
[Consent](../explanation/consent.md).

## Before you begin

- `platform/consent/asgardeo/.env`, created from `.env.example`, with a
  machine-to-machine application authorized for element and purpose view and
  create.
- `curl` and `jq`.

## Constraints

Plan the change around these, all observed on the live API:

- Elements and purposes can't be deleted once a consent references them
  (`409`). A mistaken element is permanent.
- The seed script looks elements and purposes up by **name** and reuses what
  exists. Changing an existing purpose's definition in the script has no
  effect on a purpose that already exists.
- The MCP server caches each purpose's element IDs. A purpose's elements are
  treated as fixed for its ID.

So you change a purpose by creating a new one under a new name, not by editing
the old one.

## Add an element to a purpose

1. In `seed.sh`, add the element with the `element` function: name, display
   name, description and category (`account`, `transaction` or `payment`).
2. Give the purpose a new name, for example `account_information_access_v2`,
   bump its `version`, and add the element to its `elements` list. Mark it
   `mandatory: false` unless every tool in the purpose needs it.
3. Run `./seed.sh`. It prints the new purpose ID.
4. Set the MCP server's `MCP_CONSENT__ACCOUNT_ACCESS_PURPOSE_ID` (or
   `MCP_CONSENT__PAYMENT_PURPOSE_ID`) to the new ID, and restart or redeploy
   it.
5. In `mcp-servers/banking/src/ai_banking_mcp_server/tools/catalog.py`, add the
   element name to the `permissions` of every tool that needs it.

Existing consents keep pointing at the old purpose. When a customer next needs
the new element, the MCP server asks for a new consent under the new purpose.

## Change how a purpose is shown

The consent portal reads each purpose's `properties` (`displayName`,
`recurring`, `singleUse`, `maxValiditySeconds`) and chooses its layout from the
purpose `type` (`AccountInformation` or `PaymentInitiation`). To change them,
create a new purpose as above. The portal needs no change for a new purpose of
an existing type.

## Change how long a consent lasts

The MCP server sets each consent's expiry from `MCP_CONSENT__VALIDITY_SECONDS`
(account information) and `MCP_CONSENT__PAYMENT_VALIDITY_SECONDS` (payments).
Change those settings; the purposes don't need to change.

## Verify

1. Revoke the demo customer's active consents in the consent portal.
2. Ask the assistant a question that needs the new element. Confirm the consent
   form lists it.
3. Approve the form. Confirm the consent portal shows the consent under the new
   purpose, with the new element.

## Related

- [Add an MCP tool](add-an-mcp-tool.md)
- [Configuration](../reference/configuration.md)
