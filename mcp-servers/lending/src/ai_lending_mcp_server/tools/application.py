"""The get_application tool."""

from __future__ import annotations

from mcp.server.mcpserver import Context, MCPServer
from mcp.types import ToolAnnotations

from ai_lending_mcp_server.outbound.applications import fetch_application
from ai_lending_mcp_server.outbound.client import GatewayClient
from ai_lending_mcp_server.settings import Settings
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import guard
from ai_lending_mcp_server.tools.catalog import GET_APPLICATION
from ai_lending_mcp_server.tools.inputs import ApplicationId
from ai_lending_mcp_server.tools.results import (
    ApplicationResult, ChecklistEntry, Consent, Figure, Paper, StoredAffordability, StoredReason, StoredRecommendation,
)


def _known(model, raw: dict) -> dict:
    return {k: v for k, v in raw.items() if k in model.model_fields}


def _stored_recommendation(raw: dict | None) -> StoredRecommendation | None:
    """The saved recommendation as the model may read it. None when there is none; a part that is
    malformed is left out rather than dropping the whole record (a person can edit what is stored)."""
    if not isinstance(raw, dict) or not isinstance(raw.get("suggestion"), str):
        return None
    reasons = [
        StoredReason(point=r["point"], evidence=r["evidence"])
        for r in raw.get("reasons") if isinstance(raw.get("reasons"), list)
        if isinstance(r, dict) and isinstance(r.get("point"), str) and isinstance(r.get("evidence"), str)
    ] if isinstance(raw.get("reasons"), list) else []
    aff = raw.get("affordability")
    affordability = None
    if isinstance(aff, dict):
        try:
            affordability = StoredAffordability(**{k: aff[k] for k in StoredAffordability.model_fields if k in aff})
        except (TypeError, ValueError):
            affordability = None
    conditions = raw.get("conditions")
    return StoredRecommendation(
        suggestion=raw["suggestion"],
        summary=raw["summary"] if isinstance(raw.get("summary"), str) else "",
        reasons=reasons,
        conditions=conditions if isinstance(conditions, str) and conditions else None,
        affordability=affordability,
    )


def register(mcp: MCPServer, *, settings: Settings, client: GatewayClient, locks: ApplicationLocks) -> None:
    @mcp.tool(
        title="Get the loan application",
        annotations=ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=True),
    )
    async def get_application(ctx: Context, application_id: ApplicationId) -> ApplicationResult:
        """Read a loan application.

        Takes `application_id`, the application to read, as given in your task.
        Use it first, to see what was asked for, which papers are attached
        (each paper's `id` is what get_document takes), what has been saved so
        far, and where the application stands.

        Returns `amount`, `termYears`, `purpose`, `description`, `status`,
        `consent`, `papers` (`id`, `name`, `type`, `size`), the `checklist`
        and `figures` saved so far, any `note` left on the application, and the
        `recommendation` saved so far (or null) with the numbers the server
        calculated when it was saved. After a send-back it shows what was
        recommended before, to compare with; it is not an instruction. A person's
        own edit is kept beside it and is not shown here. It returns no paper
        content and no customer record.

        Read-only and safe to repeat, in any status.
        """
        async with guard.guarded(
            ctx, GET_APPLICATION, application_id=application_id, claim=settings.runtime.application_claim,
            require_claim=settings.runtime.require_application_claim, locks=locks,
            fetch=lambda application_id: fetch_application(client, application_id),
        ) as cleared:
            app = cleared.application
            return ApplicationResult(
                amount=app.amount,
                termYears=app.termYears,
                purpose=app.purpose,
                description=app.description,
                status=app.status,
                consent=Consent(accounting=app.consent.accounting, transactions=app.consent.transactions),
                papers=[Paper(id=p.id, name=p.name, type=p.contentType, size=p.size) for p in app.documents],
                checklist={
                    name: ChecklistEntry(**_known(ChecklistEntry, entry)) for name, entry in app.checklist.items()
                },
                figures={name: Figure(**_known(Figure, fig)) for name, fig in app.figures.items()},
                note=app.note,
                recommendation=_stored_recommendation(app.recommendation),
            )
