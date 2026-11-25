"""The tool list the server publishes: closed schemas, strict results, and the snapshot."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server import MCPServer
from pydantic import SecretStr

from ai_banking_mcp_server.server import REGISTRATIONS, close_input_schemas

SNAPSHOT = Path(__file__).resolve().parents[1] / "mcp-tools.json"


def _settings():
    # Only what registration reads; nothing here is called.
    return SimpleNamespace(
        stepup=SimpleNamespace(base_url="https://stepup.invalid", application_id="app", flow_secret=SecretStr("x")),
        outbound=SimpleNamespace(api=SimpleNamespace(base_url="https://bank.invalid", verify_tls=True)),
    )


@pytest.fixture(scope="module")
def tools() -> list[dict]:
    mcp = MCPServer(name="test")
    for register in REGISTRATIONS.values():
        register(mcp, settings=_settings(), consent_client=None, token_cache=None, locks=None, actor_chain=None)
    close_input_schemas(mcp)
    listed = asyncio.run(mcp.list_tools())
    return [t.model_dump(by_alias=True, exclude_none=True, mode="json") for t in listed]


def test_every_input_schema_is_closed(tools):
    for tool in tools:
        assert tool["inputSchema"].get("additionalProperties") is False, tool["name"]


def test_every_tool_declares_a_closed_output_schema(tools):
    for tool in tools:
        schema = tool.get("outputSchema")
        assert schema is not None, tool["name"]
        # The SDK's catch-all wrapper, {"result": ...}, says nothing about the fields.
        assert "result" not in schema.get("properties", {}), tool["name"]
        assert schema.get("additionalProperties") is False, tool["name"]


def test_every_tool_has_a_title_and_annotations(tools):
    for tool in tools:
        assert tool.get("title"), tool["name"]
        assert tool.get("annotations"), tool["name"]


def test_snapshot_matches_the_published_tools(tools):
    """mcp-tools.json is the published contract; regenerate it with `python -m tests.test_tool_contract`."""
    snapshot = json.loads(SNAPSHOT.read_text())
    assert snapshot["tools"] == tools


if __name__ == "__main__":
    # Regenerates the snapshot's `tools`, keeping its header.
    snapshot = json.loads(SNAPSHOT.read_text())
    mcp = MCPServer(name="snapshot")
    for register in REGISTRATIONS.values():
        register(mcp, settings=_settings(), consent_client=None, token_cache=None, locks=None, actor_chain=None)
    close_input_schemas(mcp)
    snapshot["tools"] = [
        t.model_dump(by_alias=True, exclude_none=True, mode="json") for t in asyncio.run(mcp.list_tools())
    ]
    SNAPSHOT.write_text(json.dumps(snapshot, indent=2) + "\n")
