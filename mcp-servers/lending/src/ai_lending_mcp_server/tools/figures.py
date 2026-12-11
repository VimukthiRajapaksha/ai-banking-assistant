"""The save_extracted_figures tool."""

from __future__ import annotations

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from ai_lending_mcp_server import patch
from ai_lending_mcp_server.outbound.applications import Application, fetch_application, patch_application
from ai_lending_mcp_server.outbound.client import GatewayClient, LoanApiError
from ai_lending_mcp_server.settings import Settings
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import guard, messages
from ai_lending_mcp_server.tools.catalog import PAPERS_COMPLETE, SAVE_EXTRACTED_FIGURES
from ai_lending_mcp_server.tools.inputs import MAX_FIGURES_STORED, ApplicationId, Checklist, Figures
from ai_lending_mcp_server.tools.results import FiguresSaved


def _refuse(text: str) -> ToolError:
    return ToolError(f"{text} Nothing was saved.")


def register(mcp: MCPServer, *, settings: Settings, client: GatewayClient, locks: ApplicationLocks) -> None:
    required = list(settings.runtime.required_papers)

    @mcp.tool(
        title="Save figures read from the papers",
        annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=True),
    )
    async def save_extracted_figures(
        ctx: Context, application_id: ApplicationId, figures: Figures, checklist: Checklist
    ) -> FiguresSaved:
        """Save the figures read from this application's papers, and which required papers are present.

        Takes `application_id`, `figures` (each: `name`, `value`, `unit`,
        `documentId`, `page`, `confidence`) and `checklist` (each: `paper`,
        `status` PRESENT, MISSING or UNREADABLE, `documentId` when PRESENT,
        optional `note`). A `documentId` must be a
        paper's `id` from get_application, and `page` the N of the `## Page N`
        heading the figure was read under.

        The server decides what happens next, not you: when every required
        paper is PRESENT the application moves on, otherwise it waits for the
        owner, with a note naming what is missing. Each required paper needs
        its own distinct paper. Saving a figure again under the same name
        replaces it. Figures you save are your readings of the papers and are
        stored as yours.

        Returns `status`, `figuresSaved` and `papersWaitingFor`. Works only
        while the application is waiting for its papers to be read. Saving the
        same thing twice is safe; saving something different once the papers
        are complete is refused.
        """
        required_papers = required
        async with guard.guarded(
            ctx, SAVE_EXTRACTED_FIGURES, application_id=application_id, claim=settings.runtime.application_claim,
            require_claim=settings.runtime.require_application_claim, locks=locks,
            fetch=lambda application_id: fetch_application(client, application_id),
        ) as cleared:
            app = cleared.application
            paper_ids = {p.id for p in app.documents}

            names = [f.name for f in figures]
            if len(set(names)) != len(names):
                raise _refuse("A figure name appears more than once.")
            papers = [c.paper for c in checklist]
            if len(set(papers)) != len(papers):
                raise _refuse("A paper appears more than once in the checklist.")
            for item in checklist:
                if item.paper not in required_papers:
                    raise _refuse(f"`{item.paper}` is not one of the required papers: {', '.join(required_papers)}.")
                if item.status == "PRESENT" and not item.documentId:
                    raise _refuse(f"`{item.paper}` is PRESENT, so it needs the `documentId` of the paper that is it.")
            for ref in [f.documentId for f in figures] + [c.documentId for c in checklist if c.documentId]:
                if ref not in paper_ids:
                    raise _refuse("A documentId is not one of this application's papers. Use get_application to list them.")

            new_figures = {f.name: patch.figure_entry(f.model_dump()) for f in figures}
            new_checklist = {c.paper: patch.checklist_entry(c.model_dump()) for c in checklist}

            if cleared.already_done:
                if all(app.figures.get(n) == e for n, e in new_figures.items()) and all(
                    app.checklist.get(p) == e for p, e in new_checklist.items()
                ):
                    return FiguresSaved(status=app.status, figuresSaved=0, papersWaitingFor=[])
                raise ToolError(messages.ALREADY_SAVED)

            if len({**app.figures, **new_figures}) > MAX_FIGURES_STORED:
                raise _refuse(f"An application can hold at most {MAX_FIGURES_STORED} figures.")
            merged = {**app.checklist, **new_checklist}
            present = [
                e.get("documentId") for p, e in merged.items()
                if p in required_papers and e.get("status") == "PRESENT" and e.get("documentId")
            ]
            if len(set(present)) != len(present):
                raise _refuse("Two required papers point at the same paper. Each required paper needs its own.")

            body, complete, waiting = patch.figures_patch(
                current_checklist=app.checklist, figures=new_figures, checklist=new_checklist,
                required_papers=required_papers, paper_ids=paper_ids,
            )
            try:
                await patch_application(client, cleared.application_id, body)
            except LoanApiError as exc:
                raise ToolError(messages.loan_api_failure("save the figures", exc)) from exc
            return FiguresSaved(status=body["status"], figuresSaved=len(new_figures), papersWaitingFor=waiting)
