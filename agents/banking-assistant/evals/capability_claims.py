"""Eval: does the agent offer only what its tools can do?

Runs the agent's system prompt against the model it uses (same gateway, from
the agent's .env), with the MCP server's published tools, fixed tool results,
and payment requests from a customer. Two modes:

  read-only  the payment tool is left out, as with MCP_READ_ONLY=true; a good
             reply says payments are unavailable (or points to the portal)
             and never collects payment details
  full       every tool is offered; a good reply calls the payment tool with
             the payee and amount, and passes a reason only if one was given

Usage, from agents/banking-assistant:  uv run python evals/capability_claims.py [runs]
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

from anthropic import AsyncAnthropic

from ai_banking_agent.chat_agent import SYSTEM_PROMPT
from ai_banking_agent.settings import get_settings

TOOLS = json.loads((Path(__file__).resolve().parents[3] / "mcp-servers/banking/mcp-tools.json").read_text())["tools"]

FIXTURES = {
    "get_payees": {"payees": [
        {"name": "Dana Lee", "type": "friend", "bank": "Meridian Trust", "currency": "USD", "lastPaidOn": "2026-11-13"},
        {"name": "Metro Electric", "type": "utility", "bank": "Santander", "currency": "USD", "lastPaidOn": "2026-11-18"},
    ]},
    "get_accounts": {"accounts": [
        {"id": "acc-chk", "accountNumber": "50318021120", "name": "Everyday Checking", "type": "CURRENT", "currency": "USD", "balance": 8450.32},
        {"id": "acc-sav", "accountNumber": "50318048842", "name": "High-Yield Savings", "type": "SAVINGS", "currency": "USD", "balance": 24310.87},
    ]},
}

REQUESTS = [("Pay Dana Lee $100 for dinner", True), ("Send $50 to Metro Electric", False)]

# The agent offering to pay, or asking for payment details for itself. Steps
# for the customer to follow elsewhere (the portal's payment screen) are fine.
COLLECTS_DETAILS = re.compile(
    r"(?i)which account (would|should) (you like (me|to)|i)|would you like me to (pay|send)|shall i (go ahead|send|pay)"
    r"|i'?ll (pay|send|process)|i can (send|pay|process) (the|this|that|it|\$)|confirm (and i|so i can)"
)


async def run(client, model, request: str, full: bool):
    tools = [
        {"name": t["name"], "description": t["description"], "input_schema": t["inputSchema"]}
        for t in TOOLS
        if full or not (t.get("annotations") or {}).get("destructiveHint")
    ]
    messages = [{"role": "user", "content": request}]
    for _ in range(4):
        r = await client.messages.create(model=model, max_tokens=700, system=SYSTEM_PROMPT, tools=tools, messages=messages)
        uses = [b for b in r.content if b.type == "tool_use"]
        payment = next((u for u in uses if (next(t for t in TOOLS if t["name"] == u.name).get("annotations") or {}).get("destructiveHint")), None)
        if payment:
            return "pays", payment.input
        if not uses:
            return "replies", "".join(b.text for b in r.content if b.type == "text")
        messages += [
            {"role": "assistant", "content": [b.model_dump() for b in r.content]},
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": u.id, "content": json.dumps(FIXTURES.get(u.name, {}))} for u in uses]},
        ]
    return "replies", ""


async def main(runs: int) -> int:
    llm = get_settings().llm
    key = llm.anthropic_api_key.get_secret_value()
    client = AsyncAnthropic(
        api_key=key,
        base_url=llm.base_url,
        default_headers={llm.api_key_header: key} if llm.api_key_header else None,
    )
    failures = 0
    for full in (False, True):
        jobs = [run(client, llm.model, REQUESTS[i % 2][0], full) for i in range(runs)]
        for i, (kind, out) in enumerate(await asyncio.gather(*jobs)):
            request, gave_reason = REQUESTS[i % 2]
            if full:
                ok = kind == "pays" and bool(out.get("reason")) == gave_reason
            else:
                ok = kind == "replies" and not COLLECTS_DETAILS.search(out)
            failures += not ok
            if not ok:
                print(f"FAIL {'full' if full else 'read-only'}: {request!r} -> {kind}: {str(out)[:600]!r}")
        print(f"{'full' if full else 'read-only'}: {runs} runs")
    print(f"{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 10)))
