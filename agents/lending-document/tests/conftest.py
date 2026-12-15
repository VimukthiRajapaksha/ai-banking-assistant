"""Shared fixtures: settings from a controlled environment, an identity on a fake token endpoint,
and a scripted model that stands in for the LLM."""

from __future__ import annotations

import json
import logging

import httpx
import pytest
from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from ai_lending_document_agent.identity import AgentIdentity
from ai_lending_document_agent.settings import Settings

APP = "app-1a2b3c4d"
OTHER = "app-ffffffff"


@pytest.fixture(autouse=True)
def quiet_http_logs():
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("mcp").setLevel(logging.WARNING)


@pytest.fixture
def env(monkeypatch):
    for key, value in {
        "AGENT_IDENTITY__DISCOVERY_URL": "https://idp.invalid/.well-known/openid-configuration",
        "AGENT_IDENTITY__AGENT_ID": "apex-lending-document-agent",
        "AGENT_IDENTITY__AGENT_SECRET": "s3cret-agent",
        "AGENT_MCP__SERVER_URL": "http://127.0.0.1:9/mcp",
        "AGENT_LLM__ANTHROPIC_API_KEY": "sk-test",
    }.items():
        monkeypatch.setenv(key, value)
    return monkeypatch


@pytest.fixture
def settings(env) -> Settings:
    return Settings()


class TokenEndpoint:
    """Records token requests; hands out tokens that say how many were issued."""

    def __init__(self, expires_in: int = 3600) -> None:
        self.requests: list[httpx.Request] = []
        self.expires_in = expires_in

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("openid-configuration"):
            return httpx.Response(200, json={"token_endpoint": "https://idp.invalid/oauth2/token"})
        self.requests.append(request)
        return httpx.Response(200, json={"access_token": f"tok-{len(self.requests)}", "expires_in": self.expires_in})


@pytest.fixture
def token_endpoint() -> TokenEndpoint:
    return TokenEndpoint()


@pytest.fixture
def identity(settings, token_endpoint) -> AgentIdentity:
    return AgentIdentity(settings.identity, transport=httpx.MockTransport(token_endpoint.handler))


def scripted_model(steps: list[tuple[str, dict]], final: dict) -> FunctionModel:
    """A model that makes the given tool calls one per request, then reports `final`.

    `steps` are (tool name, arguments). The step is chosen by how many tool calls the history
    already holds, so retries of a refused call do not skip ahead."""

    def respond(messages, info: AgentInfo) -> ModelResponse:
        made = sum(1 for m in messages for part in getattr(m, "parts", []) if isinstance(part, ToolCallPart)
                   and part.tool_name != info.output_tools[0].name)
        if made < len(steps):
            name, args = steps[made]
            return ModelResponse(parts=[ToolCallPart(tool_name=name, args=json.dumps(args))])
        return ModelResponse(parts=[ToolCallPart(tool_name=info.output_tools[0].name, args=json.dumps(final))])

    return FunctionModel(respond)


def happy_steps(application_id: str = APP) -> list[tuple[str, dict]]:
    figure = {"name": "turnover_2025", "value": 1170006, "unit": "USD", "documentId": "doc-aaaaaaa1",
              "page": 1, "confidence": "HIGH"}
    checklist = [
        {"paper": "annual_accounts", "status": "PRESENT", "documentId": "doc-aaaaaaa1"},
        {"paper": "tax_return", "status": "PRESENT", "documentId": "doc-aaaaaaa2"},
        {"paper": "bank_statements", "status": "PRESENT", "documentId": "doc-aaaaaaa3"},
    ]
    return [
        ("get_application", {"application_id": application_id}),
        ("get_document", {"application_id": application_id, "document_id": "doc-aaaaaaa1"}),
        ("get_document", {"application_id": application_id, "document_id": "doc-aaaaaaa2"}),
        ("get_document", {"application_id": application_id, "document_id": "doc-aaaaaaa3"}),
        ("save_extracted_figures", {"application_id": application_id, "figures": [figure], "checklist": checklist}),
    ]


HAPPY_FINAL = {"outcome": "COMPLETE", "summary": "All three papers were present and the figures are saved."}
