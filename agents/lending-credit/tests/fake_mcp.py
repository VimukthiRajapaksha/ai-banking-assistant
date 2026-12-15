"""A stand-in for the lending MCP server: the real MCP transport, the same tool names and
argument shapes, and a record of every call (arguments and the Authorization header)."""

from __future__ import annotations

import socket
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import uvicorn
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, ConfigDict


class _Out(BaseModel):
    model_config = ConfigDict(extra="allow")


DOC_STATUSES = {"SUBMITTED", "WAITING_FOR_OWNER"}  # the statuses get_document and the figures tool accept
ANALYSIS_STATUSES = {"PAPERS_COMPLETE", "ANALYSIS"}  # the statuses get_business and the assessment accept

# The status rules copy mcp-servers/lending/src/ai_lending_mcp_server/tools/catalog.py. Keep them in step.


@dataclass
class FakeLoanState:
    status: str = "PAPERS_COMPLETE"
    papers: list[dict[str, Any]] = field(default_factory=lambda: [
        {"id": "doc-aaaaaaa1", "name": "annual-accounts.pdf"},
        {"id": "doc-aaaaaaa2", "name": "tax-return.pdf"},
        {"id": "doc-aaaaaaa3", "name": "bank-statements.pdf"},
    ])
    figures: dict[str, Any] = field(default_factory=lambda: {
        "turnover_2025": {"value": 1170006.0, "unit": "USD", "documentId": "doc-aaaaaaa1", "page": 1, "confidence": "HIGH"},
    })
    note: str | None = None
    recommendation: dict[str, Any] | None = None
    #: What the calculator says: COMFORTABLE, TIGHT or NOT_AFFORDABLE.
    verdict: str = "TIGHT"
    watch_list: bool = False
    no_history: bool = False
    calls: list[tuple[str, dict[str, Any], str | None]] = field(default_factory=list)
    omit_status: bool = False
    unknown_application: bool = False
    offered: set[str] = field(default_factory=lambda: {
        "get_application", "get_document", "save_extracted_figures",
        "get_business", "assess_affordability", "save_recommendation",
    })

    def names(self) -> list[str]:
        return [name for name, _args, _auth in self.calls]


def _wrong_status(tool: str, status: str) -> ValueError:
    return ValueError(f"{tool} does not work on an application in status {status}.")


def build_fake_server(state: FakeLoanState) -> MCPServer:
    mcp = MCPServer(name="fake lending MCP server")

    def record(name: str, ctx: Context, **args: Any) -> None:
        headers = ctx.headers
        state.calls.append((name, args, headers.get("authorization") if headers else None))

    def numbers() -> dict[str, Any]:
        return {"monthlyCash": 6054.5, "monthsCovered": 12, "oneOffExcluded": 0.0, "feeCount": 3,
                "monthlyRepayment": 5125.0, "rate": 0.085, "cashCover": 1.18, "verdict": state.verdict}

    def refer() -> _Out:
        state.status = "MANUAL_WORK"
        return _Out(outcome="REFERRED_TO_PERSON",
                    message="This application is referred to a person. Stop: do not carry on.")

    if "get_application" in state.offered:
        @mcp.tool()
        async def get_application(ctx: Context, application_id: str) -> _Out:
            """Read a loan application."""
            record("get_application", ctx, application_id=application_id)
            if state.unknown_application:
                raise ValueError("The loan system has no record to read the application.")
            if state.omit_status:
                return _Out(papers=state.papers)
            return _Out(status=state.status, papers=state.papers, figures=state.figures, note=state.note,
                        recommendation=state.recommendation)

    if "get_document" in state.offered:
        @mcp.tool()
        async def get_document(ctx: Context, application_id: str, document_id: str) -> _Out:
            """Read one paper as Markdown."""
            record("get_document", ctx, application_id=application_id, document_id=document_id)
            if state.status not in DOC_STATUSES:
                raise _wrong_status("get_document", state.status)
            return _Out(markdown=f"## Page 1\nTurnover 1,170,006 ({document_id})")

    if "save_extracted_figures" in state.offered:
        @mcp.tool()
        async def save_extracted_figures(
            ctx: Context, application_id: str, figures: list[dict[str, Any]], checklist: list[dict[str, Any]]
        ) -> _Out:
            """Save figures and the papers checklist."""
            record("save_extracted_figures", ctx, application_id=application_id, figures=figures, checklist=checklist)
            if state.status not in DOC_STATUSES:
                raise _wrong_status("save_extracted_figures", state.status)
            state.status = "PAPERS_COMPLETE"
            return _Out(status=state.status)

    if "get_business" in state.offered:
        @mcp.tool()
        async def get_business(ctx: Context, application_id: str) -> _Out:
            """Read the business behind the application."""
            record("get_business", ctx, application_id=application_id)
            if state.status not in ANALYSIS_STATUSES:
                raise _wrong_status("get_business", state.status)
            return _Out(name="Harborview Bakery Ltd", customerSince="2019-03-01", watchListMatch=state.watch_list)

    if "assess_affordability" in state.offered:
        @mcp.tool()
        async def assess_affordability(ctx: Context, application_id: str) -> _Out:
            """Run the bank's calculator."""
            record("assess_affordability", ctx, application_id=application_id)
            if state.status == "MANUAL_WORK":  # already referred: the same "stop" answer
                return refer()
            if state.status not in ANALYSIS_STATUSES:
                raise _wrong_status("assess_affordability", state.status)
            if state.watch_list:
                return refer()
            if state.no_history:
                raise ValueError("The business has no account history to assess.")
            if state.status == "PAPERS_COMPLETE":
                state.status = "ANALYSIS"
            return _Out(outcome="ASSESSED", message="Assessed.", **numbers())

    if "save_recommendation" in state.offered:
        @mcp.tool()
        async def save_recommendation(
            ctx: Context, application_id: str, suggestion: str, summary: str,
            reasons: list[dict[str, Any]], conditions: str = "",
        ) -> _Out:
            """Save a recommendation for the credit officer."""
            record("save_recommendation", ctx, application_id=application_id, suggestion=suggestion,
                   summary=summary, reasons=reasons, conditions=conditions)
            if state.status == "READY_FOR_DECISION":  # the same save twice is fine; a different one is refused
                stored = state.recommendation or {}
                if (stored.get("suggestion"), stored.get("summary")) == (suggestion, summary):
                    return _Out(status=state.status, suggestion=suggestion, verdict=state.verdict, cashCover=1.18)
                raise ValueError("A different recommendation is already saved.")
            if state.status != "ANALYSIS":
                raise _wrong_status("save_recommendation", state.status)
            if state.watch_list:
                state.status = "MANUAL_WORK"
                raise ValueError("The application is referred to a person. Nothing was saved.")
            if suggestion == "APPROVE" and state.verdict == "NOT_AFFORDABLE":
                raise ValueError("The calculator says NOT_AFFORDABLE, so APPROVE cannot be saved. Nothing was saved.")
            state.recommendation = {
                "suggestion": suggestion, "summary": summary, "reasons": reasons, "conditions": conditions,
                "affordability": {k: numbers()[k] for k in ("verdict", "cashCover", "monthlyRepayment", "monthlyCash", "rate")},
            }
            state.note = ""
            state.status = "READY_FOR_DECISION"
            return _Out(status=state.status, suggestion=suggestion, verdict=state.verdict, cashCover=1.18)

    return mcp


class FakeMcpServer:
    """Serves the fake on 127.0.0.1 in a thread. Use as a context manager; `.url` ends in /mcp."""

    def __init__(self, state: FakeLoanState | None = None) -> None:
        self.state = state or FakeLoanState()
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        self.port = sock.getsockname()[1]
        sock.close()
        app = build_fake_server(self.state).streamable_http_app(
            transport_security=TransportSecuritySettings(
                enable_dns_rebinding_protection=True,
                allowed_hosts=["127.0.0.1:*"], allowed_origins=["http://127.0.0.1:*"],
            )
        )
        self._server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="critical"))

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/mcp"

    def __enter__(self) -> "FakeMcpServer":
        threading.Thread(target=self._server.run, daemon=True).start()
        deadline = time.time() + 10
        while not self._server.started:
            if time.time() > deadline:
                raise RuntimeError("fake MCP server did not start")
            time.sleep(0.02)
        return self

    def __exit__(self, *exc: object) -> None:
        self._server.should_exit = True
