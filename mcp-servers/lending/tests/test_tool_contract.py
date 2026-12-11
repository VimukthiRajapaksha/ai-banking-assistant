"""The tool list the server publishes: closed schemas, strict results, no ids, and the snapshot."""

import asyncio
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server import MCPServer

from ai_lending_mcp_server.server import REGISTRATIONS, close_input_schemas

SNAPSHOT = Path(__file__).resolve().parents[1] / "mcp-tools.json"
#: The business id is only ever taken from the fetched application, and no tool sets a status.
FORBIDDEN_INPUT = re.compile(r"^(business_?id|status)$", re.IGNORECASE)
#: Results never carry a business id; the application id is the caller's own input.
FORBIDDEN_OUTPUT = re.compile(r"^(application_?id|business_?id)$", re.IGNORECASE)


def _build() -> MCPServer:
    settings = SimpleNamespace(runtime=SimpleNamespace(
        application_claim="application_id", require_application_claim=False, cache_entries=4, conversion_slots=1,
        max_document_bytes=1000, max_pages=3, max_characters=1000,
        required_papers=["annual_accounts", "tax_return", "bank_statements"],
    ))
    mcp = MCPServer(name="test")
    for register in REGISTRATIONS.values():
        register(mcp, settings=settings, client=None, locks=None)
    close_input_schemas(mcp)
    return mcp


def _listed(mcp) -> list[dict]:
    return [t.model_dump(by_alias=True, exclude_none=True, mode="json") for t in asyncio.run(mcp.list_tools())]


@pytest.fixture(scope="module")
def tools() -> list[dict]:
    return _listed(_build())


def test_every_input_schema_is_closed(tools):
    for tool in tools:
        assert tool["inputSchema"].get("additionalProperties") is False, tool["name"]


def test_every_tool_takes_the_loan_application_id_and_none_takes_a_business_id_or_a_status(tools):
    for tool in tools:
        props = tool["inputSchema"].get("properties", {})
        assert "application_id" in props and "application_id" in tool["inputSchema"].get("required", []), tool["name"]
        assert props["application_id"].get("pattern") == "^app-[0-9a-f]{8}$", tool["name"]
        for name in props:
            assert not FORBIDDEN_INPUT.match(name), (tool["name"], name)


def test_no_tool_returns_an_application_or_business_id(tools):
    for tool in tools:
        for name in tool.get("outputSchema", {}).get("properties", {}):
            assert not FORBIDDEN_OUTPUT.match(name), (tool["name"], name)


def test_every_tool_declares_a_closed_output_schema(tools):
    for tool in tools:
        schema = tool.get("outputSchema")
        assert schema is not None, tool["name"]
        assert "result" not in schema.get("properties", {}), tool["name"]
        assert schema.get("additionalProperties") is False, tool["name"]


def test_every_tool_has_a_title_and_annotations(tools):
    for tool in tools:
        assert tool.get("title"), tool["name"]
        assert tool.get("annotations"), tool["name"]


def test_every_registered_tool_is_in_the_catalog():
    from ai_lending_mcp_server.tools.catalog import CATALOG

    assert set(REGISTRATIONS) <= set(CATALOG)


def test_snapshot_matches_the_published_tools(tools):
    """mcp-tools.json is the published contract; regenerate it with `python -m tests.test_tool_contract`."""
    assert json.loads(SNAPSHOT.read_text())["tools"] == tools


if __name__ == "__main__":
    header = {
        "$comment": "Snapshot of the Apex lending MCP server tool list (MCP tools/list, protocol 2025-06-18). The server is the source of truth; regenerate it after changing a tool (AGENTS.md, Interface specs).",
        "protocolVersion": "2025-06-18",
        "server": "AI lending MCP server",
    }
    if SNAPSHOT.exists():
        header = {k: v for k, v in json.loads(SNAPSHOT.read_text()).items() if k != "tools"}
    SNAPSHOT.write_text(json.dumps({**header, "tools": _listed(_build())}, indent=2) + "\n")
