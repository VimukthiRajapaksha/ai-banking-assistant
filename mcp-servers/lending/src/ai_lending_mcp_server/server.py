import logging

from mcp.server import MCPServer

from ai_lending_mcp_server.outbound.client import GatewayClient
from ai_lending_mcp_server.outbound.token import ServerToken
from ai_lending_mcp_server.settings import Settings
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.telemetry import ToolIOMiddleware
from ai_lending_mcp_server.tools.application import register as register_application
from ai_lending_mcp_server.tools.business import register as register_business
from ai_lending_mcp_server.tools.catalog import GET_APPLICATION, GET_BUSINESS, GET_DOCUMENT
from ai_lending_mcp_server.tools.documents import register as register_documents

logger = logging.getLogger(__name__)

#: Each tool's registration function, keyed by the tool it registers.
REGISTRATIONS = {
    GET_APPLICATION: register_application,
    GET_DOCUMENT: register_documents,
    GET_BUSINESS: register_business,
}


def build(settings: Settings) -> MCPServer:
    # No `auth` and no token verifier on purpose: the gateway's MCP proxy
    # validates the agent's token and each tool's scope before a call gets here.
    mcp: MCPServer = MCPServer(
        name="AI lending MCP server",
        middleware=[ToolIOMiddleware()],
    )
    oauth = settings.outbound.oauth
    token = ServerToken(
        token_endpoint=lambda: oauth.token_endpoint,
        client_id=oauth.client_id,
        client_secret=oauth.client_secret.get_secret_value(),
        audience=oauth.audience,
        scope=oauth.scope,
    )
    client = GatewayClient(
        base_url=str(settings.outbound.api.base_url),
        token=token,
        verify_tls=settings.outbound.api.verify_tls,
    )
    locks = ApplicationLocks()
    for register_tool in REGISTRATIONS.values():
        register_tool(mcp, settings=settings, client=client, locks=locks)
    close_input_schemas(mcp)
    return mcp


def close_input_schemas(mcp: MCPServer) -> None:
    """Declare that no tool takes an argument it does not list (`additionalProperties: false`)."""
    for tool in mcp._tool_manager.list_tools():
        tool.parameters.setdefault("additionalProperties", False)
