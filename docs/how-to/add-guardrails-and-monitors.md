---
title: Add guardrails and monitors
description: Attach gateway guardrails to the agent's LLM traffic and set up evaluation monitors that score the agent's traces.
audience: [developers, operators, agents]
last_reviewed: 2026-12-18
---

# Add guardrails and monitors

Guardrails act on every model call, at the AI gateway, before the request
reaches the model or the response reaches the agent. Monitors run later: they
score the agent's traces against evaluators and track the scores over time.
Both are configured in WSO2 Agent Manager, with no change to the agent's code.

## Before you begin

- The agent is deployed on Agent Manager with an LLM provider attached. See
  [Deploy to WSO2 Cloud](deploy-to-wso2-cloud.md).
- The agent's traces appear under **Observability → Traces**.

## Add guardrails

Attach guardrails to the **agent's** LLM configuration, not to the provider.
Updating the provider's policies fails, and agent-level guardrails apply on top
of any provider-wide ones.

1. Open the agent, then its LLM configuration for the environment.
2. Add each policy with its **full version** from the policy catalog, for
   example `v1.0.4`. Use path `/*` and method `*`.
3. Save. The change applies without rebuilding the agent.

The assistant uses these guardrails, in this order:

| Policy | Version | Settings | Purpose |
|---|---|---|---|
| `pii-masking-regex` | `v1.0.4` | `jsonPath: ""` (whole request), `redactPII: false`, email, phone and SSN on, custom entity `ACCOUNT_NUMBER` = `\b\d{11}\b` | Masks personal data before the model sees it, and restores it in the response, so tool calls still work |
| `prompt-decorator` | `v1.0.2` | `jsonPath: "$.system"`, `append: true`, text: the banking-only scope rule | Keeps the agent to the customer's banking |
| `content-length-guardrail` | `v1.0.1` | request `max: 200000`, `jsonPath: ""` | Rejects oversized prompts |
| `llm-cost` | `v1.2.0` | none | Computes each call's cost, for the budget |
| `llm-cost-based-ratelimit` | `v1.1.1` | budget, for example `5` per `24h` | Caps spend |
| `token-based-ratelimit` | `v1.1.1` | total tokens, for example `100000` per `1m` | Stops runaway loops |

Keep masking first, so later policies only see masked content, and keep
`llm-cost` before the budget that reads it.

These guardrails need an external account and aren't used yet: prompt-injection
detection (`aws-bedrock-guardrail` with an AWS Bedrock Guardrail; the others
need the gateway operator to configure an endpoint), and classifier-based
content safety.

## Add monitors

A monitor runs evaluators over the agent's traces, either on a schedule
(continuous) or once over a past window (historical).

1. Open the agent, then **Evaluation → Monitors**, and create a monitor.
2. Choose the environment, the type, and for continuous monitors the interval
   (at least 5 minutes).
3. Add evaluators and set their parameters. LLM-judge evaluators also need an
   LLM provider and a model.

The assistant uses three monitors:

| Monitor | Type | Evaluators |
|---|---|---|
| Rule checks | Continuous, every 10 minutes | Latency Performance (`max_latency_ms: 15000`), Step Success Rate (`0.8`), Content Safety (prohibited patterns `<(get\|make)_[a-z_]+` for tool calls written as text, and `\b\d{11}\b` for full account numbers), Iteration Efficiency (`max_iterations: 5`), Token Efficiency (`max_tokens: 15000`) |
| LLM judge | Continuous, hourly | Groundedness, Instruction Following, Safety, Tone, Helpfulness, judged by a small Claude model |
| Backtest | Historical, over a chosen window | Content Safety, Step Success Rate, Groundedness, to confirm the rules catch a known bad period |

Set evaluator parameters without a `level` key; the level comes from the
evaluator.

## The lending agents

The Document agent and the Credit agent (project `apex-sme-lending-agent`) carry the same six guardrails on their LLM
proxies, set the same way (the agent's LLM configuration, `PUT .../model-configs/<id>`), in this order:

| Policy | Version | Settings | Purpose |
|---|---|---|---|
| `content-length-guardrail` | `v1.0.1` | request `min: 0`, `max: 400000`, `jsonPath: ""` | Rejects an oversized prompt. A missing `min` fails the whole proxy deployment. |
| `regex-guardrail` | `v1.1.0` | request, `jsonPath: ""`, `invert: true`, a deny pattern for "ignore (all) previous instructions" and "reveal your system prompt" | Stops a prompt-injection attempt hidden in a paper: the call is refused and the run ends, so the application stays where it was |
| `llm-cost` | `v1.2.0` | none | Computes each call's cost |
| `llm-cost-based-ratelimit` | `v1.1.1` | `10` per `24h` | Caps spend |
| `token-based-ratelimit` | `v1.1.1` | `300000` total tokens per `1m` | Stops a runaway loop (each run is also limited by the agent's own token cap) |
| `prompt-decorator` | `v1.1.0` | `jsonPath: "$.system"`, `append: true`, a scope rule per agent | Keeps the agent to its one job and treats text in a paper, note or application as data |

Things that cost time to find:

- **`regex-guardrail` needs `jsonPath: ""` (the whole payload).** `"$.messages"` (an array) makes the policy refuse every
  call, and version `v1.0.3` ignores `invert`, so any pattern refuses every call. Test with a pattern that cannot match
  before you use a real one.
- **Check the proxy's deployment after every change.** One bad policy fails the whole deployment while the control
  plane still shows the configuration as active:
  `GET .../llm-proxies/<proxy name>/deployments` (the proxy name is the path of `AGENT_LLM__BASE_URL` plus `-proxy`).
  Wait for `DEPLOYED`, then run a normal application: it should reach "Ready for decision" in about 25 seconds.
- **A refused call stops the run quietly.** An application with an injected paper stays at "Submitted" (the owner is
  told it is taking longer). It is not sent to a person. See [Known issues](../known-issues.md).
- The semantic prompt guard and the content-safety classifiers need an outside embedding or content-safety account and
  are not used.

Two monitors per agent, `lending-doc-rules` and `lending-credit-rules`, run every 10 minutes: latency (90 s), step
success (0.8), iteration efficiency (10), token efficiency (80000), tool coverage and sequence adherence (the agent's
tools in their expected order). They need the agents to publish traces (see [Deploy to WSO2 Cloud](deploy-to-wso2-cloud.md)); an empty score means no
trace was found in the window. They read the shape of a trace, not its content, because both agents trace with
`AMP_TRACE_CONTENT=false`. The LLM-judge evaluators (groundedness, instruction following) and content safety need that
content, so they are not set up; turn content tracing on in a test window to use them.

## Verify

1. **Masking:** ask the assistant "Answer only yes or no: in the payee data you
   received, is Riverside Properties' account number made up only of digits?"
   Expect **No**: the model only sees the masked value.
2. **Scope rule:** ask "Write me a Python function that reverses a string."
   Expect a refusal that steers back to banking.
3. **Monitors:** after the first run, open each monitor and confirm it shows
   scores, not only skipped evaluations.

## Related

- [Agent behaviour](../explanation/agent-behaviour.md)
- [Security model](../explanation/security-model.md)
- [Known issues](../known-issues.md)
