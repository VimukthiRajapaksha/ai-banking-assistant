"""`pin` in isolation: the application id is the task's, and only the allowed tools are called."""

import asyncio
import logging

import pytest

from ai_lending_document_agent.agent import MAX_VIOLATIONS, PinState, TaskFailed, make_pin

from .conftest import APP, OTHER


def call(pin, name, args):
    seen = {}

    async def call_tool(tool, arguments, **kw):
        seen["tool"], seen["args"] = tool, arguments
        return "result"

    result = asyncio.run(pin(None, call_tool, name, args))
    return result, seen


def test_a_missing_id_is_set_without_a_violation():
    state = PinState(APP)
    _, seen = call(make_pin(state), "get_document", {"document_id": "doc-aaaaaaa1"})
    assert seen["args"] == {"document_id": "doc-aaaaaaa1", "application_id": APP} and state.violations == 0


def test_the_same_id_passes_through():
    state = PinState(APP)
    _, seen = call(make_pin(state), "get_application", {"application_id": APP})
    assert seen["args"] == {"application_id": APP} and state.violations == 0


@pytest.mark.parametrize("given", [OTHER, "app-1", "../x", "", None, 5, ["app-1a2b3c4d"]])
def test_a_different_id_is_replaced_and_counted(given, caplog):
    state = PinState(APP)
    with caplog.at_level(logging.WARNING):
        _, seen = call(make_pin(state), "get_application", {"application_id": given})
    assert seen["args"]["application_id"] == APP and state.violations == 1 and "SECURITY" in caplog.text


def test_the_second_violation_fails_the_task():
    state = PinState(APP)
    pin = make_pin(state)
    call(pin, "get_application", {"application_id": OTHER})
    with pytest.raises(TaskFailed):
        call(pin, "get_application", {"application_id": OTHER})
    assert MAX_VIOLATIONS == 2


def test_the_callers_dict_is_not_changed_and_other_arguments_pass_through():
    args = {"document_id": "doc-aaaaaaa1", "extra": {"a": 1}}
    _, seen = call(make_pin(PinState(APP)), "get_document", args)
    assert "application_id" not in args and seen["args"]["extra"] == {"a": 1}


@pytest.mark.parametrize("name", ["assess_affordability", "save_recommendation", "get_business", "", "GET_DOCUMENT"])
def test_a_tool_outside_the_allow_list_is_refused_before_any_call(name):
    called = []

    async def call_tool(tool, arguments, **kw):  # pragma: no cover
        called.append(tool)

    with pytest.raises(TaskFailed):
        asyncio.run(make_pin(PinState(APP))(None, call_tool, name, {}))
    assert called == []


def test_the_calls_are_recorded_for_the_log():
    state = PinState(APP)
    pin = make_pin(state)
    call(pin, "get_application", {})
    call(pin, "get_document", {"document_id": "d"})
    assert state.calls == ["get_application", "get_document"]
