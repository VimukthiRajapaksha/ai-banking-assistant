"""The system prompt names no tool: tools describe themselves."""

import json
import re
from pathlib import Path

from ai_banking_agent.chat_agent import PLAN_PREFIX, SYSTEM_PROMPT

# The MCP server's published tool list (see AGENTS.md, Interface specs).
TOOLS = Path(__file__).resolve().parents[3] / "mcp-servers" / "banking" / "mcp-tools.json"


def test_no_tool_is_named():
    names = [tool["name"] for tool in json.loads(TOOLS.read_text())["tools"]]
    assert names, "the tool snapshot should list the server's tools"
    for name in names:
        assert name not in SYSTEM_PROMPT, f"the system prompt names the tool {name!r}"


def test_every_section_is_closed():
    opened = re.findall(r"^<([a-z_]+)>$", SYSTEM_PROMPT, re.MULTILINE)
    closed = re.findall(r"^</([a-z_]+)>$", SYSTEM_PROMPT, re.MULTILINE)
    assert opened == closed
    assert {"role", "plan_line", "customer_records_and_payments", "consistency"} <= set(opened)


def test_the_plan_line_format_is_described():
    assert f"{PLAN_PREFIX} none" in SYSTEM_PROMPT


def test_no_capability_is_described():
    # How a capability works belongs to its tool's description. Describing
    # payments here made the model offer them when the payment tool was absent
    # (docs/decisions/0010). The guide's records block keeps its tag name.
    body = re.sub(r"</?[a-z_]+>", "", SYSTEM_PROMPT)
    assert not re.search(r"(?i)\bpayments?\b", body)
