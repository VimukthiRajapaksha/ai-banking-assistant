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
    ApplicationResult, ChecklistEntry, Consent, Figure, Paper,
)


def _known(model, raw: dict) -> dict:
    return {k: v for k, v in raw.items() if k in model.model_fields}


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
        and `figures` saved so far, and any `note` left on the application. It
        returns no paper content and no customer record.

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
            )
