def configure_tracing(trace_content: bool) -> None:
    """Spans for model and tool calls. Paper text and a business's figures go on them only when asked.

    Two instrumentations record content: Pydantic AI's, and the Anthropic and MCP ones that the
    platform's `amp-instrument` (Traceloop) installs. The second reads TRACELOOP_TRACE_CONTENT on
    every call, so it is switched off here too; the exporter itself comes from the platform.
    """
    import os

    from pydantic_ai import Agent
    from pydantic_ai.models.instrumented import InstrumentationSettings

    if not trace_content:
        os.environ["TRACELOOP_TRACE_CONTENT"] = "false"
    Agent.instrument_all(InstrumentationSettings(include_content=trace_content))


def main() -> None:
    import logging
    from functools import partial

    import uvicorn
    from ai_lending_document_agent.agent import run_task
    from ai_lending_document_agent.identity import AgentIdentity
    from ai_lending_document_agent.server import build_app
    from ai_lending_document_agent.settings import get_settings

    settings = get_settings()
    logging.basicConfig(level=settings.runtime.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    configure_tracing(settings.runtime.trace_content)
    identity = AgentIdentity(settings.identity)
    app = build_app(settings, partial(run_task, settings=settings, identity=identity))
    uvicorn.run(app, host=settings.runtime.host, port=settings.runtime.port, log_config=None)
