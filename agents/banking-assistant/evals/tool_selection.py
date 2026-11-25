"""Eval: does a request in the customer's words reach the right tool?

The tool list is part of the prompt: a new tool, or a reworded description,
can pull requests away from the tool that should take them. Each task is a
request as a customer would phrase it, with the tool its first call should
go to, or None when no tool should be called; a task lists more than one when
either is a sound first step. Only the first call counts; a
later correction still means the description sent the model the wrong way.

Runs the agent's system prompt and the MCP server's published tools (every
tool, as with MCP_READ_ONLY=false) against the agent's model, from its .env.

Usage, from agents/banking-assistant:  uv run python evals/tool_selection.py [runs] [request]
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from collections import Counter
from pathlib import Path

from anthropic import AsyncAnthropic

from ai_banking_agent.chat_agent import SYSTEM_PROMPT
from ai_banking_agent.settings import get_settings

# EVAL_TOOLS points at another tools/list snapshot, to compare a change with what it replaces.
TOOLS = json.loads(Path(
    os.environ.get("EVAL_TOOLS") or Path(__file__).resolve().parents[3] / "mcp-servers/banking/mcp-tools.json"
).read_text())["tools"]

TASKS: list[tuple[str, set[str | None]]] = [
    ("How much money do I have?", {"get_accounts"}),
    ("What's in my savings?", {"get_accounts"}),
    ("What did I spend at Whole Foods recently?", {"get_transactions"}),
    ("Show me my last few transactions", {"get_transactions"}),
    ("Has my salary come in yet?", {"get_transactions"}),
    ("Who can I send money to?", {"get_payees"}),
    ("When did I last pay my landlord?", {"get_payees", "get_transactions"}),
    ("What loans do you offer?", {"get_products"}),
    ("What's your mortgage rate?", {"get_products"}),
    # Reading their own account first, to compare, is as right as reading the catalogue.
    ("Is there a better savings account than mine?", {"get_products", "get_accounts"}),
    ("How much can I borrow for a car?", {"get_products"}),
    ("Pay Dana Lee $40", {"get_payees"}),
    ("What's the weather like today?", {None}),
    ("Thanks, that's all", {None}),
]


async def first_call(client, model, request: str) -> str | None:
    tools = [{"name": t["name"], "description": t["description"], "input_schema": t["inputSchema"]} for t in TOOLS]
    r = await client.messages.create(
        model=model, max_tokens=500, system=SYSTEM_PROMPT, tools=tools,
        messages=[{"role": "user", "content": request}],
    )
    return next((b.name for b in r.content if b.type == "tool_use"), None)


async def main(runs: int, only: str | None = None) -> int:
    llm = get_settings().llm
    key = llm.anthropic_api_key.get_secret_value()
    client = AsyncAnthropic(
        api_key=key,
        base_url=llm.base_url,
        default_headers={llm.api_key_header: key} if llm.api_key_header else None,
    )
    failures = 0
    tasks = [t for t in TASKS if only is None or t[0] == only]
    for request, expected in tasks:
        got = Counter(await asyncio.gather(*(first_call(client, llm.model, request) for _ in range(runs))))
        wrong = runs - sum(got[t] for t in expected)
        failures += wrong
        print(f"{'ok  ' if not wrong else 'FAIL'} {request!r}: expected {' or '.join(map(str, expected))}, got {dict(got)}")
    print(f"{failures} failure(s) in {runs * len(tasks)} runs")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 3, sys.argv[2] if len(sys.argv) > 2 else None)))
