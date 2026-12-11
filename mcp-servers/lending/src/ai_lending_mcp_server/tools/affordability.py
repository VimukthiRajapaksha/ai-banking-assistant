"""The assess_affordability tool."""

from __future__ import annotations

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from ai_lending_mcp_server import patch
from ai_lending_mcp_server.assessment import assess_application
from ai_lending_mcp_server.cash import NoHistory
from ai_lending_mcp_server.outbound.applications import fetch_application, patch_application
from ai_lending_mcp_server.outbound.businesses import fetch_business_of
from ai_lending_mcp_server.outbound.client import GatewayClient, LoanApiError
from ai_lending_mcp_server.settings import Settings
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import guard, messages
from ai_lending_mcp_server.tools.catalog import ASSESS_AFFORDABILITY, PAPERS_COMPLETE
from ai_lending_mcp_server.tools.inputs import ApplicationId
from ai_lending_mcp_server.tools.results import AffordabilityResult, LargestSource

WATCH_LIST_NOTE = "Referred to a person: the business matched the bank's screening."


def referred() -> AffordabilityResult:
    return AffordabilityResult(
        outcome="REFERRED_TO_PERSON", message=messages.REFERRED, monthlyCash=None, monthsCovered=None,
        oneOffExcluded=None, largestSource=None, feeCount=None, monthlyRepayment=None, rate=None,
        cashCover=None, verdict=None, reasonCodes=None,
    )


def register(mcp: MCPServer, *, settings: Settings, client: GatewayClient, locks: ApplicationLocks) -> None:
    @mcp.tool(
        title="Assess affordability",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=True),
    )
    async def assess_affordability(ctx: Context, application_id: ApplicationId) -> AffordabilityResult:
        """Work out whether the business can afford the loan applied for, using the bank's calculator.

        Takes `application_id`; the business is the one that made that
        application. The server screens the business, reads its
        account history, works out the monthly cash it has left (one-off
        items set aside) and runs the bank's calculator on the amount and
        term applied for. You cannot supply or change any number.

        Returns `monthlyCash` (can be negative), `monthsCovered`,
        `oneOffExcluded`, `largestSource`, `feeCount`, `monthlyRepayment`,
        `rate`, `cashCover` and `verdict` (COMFORTABLE, TIGHT or
        NOT_AFFORDABLE). If screening matches the business, the application
        is referred to a person and the result says to stop: do not carry on.

        Moves the application on to analysis the first time it succeeds.
        Safe to repeat. Works only on an application that has all its papers
        and has not yet been recommended.
        """
        async with guard.guarded(
            ctx, ASSESS_AFFORDABILITY, application_id=application_id, claim=settings.runtime.application_claim,
            require_claim=settings.runtime.require_application_claim, locks=locks,
            fetch=lambda application_id: fetch_application(client, application_id),
        ) as cleared:
            if cleared.already_done:  # already referred to a person
                return referred()
            app = cleared.application
            try:
                business = await fetch_business_of(client, app)
                if business.watchListMatch:
                    await patch_application(client, cleared.application_id, patch.manual_work_patch(WATCH_LIST_NOTE))
                    return referred()
                assessed = await assess_application(client, app)
                # Only after the numbers exist does the application move on.
                if app.status == PAPERS_COMPLETE:
                    await patch_application(client, cleared.application_id, patch.analysis_patch())
            except NoHistory:
                raise ToolError(messages.NO_HISTORY) from None
            except LoanApiError as exc:
                raise ToolError(messages.loan_api_failure("assess affordability", exc)) from exc
            c, a = assessed.cash, assessed.assessment
            return AffordabilityResult(
                outcome="ASSESSED",
                message="Assessed. Every number here was calculated by the bank's systems.",
                monthlyCash=float(c.monthly_cash), monthsCovered=c.months_covered,
                oneOffExcluded=float(c.one_off_excluded),
                largestSource=(LargestSource(name=c.largest_source, percentOfSales=float(c.largest_source_percent))
                               if c.largest_source else None),
                feeCount=c.fee_count, monthlyRepayment=a.monthlyRepayment, rate=a.rate,
                cashCover=a.cashCover, verdict=a.verdict, reasonCodes=list(a.reasonCodes),
            )
