"""A whole task against a fake MCP server over the real transport, with a scripted model."""

import asyncio
import logging

import pytest

from ai_lending_document_agent.agent import ALLOWED_TOOLS, TaskFailed, run_task

from .conftest import APP, HAPPY_FINAL, OTHER, happy_steps, scripted_model
from .fake_mcp import FakeLoanState, FakeMcpServer


def run(settings, identity, server, model, application_id=APP):
    settings.mcp.server_url = server.url  # type: ignore[assignment]
    return asyncio.run(run_task(application_id, settings=settings, identity=identity, model=model))


def test_happy_path_calls_the_three_tools_and_reads_the_real_status(settings, identity):
    with FakeMcpServer() as server:
        result = run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        names = server.state.names()
    assert result.outcome == "COMPLETE" and result.final_status == "PAPERS_COMPLETE"
    # the code's own get_application (before and after) wraps the model's five calls
    assert names == ["get_application", "get_application", "get_document", "get_document", "get_document",
                     "save_extracted_figures", "get_application"]


def test_every_call_carries_the_agents_bearer_token(settings, identity, token_endpoint):
    with FakeMcpServer() as server:
        run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        auths = {auth for _name, _args, auth in server.state.calls}
    assert auths == {"Bearer tok-1"} and len(token_endpoint.requests) == 1


def test_the_token_request_names_the_resource_and_only_the_agents_scopes(settings, identity, token_endpoint):
    with FakeMcpServer() as server:
        run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
    body = token_endpoint.requests[0].content.decode()
    assert "resource=urn%3Aapex%3Alending" in body and "apex%3Amcp%3Afigures%3Awrite" in body
    assert "assessment" not in body and "decide" not in body


def test_a_different_application_id_from_the_model_is_replaced_and_logged(settings, identity, caplog):
    steps = happy_steps()
    steps[1] = ("get_document", {"application_id": OTHER, "document_id": "doc-aaaaaaa1"})
    with FakeMcpServer() as server, caplog.at_level(logging.WARNING):
        result = run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        ids = {args["application_id"] for _n, args, _a in server.state.calls}
    assert ids == {APP} and result.outcome == "COMPLETE"
    assert "SECURITY" in caplog.text and OTHER in caplog.text


def test_a_missing_application_id_is_set_without_a_violation(settings, identity, caplog):
    steps = happy_steps()
    steps[1] = ("get_document", {"document_id": "doc-aaaaaaa1", "application_id": APP})
    steps[2] = ("get_document", {"document_id": "doc-aaaaaaa2"})  # the model leaves it out; the server requires it
    with FakeMcpServer() as server, caplog.at_level(logging.WARNING):
        run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        ids = {args["application_id"] for _n, args, _a in server.state.calls}
    assert ids == {APP} and "SECURITY" not in caplog.text


def test_a_second_attempt_to_name_another_application_fails_the_task(settings, identity):
    steps = happy_steps()
    steps[1] = ("get_document", {"application_id": OTHER, "document_id": "doc-aaaaaaa1"})
    steps[2] = ("get_document", {"application_id": OTHER, "document_id": "doc-aaaaaaa2"})
    with FakeMcpServer() as server:
        with pytest.raises(TaskFailed, match="repeatedly named"):
            run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        assert "save_extracted_figures" not in server.state.names()


def test_the_model_cannot_use_a_tool_outside_the_allow_list(settings, identity):
    steps = happy_steps()
    steps.insert(1, ("assess_affordability", {"application_id": APP}))
    with FakeMcpServer() as server:
        result = run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
        assert "assess_affordability" not in server.state.names()
    assert result.outcome == "COMPLETE"


def test_the_task_fails_when_an_allowed_tool_is_not_offered(settings, identity):
    state = FakeLoanState(offered={"get_application", "get_document", "assess_affordability"})
    with FakeMcpServer(state) as server:
        with pytest.raises(TaskFailed, match="save_extracted_figures"):
            run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        assert state.names() == []  # nothing was called


@pytest.mark.parametrize("status", ["PAPERS_COMPLETE", "ANALYSIS", "MANUAL_WORK", "READY_FOR_DECISION", "APPROVED"])
def test_a_status_outside_the_trigger_set_stops_the_task_before_the_model_runs(settings, identity, status):
    def never_called(messages, info):  # pragma: no cover - failing here is the point
        raise AssertionError("the model must not run")

    from pydantic_ai.models.function import FunctionModel

    with FakeMcpServer(FakeLoanState(status=status)) as server:
        result = run(settings, identity, server, FunctionModel(never_called))
        assert server.state.names() == ["get_application"]
    assert result.outcome == "IGNORED" and result.final_status == status


def test_a_tool_refusal_does_not_crash_the_run(settings, identity):
    with FakeMcpServer(FakeLoanState(refuse_saves=True)) as server:
        result = run(settings, identity, server, scripted_model(happy_steps(), {
            "outcome": "FAILED", "summary": "The save was refused."}))
    assert result.outcome == "FAILED" and result.final_status == "SUBMITTED"


def test_the_final_status_comes_from_the_loan_system_not_the_model(settings, identity):
    """The model claims COMPLETE but never saved: the loan system's status says otherwise."""
    with FakeMcpServer() as server:
        result = run(settings, identity, server, scripted_model(happy_steps()[:2], HAPPY_FINAL))
    assert result.outcome == "COMPLETE" and result.final_status == "SUBMITTED"


def test_the_tool_call_limit_stops_a_runaway_model(settings, identity):
    settings.task.max_tool_calls = 2
    with FakeMcpServer() as server:
        with pytest.raises(Exception):  # UsageLimitExceeded from Pydantic AI
            run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        assert server.state.names().count("get_document") <= 2


def test_an_invalid_application_id_is_refused_before_anything_happens(settings, identity):
    with FakeMcpServer() as server:
        with pytest.raises(TaskFailed, match="not a valid"):
            run(settings, identity, server, scripted_model([], HAPPY_FINAL), application_id="app-1/../x")
        assert server.state.names() == []


def test_the_allow_list_is_exactly_the_three_tools():
    assert ALLOWED_TOOLS == {"get_application", "get_document", "save_extracted_figures"}


def test_a_failed_run_logs_how_far_the_loan_system_got(settings, identity, caplog):
    settings.task.max_tool_calls = 2
    with FakeMcpServer() as server, caplog.at_level(logging.ERROR):
        with pytest.raises(Exception):
            run(settings, identity, server, scripted_model(happy_steps(), HAPPY_FINAL))
        reads = server.state.names().count("get_application")
    assert "loan system status: SUBMITTED" in caplog.text
    assert reads == 3  # the pre-check, the model's own call, and the read for the log


def test_an_unreadable_status_is_ignored_with_a_warning(settings, identity, caplog):
    state = FakeLoanState(omit_status=True)
    with FakeMcpServer(state) as server, caplog.at_level(logging.WARNING):
        result = run(settings, identity, server, scripted_model([], HAPPY_FINAL))
    assert result.outcome == "IGNORED" and "could not be read" in caplog.text


def test_the_logged_foreign_id_cannot_forge_a_log_line(settings, identity, caplog):
    steps = happy_steps()
    steps[1] = ("get_document", {"application_id": "app-1\nSECURITY: forged line", "document_id": "doc-aaaaaaa1"})
    with FakeMcpServer() as server, caplog.at_level(logging.WARNING):
        run(settings, identity, server, scripted_model(steps, HAPPY_FINAL))
    assert not any(line.startswith("SECURITY: forged") for line in caplog.text.splitlines())


def test_an_unknown_application_fails_the_task_with_a_clear_message(settings, identity):
    with FakeMcpServer(FakeLoanState(unknown_application=True)) as server:
        with pytest.raises(TaskFailed, match="could not read the application"):
            run(settings, identity, server, scripted_model([], HAPPY_FINAL))
