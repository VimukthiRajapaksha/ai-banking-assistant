"""The get_business tool."""

from __future__ import annotations

from mcp.server.mcpserver import Context, MCPServer
from mcp.types import ToolAnnotations

from ai_lending_mcp_server.outbound.applications import fetch_application
from ai_lending_mcp_server.outbound.businesses import fetch_business_of
from ai_lending_mcp_server.outbound.client import GatewayClient, LoanApiError
from ai_lending_mcp_server.settings import Settings
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import guard, messages
from ai_lending_mcp_server.tools.catalog import GET_BUSINESS
from ai_lending_mcp_server.tools.inputs import ApplicationId
from ai_lending_mcp_server.tools.results import BusinessResult
from mcp.server.mcpserver.exceptions import ToolError


def register(mcp: MCPServer, *, settings: Settings, client: GatewayClient, locks: ApplicationLocks) -> None:
    @mcp.tool(
        title="Get the applicant business",
        annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=True),
    )
    async def get_business(ctx: Context, application_id: ApplicationId) -> BusinessResult:
        """Read the customer record of the business behind a loan application.

        Takes `application_id`; the business is the one that made that application.

        Returns the business's `name`, `customerSince` (YYYY-MM-DD) and
        `watchListMatch`, whether the bank's screening matched it to a watch
        list. It returns no account history; the affordability assessment
        works from that itself.

        Read-only and safe to repeat. Works only on an application that has
        all its papers and has not yet been recommended.
        """
        async with guard.guarded(
            ctx, GET_BUSINESS, application_id=application_id, claim=settings.runtime.application_claim,
            require_claim=settings.runtime.require_application_claim, locks=locks,
            fetch=lambda application_id: fetch_application(client, application_id),
        ) as cleared:
            try:
                business = await fetch_business_of(client, cleared.application)
            except LoanApiError as exc:
                raise ToolError(messages.loan_api_failure("read the business", exc)) from exc
            return BusinessResult(
                name=business.name, customerSince=business.customerSince,
                watchListMatch=business.watchListMatch,
            )
