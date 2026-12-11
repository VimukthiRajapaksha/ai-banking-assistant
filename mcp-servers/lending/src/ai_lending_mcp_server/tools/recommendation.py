"""The save_recommendation tool."""

from __future__ import annotations

from typing import Annotated, Literal

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from ai_lending_mcp_server import patch
from ai_lending_mcp_server.assessment import affordability_record, assess_application
from ai_lending_mcp_server.cash import NoHistory
from ai_lending_mcp_server.outbound.applications import fetch_application, patch_application
from ai_lending_mcp_server.outbound.businesses import fetch_business_of
from ai_lending_mcp_server.outbound.client import GatewayClient, LoanApiError
from ai_lending_mcp_server.settings import Settings
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import guard, messages
from ai_lending_mcp_server.tools.affordability import WATCH_LIST_NOTE
from ai_lending_mcp_server.tools.catalog import SAVE_RECOMMENDATION
from ai_lending_mcp_server.tools.inputs import ApplicationId, Reasons
from ai_lending_mcp_server.tools.results import RecommendationSaved


def register(mcp: MCPServer, *, settings: Settings, client: GatewayClient, locks: ApplicationLocks) -> None:
    @mcp.tool(
        title="Save the recommendation",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=True),
    )
    async def save_recommendation(
        ctx: Context,
        application_id: ApplicationId,
        suggestion: Literal["APPROVE", "DECLINE"],
        summary: Annotated[str, Field(min_length=1, max_length=2000)],
        reasons: Reasons,
        conditions: Annotated[str, Field(max_length=1000)] = "",
    ) -> RecommendationSaved:
        """Save your recommendation on this loan application for the credit officer.

        Takes `application_id`, `suggestion` (APPROVE or DECLINE), a
        plain-language `summary`, `reasons` (each: `point` and the `evidence`
        it rests on) and optional `conditions`. The server screens the business again and recalculates affordability
        itself, and stores its own numbers with your words; it refuses an
        APPROVE when the calculator says NOT_AFFORDABLE. This only records a
        suggestion: a person decides.

        Returns `status`, `suggestion`, the calculated `verdict` and
        `cashCover`. Moves the application to the credit officer's queue.
        Works only on an application that has been assessed. Saving the same
        thing twice is safe; saving something different once it is saved is
        refused.
        """
        async with guard.guarded(
            ctx, SAVE_RECOMMENDATION, application_id=application_id, claim=settings.runtime.application_claim,
            require_claim=settings.runtime.require_application_claim, locks=locks,
            fetch=lambda application_id: fetch_application(client, application_id),
        ) as cleared:
            app = cleared.application
            reasons_data = [r.model_dump() for r in reasons]
            if cleared.already_done:
                stored = app.recommendation or {}
                if (stored.get("suggestion"), stored.get("summary"), stored.get("reasons"), stored.get("conditions")) == (
                    suggestion, summary, reasons_data, conditions,
                ):
                    aff = stored.get("affordability", {})
                    return RecommendationSaved(
                        status=app.status, suggestion=suggestion,
                        verdict=str(aff.get("verdict", "")), cashCover=float(aff.get("cashCover", 0)),
                    )
                raise ToolError(messages.ALREADY_SAVED)
            try:
                business = await fetch_business_of(client, app)
                if business.watchListMatch:
                    await patch_application(client, cleared.application_id, patch.manual_work_patch(WATCH_LIST_NOTE))
                    raise ToolError(messages.REFERRED + " Nothing was saved.")
                assessed = await assess_application(client, app)
                if suggestion == "APPROVE" and assessed.assessment.verdict == "NOT_AFFORDABLE":
                    raise ToolError(
                        "The bank's calculator says this is NOT_AFFORDABLE, so APPROVE cannot be saved. "
                        "Nothing was saved. If DECLINE is right, save that."
                    )
                body = patch.recommendation_patch(
                    screening={"watchListMatch": False},
                    affordability=affordability_record(assessed),
                    suggestion=suggestion, summary=summary, reasons=reasons_data, conditions=conditions,
                )
                await patch_application(client, cleared.application_id, body)
            except NoHistory:
                raise ToolError(messages.NO_HISTORY) from None
            except LoanApiError as exc:
                raise ToolError(messages.loan_api_failure("save the recommendation", exc)) from exc
            return RecommendationSaved(
                status=body["status"], suggestion=suggestion,
                verdict=assessed.assessment.verdict, cashCover=assessed.assessment.cashCover,
            )
