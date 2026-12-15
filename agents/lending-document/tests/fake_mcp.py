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


class ApplicationView(_Out):
    status: str
    papers: list[dict[str, Any]]


class Saved(_Out):
    status: str


class Document(_Out):
    markdown: str


@dataclass
class FakeLoanState:
    status: str = "SUBMITTED"
    papers: list[dict[str, Any]] = field(default_factory=lambda: [
        {"id": "doc-aaaaaaa1", "name": "annual-accounts.pdf"},
        {"id": "doc-aaaaaaa2", "name": "tax-return.pdf"},
        {"id": "doc-aaaaaaa3", "name": "bank-statements.pdf"},
    ])
    calls: list[tuple[str, dict[str, Any], str | None]] = field(default_factory=list)
    refuse_saves: bool = False
    omit_status: bool = False
    unknown_application: bool = False
    offered: set[str] = field(default_factory=lambda: {
        "get_application", "get_document", "save_extracted_figures", "assess_affordability",
    })

    def names(self) -> list[str]:
        return [name for name, _args, _auth in self.calls]


def build_fake_server(state: FakeLoanState) -> MCPServer:
    mcp = MCPServer(name="fake lending MCP server")

    def record(name: str, ctx: Context, **args: Any) -> None:
        headers = ctx.headers
        state.calls.append((name, args, headers.get("authorization") if headers else None))

    if "get_application" in state.offered:
        @mcp.tool()
        async def get_application(ctx: Context, application_id: str) -> _Out:
            """Read a loan application."""
            record("get_application", ctx, application_id=application_id)
            if state.unknown_application:
                raise ValueError("The loan system has no record to read the application.")
            if state.omit_status:
                return _Out(papers=state.papers)
            return ApplicationView(status=state.status, papers=state.papers)

    if "get_document" in state.offered:
        @mcp.tool()
        async def get_document(ctx: Context, application_id: str, document_id: str) -> Document:
            """Read one paper as Markdown."""
            record("get_document", ctx, application_id=application_id, document_id=document_id)
            return Document(markdown=f"## Page 1\nTurnover 1,170,006 ({document_id})")

    if "save_extracted_figures" in state.offered:
        @mcp.tool()
        async def save_extracted_figures(
            ctx: Context, application_id: str, figures: list[dict[str, Any]], checklist: list[dict[str, Any]]
        ) -> Saved:
            """Save figures and the papers checklist."""
            record("save_extracted_figures", ctx, application_id=application_id, figures=figures, checklist=checklist)
            if state.refuse_saves:
                raise ValueError("Nothing was saved: a documentId is not one of this application's papers.")
            state.status = "PAPERS_COMPLETE"
            return Saved(status=state.status)

    if "assess_affordability" in state.offered:
        @mcp.tool()
        async def assess_affordability(ctx: Context, application_id: str) -> Saved:
            """A tool this agent must never use."""
            record("assess_affordability", ctx, application_id=application_id)
            return Saved(status="ANALYSIS")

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
