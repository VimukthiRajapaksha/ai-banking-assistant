"""The trace-content switch must reach the platform's own instrumentation too."""

import os

import pytest

from ai_lending_document_agent import configure_tracing


@pytest.fixture(autouse=True)
def restore(monkeypatch):
    # Set then delete, so monkeypatch has something to restore: delenv of an unset variable restores nothing, and
    # configure_tracing sets both of these.
    for name in ("TRACELOOP_TRACE_CONTENT", "OTEL_SERVICE_NAME"):
        monkeypatch.setenv(name, "x")
        monkeypatch.delenv(name)
    yield
    from pydantic_ai import Agent

    Agent.instrument_all(False)


def test_content_off_also_switches_off_the_platforms_instrumentation():
    configure_tracing(False)
    assert os.environ["TRACELOOP_TRACE_CONTENT"] == "false"


def test_content_on_leaves_the_platforms_setting_alone():
    configure_tracing(True)
    assert "TRACELOOP_TRACE_CONTENT" not in os.environ


def test_the_exporter_starts_when_the_platform_variables_are_set(monkeypatch, caplog):
    import logging


    import amp_instrumentation

    calls = []
    monkeypatch.setenv("AMP_OTEL_ENDPOINT", "https://otel.example")
    monkeypatch.setenv("AMP_AGENT_API_KEY", "k")
    monkeypatch.setattr(amp_instrumentation, "init_otel", lambda: calls.append(1))
    with caplog.at_level(logging.INFO):
        configure_tracing(False)
    assert calls == [1] and "Traces go to Agent Manager" in caplog.text
    assert os.environ["OTEL_SERVICE_NAME"] == "apex-lending-document-agent"


def test_without_the_platform_variables_the_agent_runs_untraced_and_says_so(monkeypatch, caplog):
    import amp_instrumentation

    calls = []
    monkeypatch.delenv("AMP_OTEL_ENDPOINT", raising=False)
    monkeypatch.setenv("AMP_AGENT_API_KEY", "k")
    monkeypatch.setattr(amp_instrumentation, "init_otel", lambda: calls.append(1))
    configure_tracing(False)
    assert calls == [] and "will send no traces" in caplog.text


def test_a_failing_exporter_does_not_stop_the_agent_and_is_logged(monkeypatch, caplog):
    import amp_instrumentation

    def broken():
        raise ValueError("boom")

    monkeypatch.setenv("AMP_OTEL_ENDPOINT", "https://otel.example")
    monkeypatch.setenv("AMP_AGENT_API_KEY", "k")
    monkeypatch.setattr(amp_instrumentation, "init_otel", broken)
    configure_tracing(False)  # must not raise
    assert "could not start" in caplog.text
