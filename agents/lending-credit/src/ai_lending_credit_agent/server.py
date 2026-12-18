"""HTTP surface: the gateway's webhook, an operator route, and a health check.

The webhook is called by the API gateway's `interceptor-service` policy after the loan API
answers. It must never fail: the gateway treats any non-2xx as an interceptor failure, and a
reply with a body can rewrite the response the customer receives. So it reads the raw body,
catches everything, and always answers an empty 200.
"""

from __future__ import annotations

import base64
import binascii
import json
import logging
import secrets
import asyncio
import time
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from typing import Literal

from fastapi import FastAPI, Header, HTTPException, Request, Response
from opentelemetry import trace
from pydantic import BaseModel, Field

from ai_lending_credit_agent.agent import APPLICATION_ID, TaskResult
from ai_lending_credit_agent.settings import Settings

logger = logging.getLogger(__name__)

Runner = Callable[[str], Awaitable[TaskResult]]
StartOutcome = Literal["started", "duplicate", "busy", "limited"]

#: The window in which `max_runs_per_application` runs are allowed for one application.
RUN_WINDOW_SECONDS = 3600

#: Above this many remembered applications, expired entries are swept on the next start.
SWEEP_ABOVE = 1024

#: The loan operations the gateway policy is attached to.
TRIGGER_METHODS = frozenset({"POST", "PATCH"})

#: An application as the loan API returns it is a few kilobytes; anything much larger is not ours.
MAX_WEBHOOK_BYTES = 256 * 1024


def trigger_from_payload(raw: bytes, statuses: list[str]) -> str | None:
    """The application id this payload asks us to work on, or None.

    The payload is the gateway's response-phase message: `responseCode`, `responseBody`
    (base64) and `invocationContext.method`. `pathTemplate` is optional there and is not
    used. Anything unexpected returns None: this is untrusted input from an unauthenticated route.
    """
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            return None
        code = payload.get("responseCode")
        if not isinstance(code, int) or isinstance(code, bool) or not 200 <= code < 300:
            return None
        context = payload.get("invocationContext")
        method = context.get("method") if isinstance(context, dict) else None
        if not isinstance(method, str) or method.upper() not in TRIGGER_METHODS:
            return None
        body = payload.get("responseBody")
        if not isinstance(body, str) or not body:
            return None
        application = json.loads(base64.b64decode(body, validate=True))
        if not isinstance(application, dict):
            return None
        application_id, status = application.get("id"), application.get("status")
        if not isinstance(application_id, str) or not APPLICATION_ID.fullmatch(application_id):
            return None
        if status not in statuses:
            return None
        return application_id
    except (ValueError, binascii.Error, RecursionError):
        return None


class RunningTasks:
    """One running task per application, up to a cap. In memory: one replica, never scaled to zero."""

    def __init__(
        self, runner: Runner, *, max_concurrent: int, max_runs_per_application: int = 1_000_000,
        log_summary: bool = False,
    ) -> None:
        self._runner = runner
        self._max = max_concurrent
        self._max_runs = max_runs_per_application
        #: When each application's runs started, newest last, within the window.
        self._starts: dict[str, deque[float]] = defaultdict(deque)
        #: The model's summary can carry a business's figures, so it is logged only when trace content is on.
        self._log_summary = log_summary
        self._running: dict[str, asyncio.Task[None]] = {}

    def __len__(self) -> int:
        return len(self._running)

    def _recent_runs(self, application_id: str) -> deque[float]:
        starts = self._starts[application_id]
        while starts and time.monotonic() - starts[0] > RUN_WINDOW_SECONDS:
            starts.popleft()
        if not starts:
            self._starts.pop(application_id, None)
        return starts

    def _sweep(self) -> None:
        now = time.monotonic()
        for application_id in [a for a, starts in self._starts.items()
                               if not starts or now - starts[-1] > RUN_WINDOW_SECONDS]:
            if application_id not in self._running:
                del self._starts[application_id]

    def _forget_last_start(self, application_id: str) -> None:
        """A run that stopped at the pre-check (the real status was not a trigger status) did no work, so it
        does not count against the limit: a forged call must not use up a real application's budget."""
        starts = self._starts.get(application_id)
        if starts:
            starts.pop()
            if not starts:
                del self._starts[application_id]

    def start(self, application_id: str, *, operator: bool = False) -> StartOutcome:
        """Start a task. The per-application run limit stops a loop or a flood of forged calls; an
        operator's hand re-run is not held to it (it is the recovery path)."""
        if len(self._starts) > SWEEP_ABOVE:
            self._sweep()
        if application_id in self._running:
            return "duplicate"
        if not operator and len(self._recent_runs(application_id)) >= self._max_runs:
            logger.warning(
                "Not starting a task for %s: %d runs in the last hour (the limit). Re-run it with POST /tasks.",
                application_id, self._max_runs,
            )
            return "limited"
        if len(self._running) >= self._max:
            logger.warning(
                "Not starting a task for %s: %d tasks are running (the cap). Re-run it with POST /tasks.",
                application_id, len(self._running),
            )
            return "busy"
        link = trace.Link(trace.get_current_span().get_span_context())
        self._starts[application_id].append(time.monotonic())
        task = asyncio.create_task(self._run(application_id, link))
        self._running[application_id] = task
        return "started"

    async def _run(self, application_id: str, link: trace.Link) -> None:
        from opentelemetry.context import Context

        # A new root trace for the task, linked to the request that started it: the request
        # span has already ended by the time the task runs.
        tracer = trace.get_tracer(__name__)
        try:
            with tracer.start_as_current_span(
                "lending.credit_task", context=Context(), links=[link],
                attributes={"lending.application_id": application_id, "gen_ai.agent.name": "apex-lending-credit-agent", "traceloop.span.kind": "workflow"},
            ):
                result = await self._runner(application_id)
            if result.outcome == "IGNORED":
                self._forget_last_start(application_id)
            logger.info(
                "Task for %s: %s (loan system status %s)%s",
                application_id, result.outcome, result.final_status,
                f": {result.summary[:200]}" if self._log_summary else "",
            )
        except asyncio.CancelledError:
            logger.warning("Task for %s was cancelled (the agent is stopping)", application_id)
            raise
        except Exception as exc:  # the log is the record of a failed task
            logger.error("Task for %s failed: %s: %s", application_id, type(exc).__name__, str(exc)[:300])
        finally:
            self._running.pop(application_id, None)


class TaskRequest(BaseModel):
    application_id: str = Field(pattern=APPLICATION_ID.pattern)


def build_app(settings: Settings, runner: Runner) -> FastAPI:
    app = FastAPI(
        title="Apex Lending Credit Agent",
        version="1.0.0",
        description="Analyses one SME loan application and recommends to the credit officer, through the lending MCP server.",
    )
    tasks = RunningTasks(
        runner, max_concurrent=settings.task.max_concurrent,
        max_runs_per_application=settings.task.max_runs_per_application, log_summary=settings.runtime.trace_content,
    )

    @app.post("/webhooks/loan-api/handle-response", include_in_schema=False)
    async def handle_response(request: Request) -> Response:
        try:
            if int(request.headers.get("content-length") or 0) > MAX_WEBHOOK_BYTES:
                return Response(status_code=200)
            application_id = trigger_from_payload(await request.body(), settings.trigger.statuses)
            if application_id is not None:
                logger.info("Trigger for %s: %s", application_id, tasks.start(application_id))
        except Exception:  # never fail the gateway's call, whatever happens here
            logger.exception("Webhook handling failed")
        return Response(status_code=200)

    key = settings.task.api_key
    if key is not None:
        expected = key.get_secret_value().encode()

        @app.post(
            "/tasks", status_code=202, summary="Start a task by hand (operator)",
            responses={
                401: {"description": "The X-API-Key header is missing or wrong."},
                409: {"description": "A task for this application is already running."},
                429: {"description": "The concurrency cap is reached; try again later."},
            },
        )
        async def start_task(body: TaskRequest, x_api_key: str | None = Header(default=None, alias="X-API-Key")):
            if x_api_key is None or not secrets.compare_digest(x_api_key.encode(), expected):
                raise HTTPException(status_code=401, detail="invalid or missing API key")
            outcome = tasks.start(body.application_id, operator=True)
            if outcome == "started":
                return {"status": "started"}
            if outcome == "duplicate":
                raise HTTPException(status_code=409, detail="a task for this application is already running")
            if outcome in ("busy", "limited"):
                raise HTTPException(status_code=429, detail="too many tasks are running or started for this application")
            raise HTTPException(status_code=500, detail="unexpected start outcome")

    @app.get("/health", summary="Liveness")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.state.tasks = tasks
    return app
