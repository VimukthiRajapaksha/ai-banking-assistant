"""The guard every tool goes through: application, binding, lock, fetch, status.

Order matters. The `application_id` argument is validated first (a strict format,
because it ends up in a path), then the optional binding to the token's claim. A tool
that writes then takes the application's lock BEFORE it reads the application, so its
read, status check and write cannot interleave with another call for the same
application. Only then is the application fetched and its status checked.

The application id is chosen by the model, so it is audit data: it is recorded on the
tool's span with the caller the token names, whatever the trace-content setting says.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass

from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from opentelemetry import trace

from ai_lending_mcp_server.inbound.binding import (
    BindingError, caller_identity, check_binding, is_application_id,
)
from ai_lending_mcp_server.outbound.applications import Application
from ai_lending_mcp_server.outbound.client import LoanApiError
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import messages
from ai_lending_mcp_server.tools.catalog import CATALOG

Fetch = Callable[[str], Awaitable[Application]]


@dataclass(frozen=True)
class Cleared:
    application_id: str
    application: Application
    #: The application is already in the status this tool's retry rule names;
    #: the tool answers from what is stored and writes nothing new.
    already_done: bool = False


@asynccontextmanager
async def guarded(
    ctx: Context, tool: str, *, application_id: str, claim: str, locks: ApplicationLocks, fetch: Fetch,
    require_claim: bool = False,
) -> AsyncIterator[Cleared]:
    rule = CATALOG[tool]
    if not is_application_id(application_id):
        raise ToolError(messages.BAD_APPLICATION_ID)
    try:
        check_binding(ctx.headers, claim, application_id, require=require_claim)
    except BindingError as exc:
        raise ToolError(str(exc)) from None
    span = trace.get_current_span()
    span.set_attribute("lending.application_id", application_id)
    caller = caller_identity(ctx.headers)
    if caller:
        span.set_attribute("lending.caller", caller)
    async with AsyncExitStack() as stack:
        if rule.writes:
            await stack.enter_async_context(locks.hold(application_id))
        try:
            application = await fetch(application_id)
        except LoanApiError as exc:
            raise ToolError(messages.loan_api_failure("read the application", exc)) from exc
        already_done = False
        if rule.allowed is not None and application.status not in rule.allowed:
            if rule.retry_status is not None and application.status == rule.retry_status:
                already_done = True
            else:
                raise ToolError(messages.wrong_status(application.status, rule.allowed))
        yield Cleared(application_id, application, already_done)
