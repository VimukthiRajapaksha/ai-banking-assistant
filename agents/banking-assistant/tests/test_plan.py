"""The plan line keeps only tools the MCP server actually offers."""

from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart

from ai_banking_agent.chat_agent import parse_plan, strip_plan

AVAILABLE = ["get_accounts", "get_transactions", "get_payees"]


def _response(text: str) -> ModelResponse:
    return ModelResponse(parts=[TextPart(content=text), ToolCallPart(tool_name="get_accounts", args={})])


def test_names_on_the_plan_line_are_kept_in_the_servers_order():
    assert parse_plan(_response("PLAN: get_transactions, get_accounts"), AVAILABLE) == [
        "get_accounts",
        "get_transactions",
    ]


def test_a_tool_the_server_does_not_offer_is_dropped():
    # Read-only mode: the payment tool is not listed, so it cannot be planned.
    assert parse_plan(_response("PLAN: get_payees, make_payment"), AVAILABLE) == ["get_payees"]


def test_case_and_spacing_do_not_matter():
    assert parse_plan(_response("  plan:  GET_PAYEES  "), AVAILABLE) == ["get_payees"]


def test_no_plan_line_means_no_plan():
    assert parse_plan(_response("Here are your accounts."), AVAILABLE) == []


def test_none_means_no_tools():
    assert parse_plan(_response("PLAN: none"), AVAILABLE) == []


def test_the_plan_line_is_removed_from_the_reply():
    assert strip_plan("PLAN: get_payees\nYou can pay Dana.") == "You can pay Dana."
