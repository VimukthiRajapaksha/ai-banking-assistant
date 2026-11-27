---
title: Example exchanges
description: Real HTTP requests and responses behind one question to the assistant, from the chat request to the answer.
audience: [developers, agents]
last_reviewed: 2026-11-27
---

# Example exchanges

The HTTP traffic behind one question, **"How much did I spend on Netflix this
month?"**, asked by the demo customer `alex.morgan` with no consent on record.
[How a question flows](../explanation/request-flow.md) explains the sequence;
this page shows what is on the wire at each step.

Captured on 2026-11-26 from commit `189ed3e`, with the agent and MCP server
running locally (see [Run locally](../how-to/run-locally.md)) against the cloud
identity provider, LLM gateway, consent service and bank gateway, with the MCP
server in read-only mode. The values are real except for these substitutions:

| Shown as | Is |
|---|---|
| `<identity-host>`, `<llm-gateway>`, `<bank-gateway>`, `<portal-host>` | The deployment's hosts |
| `<tenant>`, `<consent-client-id>`, `<account-access-purpose-id>`, `<element-id-...>`, `<consent-id>`, `<customer-id>`, `<ou-id>`, `<uuid>` | Deployment-specific identifiers |
| `<JWT-n>` | A token. Its decoded claims are shown where it is issued |
| `<redacted>` | A secret: client secret, API key, password, code or verifier |
| `v1.<sealed by the MCP server>` | An MCP `requestState`, sealed and opaque to the client |

Headers that only describe the client library (`User-Agent`, `Accept-Encoding`,
`Content-Length` and similar) are left out. Long bodies are trimmed where marked
with `...` or `<...>`. These are examples: field values change with every run,
and shapes change with the code. The contracts are
[Chat API](chat-api.md) and [MCP tools](mcp-tools.md).

## Before the question

Signing in is OAuth 2.0 authorization code with PKCE against the identity
provider. The portal ends up with the customer's access token, `JWT-1`:

```json
{
  "iss": "https://<identity-host>",
  "sub": "<customer-id>",
  "aud": "urn:apex",
  "client_id": "apex-portal-client",
  "scope": "openid profile email apex:agent:chat:read apex:agent:chat:write apex:bank:accounts:read apex:bank:accounts:balances:read apex:bank:accounts:transactions:read apex:bank:payees:read apex:bank:payments:write apex:mcp:accounts:read apex:mcp:transactions:read apex:mcp:payees:read apex:mcp:payments:write",
  "grant_type": "authorization_code",
  "exp": 1795703536,
  "iat": 1795699936
}
```

## Turn 1: the question

### 1. The portal sends the question

`Prefer: respond-async` asks the agent to run the turn in the background. See
[ADR 0009](../decisions/0009-background-chat-turns.md).

```http
POST /chat HTTP/1.1
Host: localhost:18020
Accept: */*
Authorization: Bearer <JWT-1>
Content-Type: application/json
Prefer: respond-async
Origin: http://localhost:5173
baggage: session.id=<uuid>

{
  "message": "How much did I spend on Netflix this month?"
}
```

```http
HTTP/1.1 202
location: /chat/turns/N8ojL1ocULZaayKu3FlIjA
preference-applied: respond-async
content-type: application/json

{
  "session_id": "v3jrvtKHEKwV9WItJOOjCw",
  "reply": "",
  "status": "running",
  "elicitation": null,
  "turn_id": "N8ojL1ocULZaayKu3FlIjA",
  "progress": []
}
```

### 2. The agent gets a token to act for the customer

First its own token, `JWT-3`, with `client_credentials`:

```json
{
  "iss": "https://<identity-host>",
  "sub": "apex-banking-agent",
  "aud": "urn:apex",
  "client_id": "apex-banking-agent",
  "scope": "apex:mcp:accounts:read apex:mcp:transactions:read apex:mcp:payees:read apex:mcp:payments:write",
  "grant_type": "client_credentials",
  "exp": 1795703537,
  "iat": 1795699937
}
```

Then an RFC 8693 exchange of the customer's token with its own as the actor.
The form body is shown decoded, one parameter per line:

```http
POST /oauth2/token HTTP/1.1
Host: <identity-host>
Accept: application/json
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <redacted>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<JWT-1>&
subject_token_type=urn:ietf:params:oauth:token-type:jwt&
actor_token=<JWT-3>&
actor_token_type=urn:ietf:params:oauth:token-type:jwt&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=urn:apex&
scope=openid apex:mcp:accounts:read apex:mcp:transactions:read apex:mcp:payees:read apex:mcp:payments:write apex:bank:accounts:read apex:bank:accounts:balances:read apex:bank:accounts:transactions:read apex:bank:payees:read apex:bank:payments:write
```

```http
HTTP/1.1 200
content-type: application/json

{
  "access_token": "<JWT-4>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "openid apex:mcp:accounts:read apex:mcp:transactions:read apex:mcp:payees:read apex:mcp:payments:write apex:bank:accounts:read apex:bank:accounts:balances:read apex:bank:accounts:transactions:read apex:bank:payees:read apex:bank:payments:write",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token"
}
```

The issued token, `JWT-4`:

```json
{
  "iss": "https://<identity-host>",
  "sub": "<customer-id>",
  "aud": "urn:apex",
  "client_id": "apex-banking-agent",
  "act": {
    "iss": "https://<identity-host>",
    "sub": "apex-banking-agent"
  },
  "scope": "openid apex:mcp:accounts:read apex:mcp:transactions:read apex:mcp:payees:read apex:mcp:payments:write apex:bank:accounts:read apex:bank:accounts:balances:read apex:bank:accounts:transactions:read apex:bank:payees:read apex:bank:payments:write",
  "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
  "exp": 1795703538,
  "iat": 1795699938
}
```

### 3. The agent lists the MCP server's tools

After `server/discover`, on a Streamable HTTP connection to `/mcp`. Every MCP
request carries the token from step 2. Only `get_transactions` is shown in full;
`make_payment` is absent because the server runs read-only.

```http
POST /mcp HTTP/1.1
Host: localhost:18010
Authorization: Bearer <JWT-4>
accept: application/json, text/event-stream
content-type: application/json
mcp-protocol-version: 2026-07-28
mcp-method: tools/list
traceparent: 00-e7f6ade9de03a3d715d6f282f86876ca-95117db7e3e549d6-00
baggage: session.id=<uuid>

{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {
        "name": "mcp",
        "version": "0.1.0"
      },
      "io.modelcontextprotocol/clientCapabilities": {},
      "traceparent": "00-e7f6ade9de03a3d715d6f282f86876ca-d42d1cbd87fc6e07-00",
      "baggage": "session.id=<uuid>"
    }
  }
}
```

```http
HTTP/1.1 200
content-type: application/json

{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "cacheScope": "private",
    "resultType": "complete",
    "tools": [
      {
        "annotations": {
          "idempotentHint": true,
          "openWorldHint": true,
          "readOnlyHint": true
        },
        "description": "List the customer's transactions, newest first, for one account or for all of them.\n\n        Use it for questions about spending, income, payments made or\n        received, and recent activity. Pass `account_id` to read one account;\n        omit it to read every account at once, which takes one call where one\n        call per account would take several. There is no filtering by date,\n        merchant, category or amount: page through the results with `limit`\n        and `offset` and filter them yourself.\n\n        Returns `transactions`, newest first, each with `date` (YYYY-MM-DD),\n        `account` (the account's name), `description` (the merchant or\n        counterparty), `category`, `amount` (negative for money out, positive\n        for money in) and `currency`; `total`, the number of transactions\n        that match in all; and `nextOffset`, the `offset` for the next page,\n        or null when there are no more.\n\n        Read-only and safe to repeat. Transaction history is a separate\n        permission from balances, so the customer may first be asked to\n        approve access; that happens outside this conversation.\n        ",
        "inputSchema": {
          "type": "object",
          "properties": {
            "account_id": {
              "anyOf": [
                {
                  "type": "string"
                },
                {
                  "type": "null"
                }
              ],
              "default": null,
              "description": "The `id` of one account, exactly as returned by get_accounts, for example \"acc-sav-8842\". An account's name or type is not accepted. Omit it to read every account's transactions together.",
              "title": "Account Id"
            },
            "limit": {
              "default": 10,
              "description": "How many transactions to return, from 1 to 100. Defaults to 10.",
              "maximum": 100,
              "minimum": 1,
              "title": "Limit",
              "type": "integer"
            },
            "offset": {
              "default": 0,
              "description": "How many of the newest transactions to skip, for the next page. Defaults to 0.",
              "minimum": 0,
              "title": "Offset",
              "type": "integer"
            }
          },
          "title": "get_transactionsArguments",
          "additionalProperties": false
        },
        "name": "get_transactions",
        "outputSchema": {
          "$defs": {
            "Transaction": {
              "additionalProperties": false,
              "properties": {
                "date": {
                  "description": "YYYY-MM-DD.",
                  "title": "Date",
                  "type": "string"
                },
                "account": {
                  "description": "The name of the account the transaction is on.",
                  "title": "Account",
                  "type": "string"
                },
                "description": {
                  "description": "The merchant or counterparty.",
                  "title": "Description",
                  "type": "string"
                },
                "category": {
                  "title": "Category",
                  "type": "string"
                },
                "amount": {
                  "description": "Negative for money out, positive for money in.",
                  "title": "Amount",
                  "type": "number"
                },
                "currency": {
                  "description": "ISO 4217 code.",
                  "title": "Currency",
                  "type": "string"
                }
              },
              "required": [
                "date",
                "account",
                "description",
                "category",
                "amount",
                "currency"
              ],
              "title": "Transaction",
              "type": "object"
            }
          },
          "additionalProperties": false,
          "properties": {
            "transactions": {
              "description": "Newest first.",
              "items": {
                "$ref": "#/$defs/Transaction"
              },
              "title": "Transactions",
              "type": "array"
            },
            "total": {
              "description": "How many transactions match in all, across every page.",
              "title": "Total",
              "type": "integer"
            },
            "nextOffset": {
              "anyOf": [
                {
                  "type": "integer"
                },
                {
                  "type": "null"
                }
              ],
              "description": "The `offset` that returns the next page, or null when this is the last page.",
              "title": "Nextoffset"
            }
          },
          "required": [
            "transactions",
            "total",
            "nextOffset"
          ],
          "title": "Transactions",
          "type": "object"
        },
        "title": "Get account transactions"
      },
      {
        "name": "get_accounts",
        "...": "see mcp-tools.json"
      },
      {
        "name": "get_payees",
        "...": "see mcp-tools.json"
      },
      {
        "name": "get_products",
        "...": "see mcp-tools.json"
      }
    ],
    "ttlMs": 0,
    "_meta": {
      "io.modelcontextprotocol/serverInfo": {
        "name": "AI banking MCP server",
        "version": ""
      }
    }
  }
}
```

### 4. First model call

The question and the tool definitions, exactly as the MCP server described
them. The model answers with its plan line and a tool call with no `account_id`,
which reads every account.

```http
POST /anthropic/v1/messages?beta=true HTTP/1.1
Host: <llm-gateway>
Accept: application/json
Content-Type: application/json
X-Api-Key: <redacted>
API-Key: <redacted>
anthropic-version: 2023-06-01

{
  "max_tokens": 4096,
  "messages": [
    {
      "role": "user",
      "content": [
        {
          "text": "How much did I spend on Netflix this month?",
          "type": "text"
        }
      ]
    }
  ],
  "model": "claude-haiku-4-5-20251001",
  "stream": false,
  "system": "<the agent's system prompt: chat_agent.py SYSTEM_PROMPT>",
  "tool_choice": {
    "type": "auto"
  },
  "tools": [
    {
      "name": "get_accounts",
      "...": "description and input_schema from tools/list"
    },
    {
      "name": "get_transactions",
      "...": "description and input_schema from tools/list"
    },
    {
      "name": "get_payees",
      "...": "description and input_schema from tools/list"
    },
    {
      "name": "get_products",
      "...": "description and input_schema from tools/list"
    }
  ]
}
```

```http
HTTP/1.1 200
content-type: application/json

{
  "model": "claude-haiku-4-5-20251001",
  "id": "msg_011ChRd8QZddpN5Sdbyj2aYv",
  "type": "message",
  "role": "assistant",
  "content": [
    {
      "type": "text",
      "text": "PLAN: get_transactions\n\nI'll look up your transactions to find Netflix spending this month."
    },
    {
      "type": "tool_use",
      "id": "toolu_0187DxT7X52sQpi6fDRGs44S",
      "name": "get_transactions",
      "input": {
        "limit": 100
      },
      "caller": {
        "type": "direct"
      }
    }
  ],
  "container": null,
  "stop_reason": "tool_use",
  "stop_sequence": null,
  "stop_details": null,
  "usage": {
    "input_tokens": 2711,
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 0,
    "cache_creation": {
      "ephemeral_5m_input_tokens": 0,
      "ephemeral_1h_input_tokens": 0
    },
    "output_tokens": 74,
    "service_tier": "standard",
    "inference_geo": "not_available",
    "speed": "standard"
  },
  "diagnostics": null
}
```

### 5. The agent calls `get_transactions`

The plan travels in `_meta.planned_tools`, so one consent can cover the whole
request. No consent exists yet, so the MCP server creates one (steps 6 and 7)
and answers with a form instead of data.

```http
POST /mcp HTTP/1.1
Host: localhost:18010
Authorization: Bearer <JWT-4>
accept: application/json, text/event-stream
content-type: application/json
mcp-protocol-version: 2026-07-28
mcp-method: tools/call
mcp-name: get_transactions
traceparent: 00-e7f6ade9de03a3d715d6f282f86876ca-7e0785c1878624c5-03
baggage: session.id=<uuid>,gen_ai.agent.name=agent,gen_ai.agent.call.id=<uuid>,gen_ai.conversation.id=<uuid>

{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "_meta": {
      "planned_tools": [
        "get_transactions"
      ],
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {
        "name": "mcp",
        "version": "0.1.0"
      },
      "io.modelcontextprotocol/clientCapabilities": {},
      "traceparent": "00-e7f6ade9de03a3d715d6f282f86876ca-0d74b9bae8a73d73-03",
      "baggage": "session.id=<uuid>,gen_ai.agent.name=agent,gen_ai.agent.call.id=<uuid>,gen_ai.conversation.id=<uuid>"
    },
    "name": "get_transactions",
    "arguments": {
      "limit": 100
    }
  }
}
```

```http
HTTP/1.1 200
content-type: application/json

{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "inputRequests": {
      "account_access_consent": {
        "method": "elicitation/create",
        "params": {
          "message": "Allow the assistant to view your accounts and transactions?",
          "mode": "form",
          "requestedSchema": {
            "properties": {
              "ReadAccountsDetail": {
                "type": "boolean",
                "title": "Your account names and types",
                "default": true
              },
              "ReadBalances": {
                "type": "boolean",
                "title": "Your current balances",
                "default": true
              },
              "ReadTransactionsDetail": {
                "type": "boolean",
                "title": "Your transaction history",
                "default": true
              },
              "grant_limits": {
                "type": "string",
                "title": "Expires in 1 hour · Withdraw anytime"
              }
            },
            "required": [],
            "type": "object"
          }
        }
      }
    },
    "requestState": "v1.<sealed by the MCP server>",
    "resultType": "input_required",
    "_meta": {
      "io.modelcontextprotocol/serverInfo": {
        "name": "AI banking MCP server",
        "version": ""
      }
    }
  }
}
```

### 6. The MCP server looks for an existing consent

With its own token for the consent service. There is none.

```http
GET /t/<tenant>/api/identity/consent-mgt/v2.0/consents?userId=<customer-id>&relation=SUBJECT&serviceId=apex-banking-agent&purposeId=<account-access-purpose-id>&state=ACTIVE HTTP/1.1
Host: api.asgardeo.io
Accept: application/json
Authorization: Bearer <JWT-5>
traceparent: 00-e7f6ade9de03a3d715d6f282f86876ca-5f67f28fd6a09b1a-03
baggage: session.id=<uuid>,gen_ai.agent.name=agent,gen_ai.agent.call.id=<uuid>,gen_ai.conversation.id=<uuid>
```

```http
HTTP/1.1 200
Content-Type: application/json

{
  "totalResults": 0,
  "links": [],
  "Consents": []
}
```

### 7. The MCP server creates a pending consent

For the three permissions the tool needs, expiring in one hour. The element ids
come from the purpose, which the server reads once and caches.

```http
POST /t/<tenant>/api/identity/consent-mgt/v2.0/consents HTTP/1.1
Host: api.asgardeo.io
Accept: application/json
Authorization: Bearer <JWT-5>
Content-Type: application/json
traceparent: 00-e7f6ade9de03a3d715d6f282f86876ca-9ba654fd7a22e613-03
baggage: session.id=<uuid>,gen_ai.agent.name=agent,gen_ai.agent.call.id=<uuid>,gen_ai.conversation.id=<uuid>

{
  "subjectId": "<customer-id>",
  "serviceId": "apex-banking-agent",
  "language": "en",
  "purposes": [
    {
      "id": "<account-access-purpose-id>",
      "elements": [
        {
          "id": "<element-id-ReadAccountsDetail>"
        },
        {
          "id": "<element-id-ReadBalances>"
        },
        {
          "id": "<element-id-ReadTransactionsDetail>"
        }
      ]
    }
  ],
  "expiryTime": 1795703548241,
  "authorizations": [
    {
      "userId": "<customer-id>",
      "type": "USER"
    }
  ],
  "properties": {
    "subject": "<customer-id>",
    "agentId": "apex-banking-agent",
    "agentName": "Apex Bank AI Assistant",
    "applicationId": "apex-portal-client",
    "applicationName": "Apex Bank"
  }
}
```

```http
HTTP/1.1 201
Content-Type: application/json
Location: https://api.asgardeo.io/t/<tenant>/api/server/consents/<consent-id>

{
  "id": "<consent-id>",
  "language": "en",
  "subjectId": "<customer-id>",
  "tenantDomain": "<tenant>"
}
```

### 8. The portal's poll returns the form

The turn ends as `awaiting_consent`. The portal renders the form; the customer
approves.

```http
GET /chat/turns/N8ojL1ocULZaayKu3FlIjA HTTP/1.1
Host: localhost:18020
Accept: */*
Authorization: Bearer <JWT-1>
Content-Type: application/json
Prefer: respond-async
Origin: http://localhost:5173
baggage: session.id=<uuid>
```

```http
HTTP/1.1 200
content-type: application/json

{
  "session_id": "v3jrvtKHEKwV9WItJOOjCw",
  "reply": "Allow the assistant to view your accounts and transactions?",
  "status": "awaiting_consent",
  "elicitation": {
    "key": "account_access_consent",
    "message": "Allow the assistant to view your accounts and transactions?",
    "consent_id": null,
    "schema": {
      "properties": {
        "ReadAccountsDetail": {
          "type": "boolean",
          "title": "Your account names and types",
          "default": true
        },
        "ReadBalances": {
          "type": "boolean",
          "title": "Your current balances",
          "default": true
        },
        "ReadTransactionsDetail": {
          "type": "boolean",
          "title": "Your transaction history",
          "default": true
        },
        "grant_limits": {
          "type": "string",
          "title": "Expires in 1 hour · Withdraw anytime"
        }
      },
      "required": [],
      "type": "object"
    }
  },
  "turn_id": "N8ojL1ocULZaayKu3FlIjA",
  "progress": [
    "Get account transactions"
  ]
}
```

## Turn 2: the approval

### 9. The portal sends the approval with the question

```http
POST /chat HTTP/1.1
Host: localhost:18020
Accept: */*
Authorization: Bearer <JWT-1>
Content-Type: application/json
Prefer: respond-async
Origin: http://localhost:5173
baggage: session.id=<uuid>

{
  "session_id": "v3jrvtKHEKwV9WItJOOjCw",
  "message": "How much did I spend on Netflix this month?",
  "elicitation_response": {
    "key": "account_access_consent",
    "action": "accept",
    "content": {
      "ReadAccountsDetail": true,
      "ReadBalances": true,
      "ReadTransactionsDetail": true
    }
  }
}
```

```http
HTTP/1.1 202
location: /chat/turns/H6OdgGcSG1rFsMFl6KLgZg
preference-applied: respond-async
content-type: application/json

{
  "session_id": "v3jrvtKHEKwV9WItJOOjCw",
  "reply": "",
  "status": "running",
  "elicitation": null,
  "turn_id": "H6OdgGcSG1rFsMFl6KLgZg",
  "progress": []
}
```

### 10. The agent replays the tool call with the answer

Same arguments, plus `inputResponses` and the sealed `requestState` from step 5.
The model is not asked again. The response arrives after steps 11 to 13.

```http
POST /mcp HTTP/1.1
Host: localhost:18010
Authorization: Bearer <JWT-4>
accept: application/json, text/event-stream
content-type: application/json
mcp-protocol-version: 2026-07-28
mcp-method: tools/call
mcp-name: get_transactions
traceparent: 00-f4f3c064b76d2e14e1eb64f122f71286-b232512ed860890d-03
baggage: session.id=<uuid>

{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "_meta": {
      "planned_tools": [
        "get_transactions"
      ],
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientInfo": {
        "name": "mcp",
        "version": "0.1.0"
      },
      "io.modelcontextprotocol/clientCapabilities": {},
      "traceparent": "00-f4f3c064b76d2e14e1eb64f122f71286-5d0e2e7569675e65-03",
      "baggage": "session.id=<uuid>"
    },
    "inputResponses": {
      "account_access_consent": {
        "action": "accept",
        "content": {
          "ReadAccountsDetail": true,
          "ReadBalances": true,
          "ReadTransactionsDetail": true
        }
      }
    },
    "requestState": "v1.<sealed by the MCP server>",
    "name": "get_transactions",
    "arguments": {
      "limit": 100
    }
  }
}
```

```http
HTTP/1.1 200
content-type: application/json

{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "<the same JSON as structuredContent, serialised>"
      }
    ],
    "isError": false,
    "resultType": "complete",
    "structuredContent": {
      "transactions": [
        {
          "date": "2026-11-25",
          "account": "Everyday Checking",
          "description": "Whole Foods Market",
          "category": "Groceries",
          "amount": -86.42,
          "currency": "USD"
        },
        {
          "date": "2026-11-24",
          "account": "Everyday Checking",
          "description": "Payroll Deposit",
          "category": "Income",
          "amount": 3200.0,
          "currency": "USD"
        },
        {
          "date": "2026-11-24",
          "account": "High-Yield Savings",
          "description": "Interest Payment",
          "category": "Interest",
          "amount": 41.22,
          "currency": "USD"
        },
        {
          "date": "2026-11-23",
          "account": "Everyday Checking",
          "description": "Shell Gas Station",
          "category": "Transport",
          "amount": -54.1,
          "currency": "USD"
        },
        {
          "date": "2026-11-22",
          "account": "Everyday Checking",
          "description": "Netflix",
          "category": "Subscription",
          "amount": -15.99,
          "currency": "USD"
        },
        "... 17 more"
      ],
      "total": 22,
      "nextOffset": null
    },
    "_meta": {
      "io.modelcontextprotocol/serverInfo": {
        "name": "AI banking MCP server",
        "version": ""
      }
    }
  }
}
```

### 11. The MCP server records the approval

After reading the pending consent and checking it belongs to this customer and
this agent, it approves it. The consent becomes `ACTIVE`.

```http
PATCH /t/<tenant>/api/identity/consent-mgt/v2.0/consents/<consent-id> HTTP/1.1
Host: api.asgardeo.io
Accept: application/json
Authorization: Bearer <JWT-5>
Content-Type: application/json
traceparent: 00-f4f3c064b76d2e14e1eb64f122f71286-1da966619b160d4e-03
baggage: session.id=<uuid>

{
  "authorizations": [
    {
      "userId": "<customer-id>",
      "state": "APPROVED"
    }
  ]
}
```

```http
HTTP/1.1 200
Content-Type: application/json

{
  "timestamp": 1795699949533,
  "id": "<consent-id>",
  "language": "en",
  "subjectId": "<customer-id>",
  "serviceId": "apex-banking-agent",
  "state": "ACTIVE",
  "expiryTime": 1795703548240,
  "purposes": [
    {
      "name": "account_information_access",
      "id": "<account-access-purpose-id>",
      "type": "AccountInformation",
      "versionId": "<purpose-version-id>",
      "version": "v1",
      "elements": [
        {
          "id": "<element-id-ReadAccountsDetail>",
          "name": "ReadAccountsDetail",
          "displayName": "Account details"
        },
        {
          "id": "<element-id-ReadBalances>",
          "name": "ReadBalances",
          "displayName": "Balances"
        },
        {
          "id": "<element-id-ReadTransactionsDetail>",
          "name": "ReadTransactionsDetail",
          "displayName": "Transaction history"
        }
      ],
      "properties": {
        "maxValiditySeconds": "3600",
        "displayName": "Account information",
        "recurring": "true"
      }
    }
  ],
  "authorizations": [
    {
      "userId": "<customer-id>",
      "state": "APPROVED",
      "updatedTime": 1795699952839
    }
  ],
  "properties": {
    "agentId": "apex-banking-agent",
    "subject": "<customer-id>",
    "agentName": "Apex Bank AI Assistant",
    "applicationId": "apex-portal-client",
    "applicationName": "Apex Bank"
  }
}
```

### 12. The MCP server gets the bank token

An exchange of the delegated token from step 2, narrowed to the two bank
scopes this tool needs. The actor, `JWT-6`, is the MCP server's own
client-credentials token, cached per process. The identity provider makes the
MCP server the actor and nests the agent from the delegated token's `act`, so
the bank sees customer, MCP server and agent.

```http
POST /oauth2/token HTTP/1.1
Host: <identity-host>
Accept: application/json
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <redacted>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<JWT-4>&
subject_token_type=urn:ietf:params:oauth:token-type:jwt&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=urn:apex&
scope=apex:bank:accounts:read apex:bank:accounts:transactions:read&
actor_token=<JWT-6>&
actor_token_type=urn:ietf:params:oauth:token-type:jwt
```

```http
HTTP/1.1 200
content-type: application/json

{
  "access_token": "<JWT-7>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "apex:bank:accounts:read apex:bank:accounts:transactions:read",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token"
}
```

The bank token, `JWT-7`:

```json
{
  "iss": "https://<identity-host>",
  "sub": "<customer-id>",
  "aud": "urn:apex",
  "client_id": "apex-mcp-client",
  "act": {
    "act": {
      "iss": "https://<identity-host>",
      "sub": "apex-banking-agent"
    },
    "iss": "https://<identity-host>",
    "sub": "apex-mcp-client"
  },
  "scope": "apex:bank:accounts:read apex:bank:accounts:transactions:read",
  "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
  "exp": 1795703555,
  "iat": 1795699955
}
```

### 13. The MCP server reads the transactions from the bank

Through the API gateway, which checks the token's audience and scopes. These
are the bank's rows; compare them with what step 10 returns to the agent.

```http
GET /apex-bank/transactions?limit=100&offset=0 HTTP/1.1
Host: <bank-gateway>
Accept: */*
Authorization: Bearer <JWT-7>
traceparent: 00-f4f3c064b76d2e14e1eb64f122f71286-8f947b33dba04f3a-03
baggage: session.id=<uuid>
```

```http
HTTP/1.1 200
content-type: application/json; charset=utf-8

{
  "items": [
    {
      "id": "txn-1120-1",
      "accountId": "acc-chk-1120",
      "accountName": "Everyday Checking",
      "accountNumber": "50318021120",
      "date": "2026-11-25",
      "description": "Whole Foods Market",
      "category": "Groceries",
      "amount": -86.42,
      "currency": "USD"
    },
    {
      "id": "txn-1120-2",
      "accountId": "acc-chk-1120",
      "accountName": "Everyday Checking",
      "accountNumber": "50318021120",
      "date": "2026-11-24",
      "description": "Payroll Deposit",
      "category": "Income",
      "amount": 3200,
      "currency": "USD"
    },
    "... 20 more"
  ],
  "total": 22,
  "limit": 100,
  "offset": 0
}
```

### 14. Second model call

The question, the tool call and its result. The model writes the answer.

```http
POST /anthropic/v1/messages?beta=true HTTP/1.1
Host: <llm-gateway>
Accept: application/json
Content-Type: application/json
X-Api-Key: <redacted>
API-Key: <redacted>
anthropic-version: 2023-06-01

{
  "max_tokens": 4096,
  "messages": [
    {
      "role": "user",
      "content": [
        {
          "text": "How much did I spend on Netflix this month?",
          "type": "text"
        }
      ]
    },
    {
      "role": "assistant",
      "content": [
        {
          "id": "resume-40f042aeaac42d33",
          "type": "tool_use",
          "name": "get_transactions",
          "input": {
            "limit": 100
          }
        }
      ]
    },
    {
      "role": "user",
      "content": [
        {
          "tool_use_id": "resume-40f042aeaac42d33",
          "type": "tool_result",
          "content": [
            {
              "type": "text",
              "text": "<get_transactions result, as in exchange 9>"
            }
          ],
          "is_error": false
        }
      ]
    }
  ],
  "model": "claude-haiku-4-5-20251001",
  "stream": false,
  "tool_choice": {
    "type": "auto"
  },
  "tools": "<same as the first call>",
  "system": "<same as the first call>"
}
```

```http
HTTP/1.1 200
content-type: application/json

{
  "model": "claude-haiku-4-5-20251001",
  "id": "msg_011ChRd9YpVvsCC15XftGLkP",
  "type": "message",
  "role": "assistant",
  "content": [
    {
      "type": "text",
      "text": "Based on your transaction history, you spent **$15.99** on Netflix this month (November). The charge appears on November 22, 2026."
    }
  ],
  "container": null,
  "stop_reason": "end_turn",
  "stop_sequence": null,
  "stop_details": null,
  "usage": {
    "input_tokens": 3335,
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 0,
    "cache_creation": {
      "ephemeral_5m_input_tokens": 0,
      "ephemeral_1h_input_tokens": 0
    },
    "output_tokens": 36,
    "service_tier": "standard",
    "inference_geo": "not_available",
    "speed": "standard"
  },
  "diagnostics": null
}
```

### 15. The portal's poll returns the answer

```http
GET /chat/turns/H6OdgGcSG1rFsMFl6KLgZg HTTP/1.1
Host: localhost:18020
Accept: */*
Authorization: Bearer <JWT-1>
Content-Type: application/json
Prefer: respond-async
Origin: http://localhost:5173
baggage: session.id=<uuid>
```

```http
HTTP/1.1 200
content-type: application/json

{
  "session_id": "v3jrvtKHEKwV9WItJOOjCw",
  "reply": "Based on your transaction history, you spent **$15.99** on Netflix this month (November). The charge appears on November 22, 2026.",
  "status": "ok",
  "elicitation": null,
  "turn_id": "H6OdgGcSG1rFsMFl6KLgZg",
  "progress": [
    "Get account transactions"
  ]
}
```

## Not shown

Startup discovery, the identity provider's sign-in calls, repeated polls, the
MCP `server/discover` calls, the JWKS fetch, the consent service's own token and
purpose read, and the read of the pending consent before step 11. In this run
there were 42 exchanges from sign-in to answer, and the answer arrived 23
seconds after the question.

## Related

- [How a question flows](../explanation/request-flow.md)
- [Delegation chain](../explanation/delegation-chain.md)
- [Consent](../explanation/consent.md)
- [Chat API](chat-api.md)
- [MCP tools](mcp-tools.md)
