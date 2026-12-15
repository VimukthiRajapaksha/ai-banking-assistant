"""A whole task against a fake MCP server over the real transport, with a scripted model."""

import asyncio
import logging

import pytest
from pydantic_ai.models.function import FunctionModel

from ai_lending_credit_agent.agent import ALLOWED_TOOLS, TaskFailed, run_task

from .conftest import APP, HAPPY_FINAL, OTHER, REASONS, happy_steps, scripted_model
from .fake_mcp import FakeLoanState, FakeMcpServer

REFERRED_FINAL = {"outcome": "REFERRED_TO_PERSON", "summary": "The application was referred to a person."}


def run(settings, identity, server, model, application_id=APP):
    settings.mcp.server_url = server.url  # type: ignore[assignment]
    return asyncio.run(run_task(application_id, settings=settings, identity=identity, model=model))


def test_happy_path_calls_the_four_tools_and_reads_the_real_status(settings, identity):
    with FakeMcpServer() as server:
        result = run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        names = server.state.names()
        stored = server.state.recommendation
    assert result.outcome == "RECOMMENDED" and result.final_status == "READY_FOR_DECISION"
    # the code's own get_application (before and after) wraps the model's four calls
    assert names == ["get_application", "get_application", "get_business", "assess_affordability",
                     "save_recommendation", "get_application"]
    assert stored["suggestion"] == "APPROVE" and stored["affordability"]["verdict"] == "TIGHT"


def test_every_call_carries_the_agents_bearer_token(settings, identity, token_endpoint):
    with FakeMcpServer() as server:
        run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        auths = {auth for _name, _args, auth in server.state.calls}
    assert auths == {"Bearer tok-1"} and len(token_endpoint.requests) == 1


def test_the_token_request_names_the_resource_and_only_the_agents_scopes(settings, identity, token_endpoint):
    with FakeMcpServer() as server:
        run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
    body = token_endpoint.requests[0].content.decode()
    assert "resource=urn%3Aapex%3Alending" in body
    for scope in ("applications%3Aread", "business%3Aread", "assessment%3Arun", "recommendation%3Awrite"):
        assert scope in body
    for never in ("documents", "figures", "decide", "create", "loans"):
        assert never not in body


def test_a_different_application_id_from_the_model_is_replaced_and_logged(settings, identity, caplog):
    steps = happy_steps()
    steps[1] = ("get_business", {"application_id": OTHER})
    with FakeMcpServer() as server, caplog.at_level(logging.WARNING):
        result = run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        ids = {args["application_id"] for _n, args, _a in server.state.calls}
    assert ids == {APP} and result.outcome == "RECOMMENDED"
    assert "SECURITY" in caplog.text and OTHER in caplog.text


def test_a_second_attempt_to_name_another_application_fails_the_task(settings, identity):
    steps = happy_steps()
    steps[1] = ("get_business", {"application_id": OTHER})
    steps[2] = ("assess_affordability", {"application_id": OTHER})
    with FakeMcpServer() as server:
        with pytest.raises(TaskFailed, match="repeatedly named"):
            run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        assert "save_recommendation" not in server.state.names()


@pytest.mark.parametrize("tool, args", [
    ("get_document", {"document_id": "doc-aaaaaaa1"}),
    ("save_extracted_figures", {"figures": [], "checklist": []}),
])
def test_the_model_cannot_use_the_document_agents_tools(settings, identity, tool, args):
    """The papers' tools exist on the server (and are refused by its status table); this agent never calls them."""
    steps = happy_steps()
    steps.insert(1, (tool, {"application_id": APP, **args}))
    with FakeMcpServer() as server:
        run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        assert tool not in server.state.names()


def test_the_task_fails_when_an_allowed_tool_is_not_offered(settings, identity):
    state = FakeLoanState(offered={"get_application", "get_business", "assess_affordability"})
    with FakeMcpServer(state) as server:
        with pytest.raises(TaskFailed, match="save_recommendation"):
            run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        assert state.names() == []  # nothing was called


@pytest.mark.parametrize("status", ["SUBMITTED", "WAITING_FOR_OWNER", "MANUAL_WORK", "READY_FOR_DECISION", "APPROVED"])
def test_a_status_outside_the_trigger_set_stops_the_task_before_the_model_runs(settings, identity, status):
    def never_called(messages, info):  # pragma: no cover - failing here is the point
        raise AssertionError("the model must not run")

    with FakeMcpServer(FakeLoanState(status=status)) as server:
        result = run(settings, identity, server, FunctionModel(never_called))
        assert server.state.names() == ["get_application"]
    assert result.outcome == "IGNORED" and result.final_status == status


def test_a_watch_list_match_is_referred_to_a_person_and_nothing_is_recommended(settings, identity):
    steps = happy_steps()[:3]  # read, business, assess: the assessment refers the case
    with FakeMcpServer(FakeLoanState(watch_list=True)) as server:
        result = run(settings, identity, server, scripted_model(steps, REFERRED_FINAL))
        assert server.state.recommendation is None
    assert result.outcome == "REFERRED_TO_PERSON" and result.final_status == "MANUAL_WORK"


def test_approve_is_refused_when_not_affordable_and_the_model_then_saves_decline(settings, identity):
    steps = happy_steps(suggestion="APPROVE")
    steps.append(("save_recommendation", {**steps[-1][1], "suggestion": "DECLINE"}))
    with FakeMcpServer(FakeLoanState(verdict="NOT_AFFORDABLE")) as server:
        result = run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        stored = server.state.recommendation
    assert result.final_status == "READY_FOR_DECISION" and stored["suggestion"] == "DECLINE"
    assert stored["affordability"]["verdict"] == "NOT_AFFORDABLE"


def test_a_send_back_runs_again_in_analysis_and_stores_a_new_recommendation(settings, identity):
    """The officer's PATCH leaves the earlier recommendation and a note; the new save replaces it."""
    earlier = {"suggestion": "APPROVE", "summary": "Earlier.", "reasons": REASONS, "conditions": "",
               "affordability": {"verdict": "TIGHT", "cashCover": 1.18, "monthlyRepayment": 5125.0,
                                 "monthlyCash": 6054.5, "rate": 0.085}}
    state = FakeLoanState(status="ANALYSIS", recommendation=earlier, note="Please look at the fees again.")
    steps = happy_steps(suggestion="DECLINE")
    with FakeMcpServer(state) as server:
        result = run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        stored, note = server.state.recommendation, server.state.note
        seen = [a for n, a, _ in server.state.calls if n == "save_recommendation"]
    assert result.final_status == "READY_FOR_DECISION" and stored["suggestion"] == "DECLINE" and note == ""
    assert seen and stored["summary"] != "Earlier."


def test_a_model_that_stops_without_assessing_is_logged_as_unfinished(settings, identity, caplog):
    """It saw a watch-list match and never ran the calculator, which is what refers a case."""
    with FakeMcpServer(FakeLoanState(watch_list=True)) as server, caplog.at_level(logging.WARNING):
        result = run(settings, identity, server, scripted_model(happy_steps()[:2], REFERRED_FINAL))
    assert result.final_status == "PAPERS_COMPLETE"
    assert "still PAPERS_COMPLETE" in caplog.text and "not referred" in caplog.text


def test_a_business_with_no_history_leaves_the_application_unfinished_and_says_so(settings, identity, caplog):
    with FakeMcpServer(FakeLoanState(no_history=True)) as server, caplog.at_level(logging.WARNING):
        result = run(settings, identity, server, scripted_model(
            happy_steps()[:3], {"outcome": "FAILED", "summary": "No account history."}))
    assert result.final_status == "PAPERS_COMPLETE" and "still PAPERS_COMPLETE" in caplog.text


def test_the_final_status_comes_from_the_loan_system_not_the_model(settings, identity):
    """The model claims RECOMMENDED but never saved: the loan system's status says otherwise."""
    with FakeMcpServer() as server:
        result = run(settings, identity, server, scripted_model(happy_steps()[:3], HAPPY_FINAL))
    assert result.outcome == "RECOMMENDED" and result.final_status == "ANALYSIS"


def test_the_tool_call_limit_stops_a_runaway_model(settings, identity):
    settings.task.max_tool_calls = 2
    with FakeMcpServer() as server:
        with pytest.raises(Exception):  # UsageLimitExceeded from Pydantic AI
            run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        assert "save_recommendation" not in server.state.names()


def test_the_token_limit_is_passed_to_the_run(settings, identity):
    """A model that reports huge usage is stopped by the token cap."""
    from pydantic_ai.messages import ModelResponse, ToolCallPart
    from pydantic_ai.usage import RequestUsage

    settings.task.max_tokens = 100

    def respond(messages, info):
        return ModelResponse(parts=[ToolCallPart(tool_name="get_application", args='{}')],
                             usage=RequestUsage(input_tokens=500, output_tokens=10))

    with FakeMcpServer() as server:
        with pytest.raises(Exception, match="(?i)token"):
            run(settings, identity, server, FunctionModel(respond))


def test_the_finish_is_logged_with_token_usage(settings, identity, caplog):
    with FakeMcpServer() as server, caplog.at_level(logging.INFO):
        run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
    assert "tokens in/out" in caplog.text


def test_an_invalid_application_id_is_refused_before_anything_happens(settings, identity):
    with FakeMcpServer() as server:
        with pytest.raises(TaskFailed, match="not a valid"):
            run(settings, identity, server, scripted_model([], HAPPY_FINAL), application_id="app-1/../x")
        assert server.state.names() == []


def test_the_allow_list_is_exactly_the_four_tools():
    assert ALLOWED_TOOLS == {"get_application", "get_business", "assess_affordability", "save_recommendation"}


def test_a_failed_run_logs_how_far_the_loan_system_got(settings, identity, caplog):
    settings.task.max_tool_calls = 2
    with FakeMcpServer() as server, caplog.at_level(logging.ERROR):
        with pytest.raises(Exception):
            run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        reads = server.state.names().count("get_application")
    assert "loan system status: PAPERS_COMPLETE" in caplog.text
    assert reads == 3  # the pre-check, the model's own call, and the read for the log


def test_an_unreadable_status_is_ignored_with_a_warning(settings, identity, caplog):
    with FakeMcpServer(FakeLoanState(omit_status=True)) as server, caplog.at_level(logging.WARNING):
        result = run(settings, identity, server, scripted_model([], HAPPY_FINAL))
    assert result.outcome == "IGNORED" and "could not be read" in caplog.text


def test_the_logged_foreign_id_cannot_forge_a_log_line(settings, identity, caplog):
    steps = happy_steps()
    steps[1] = ("get_business", {"application_id": "app-1\nSECURITY: forged line"})
    with FakeMcpServer() as server, caplog.at_level(logging.WARNING):
        run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
    assert not any(line.startswith("SECURITY: forged") for line in caplog.text.splitlines())


def test_an_unknown_application_fails_the_task_with_a_clear_message(settings, identity):
    with FakeMcpServer(FakeLoanState(unknown_application=True)) as server:
        with pytest.raises(TaskFailed, match="could not read the application"):
            run(settings, identity, server, scripted_model([], HAPPY_FINAL))
