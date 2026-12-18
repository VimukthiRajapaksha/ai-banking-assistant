def start_trace_exporter(service_name: str = "apex-lending-document-agent") -> bool:
    """Send spans to Agent Manager, the way its instrumentation package documents for code that does its own setup.

    Nothing else does it: the container starts with a plain command (not `amp-instrument`), and the platform's init
    container needs its auto-instrumentation switch, which a Dockerfile agent may not get to work (it must match the
    agent's Python version, and it fails without a word). `init_otel()` reads AMP_OTEL_ENDPOINT and AMP_AGENT_API_KEY,
    which the platform injects, and installs a tracer provider with an OTLP exporter. It must run before anything
    records a span. Without both variables, or if it fails, the agent still runs, untraced, and says so in its log.
    """
    import logging
    import os

    log = logging.getLogger(__name__)
    if not (os.environ.get("AMP_OTEL_ENDPOINT", "").strip() and os.environ.get("AMP_AGENT_API_KEY", "").strip()):
        log.warning("AMP_OTEL_ENDPOINT or AMP_AGENT_API_KEY is not set: this agent will send no traces")
        return False
    # The tracer provider names its service from this standard variable; unset, it would be "unknown_service".
    os.environ.setdefault("OTEL_SERVICE_NAME", service_name)
    try:
        from amp_instrumentation import init_otel

        init_otel()
    except Exception:  # an agent that cannot trace must still work
        log.exception("The trace exporter could not start: this agent will send no traces")
        return False
    log.info("Traces go to Agent Manager")
    return True


def configure_tracing(trace_content: bool) -> None:
    """Start the exporter, then record spans for model and tool calls. Paper text and a business's figures go on them
    only when asked.

    Pydantic AI's instrumentation records the model and tool calls (and content only when `trace_content`). The
    Anthropic and MCP instrumentations of the platform's `amp-instrument` (Traceloop) are not used here; the switch
    for them is still set, in case the platform's own auto-instrumentation is ever turned on beside this.
    """
    import os

    from pydantic_ai import Agent
    from pydantic_ai.models.instrumented import InstrumentationSettings

    start_trace_exporter()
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
