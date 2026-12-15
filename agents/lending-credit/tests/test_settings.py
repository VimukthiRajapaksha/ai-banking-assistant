"""Defaults and parsing of the AGENT_* variables."""

import pytest
from pydantic import ValidationError

from ai_lending_credit_agent.settings import Settings


def test_defaults(settings):
    assert settings.runtime.port == 18070 and settings.runtime.trace_content is False
    assert settings.trigger.statuses == ["PAPERS_COMPLETE", "ANALYSIS"]
    assert (settings.task.max_concurrent, settings.task.max_tool_calls, settings.task.timeout_seconds) == (3, 10, 600)
    assert (settings.task.max_tokens, settings.task.max_runs_per_application) == (200_000, 3)
    assert settings.task.api_key is None
    assert settings.identity.self_resource == "urn:apex:lending"
    assert set(settings.identity.self_scope.split()) == {
        "apex:mcp:applications:read", "apex:mcp:business:read", "apex:mcp:assessment:run",
        "apex:mcp:recommendation:write",
    }
    assert settings.llm.model.startswith("claude-haiku")


def test_the_trigger_statuses_are_a_json_list(env):
    env.setenv("AGENT_TRIGGER__STATUSES", '["ANALYSIS"]')
    assert Settings().trigger.statuses == ["ANALYSIS"]


def test_the_agent_never_asks_for_a_scope_it_must_not_hold(settings):
    scopes = settings.identity.self_scope
    for forbidden in ("decide", "create", "reset", "documents", "figures", "loans"):
        assert forbidden not in scopes


def test_the_secrets_are_not_printed(settings):
    text = repr(settings.identity) + repr(settings.llm)
    assert "s3cret-agent" not in text and "sk-test" not in text


def test_the_required_settings_have_no_defaults(monkeypatch):
    for key in ("AGENT_IDENTITY__AGENT_SECRET", "AGENT_IDENTITY__DISCOVERY_URL", "AGENT_MCP__SERVER_URL",
                "AGENT_LLM__ANTHROPIC_API_KEY", "AGENT_IDENTITY__AGENT_ID"):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(ValidationError):
        Settings()


def test_an_empty_operator_key_means_no_operator_route(env):
    for empty in ("", "   "):
        env.setenv("AGENT_TASK__API_KEY", empty)
        assert Settings().task.api_key is None


def test_a_short_operator_key_is_refused(env):
    env.setenv("AGENT_TASK__API_KEY", "short")
    with pytest.raises(ValidationError):
        Settings()


def test_the_example_file_values_are_usable(env):
    """`.env.example` leaves these empty; empty must mean unset, not an empty URL or an empty key."""
    env.setenv("AGENT_LLM__BASE_URL", "")
    env.setenv("AGENT_LLM__API_KEY_HEADER", "")
    env.setenv("AGENT_TASK__API_KEY", "")
    s = Settings()
    assert (s.llm.base_url, s.llm.api_key_header, s.task.api_key) == (None, None, None)


def test_a_real_base_url_and_header_are_kept(env):
    env.setenv("AGENT_LLM__BASE_URL", "https://llm-proxy.invalid/v1")
    env.setenv("AGENT_LLM__API_KEY_HEADER", "API-Key")
    s = Settings()
    assert (s.llm.base_url, s.llm.api_key_header) == ("https://llm-proxy.invalid/v1", "API-Key")
