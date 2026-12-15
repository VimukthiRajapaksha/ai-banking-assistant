"""The trace-content switch must reach the platform's own instrumentation too."""

import os

import pytest

from ai_lending_document_agent import configure_tracing


@pytest.fixture(autouse=True)
def restore(monkeypatch):
    monkeypatch.delenv("TRACELOOP_TRACE_CONTENT", raising=False)
    yield
    from pydantic_ai import Agent

    Agent.instrument_all(False)


def test_content_off_also_switches_off_the_platforms_instrumentation():
    configure_tracing(False)
    assert os.environ["TRACELOOP_TRACE_CONTENT"] == "false"


def test_content_on_leaves_the_platforms_setting_alone():
    configure_tracing(True)
    assert "TRACELOOP_TRACE_CONTENT" not in os.environ
