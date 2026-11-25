"""Turn progress: steps are recorded only while followed, labelled by tool title."""

from mcp.types import Tool

from ai_banking_agent.sessions import SessionRuntime


def _runtime() -> SessionRuntime:
    runtime = SessionRuntime(session_id="s", subject="alice")
    runtime.mcp_tools = [
        Tool(name="get_payees", title="Get saved payees", inputSchema={"type": "object"}),
        Tool(name="untitled_tool", inputSchema={"type": "object"}),
    ]
    return runtime


def test_steps_are_ignored_when_nobody_follows_the_turn():
    runtime = _runtime()
    runtime.report("Get saved payees")
    assert runtime.progress is None


def test_steps_are_recorded_in_order_without_repeats():
    runtime = _runtime()
    runtime.progress = []
    for step in ("Get saved payees", "Get saved payees", "Get bank accounts"):
        runtime.report(step)
    assert runtime.progress == ["Get saved payees", "Get bank accounts"]


def test_a_tool_is_labelled_by_its_title_never_its_name():
    runtime = _runtime()
    assert runtime.tool_label("get_payees") == "Get saved payees"
    assert runtime.tool_label("untitled_tool") == "Working on your request"
    assert runtime.tool_label("unknown") == "Working on your request"
