"""The agent's own token: cached, refreshed before expiry, refreshed once on a 401."""

import asyncio

import httpx
import httpx2
import pytest

from ai_lending_document_agent.identity import AgentAuthError, AgentBearerAuth, AgentIdentity

from .conftest import TokenEndpoint


def test_the_token_is_cached_and_the_request_uses_client_credentials(settings, identity, token_endpoint):
    async def go():
        return [await identity.get_token() for _ in range(3)]

    assert asyncio.run(go()) == ["tok-1"] * 3
    request = token_endpoint.requests[0]
    body = request.content.decode()
    assert "grant_type=client_credentials" in body and "resource=urn%3Aapex%3Alending" in body
    assert request.headers["authorization"].startswith("Basic ")


def test_a_token_close_to_expiry_is_replaced(settings):
    endpoint = TokenEndpoint(expires_in=10)  # inside the 30 s refresh margin
    identity = AgentIdentity(settings.identity, transport=httpx.MockTransport(endpoint.handler))

    async def go():
        return [await identity.get_token(), await identity.get_token()]

    assert asyncio.run(go()) == ["tok-1", "tok-2"]


def test_a_failed_authentication_raises_without_leaking_the_response(settings):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("openid-configuration"):
            return httpx.Response(200, json={"token_endpoint": "https://idp.invalid/t"})
        return httpx.Response(401, json={"error": "invalid_client", "access_token": "LEAK"})

    identity = AgentIdentity(settings.identity, transport=httpx.MockTransport(handler))
    with pytest.raises(AgentAuthError) as err:
        asyncio.run(identity.get_token())
    assert "LEAK" not in str(err.value) and "401" in str(err.value)


def test_the_auth_adds_the_bearer_and_refreshes_once_on_a_401(settings, identity, token_endpoint):
    seen = []

    def api(request: httpx2.Request) -> httpx2.Response:
        seen.append(request.headers["authorization"])
        return httpx2.Response(401 if len(seen) == 1 else 200)

    async def go():
        async with httpx2.AsyncClient(auth=AgentBearerAuth(identity), transport=httpx2.MockTransport(api)) as client:
            return await client.get("https://mcp.invalid/mcp")

    assert asyncio.run(go()).status_code == 200
    assert seen == ["Bearer tok-1", "Bearer tok-2"] and len(token_endpoint.requests) == 2


def test_two_401s_stop_after_one_retry(settings, identity):
    seen = []

    def api(request: httpx2.Request) -> httpx2.Response:
        seen.append(1)
        return httpx2.Response(401)

    async def go():
        async with httpx2.AsyncClient(auth=AgentBearerAuth(identity), transport=httpx2.MockTransport(api)) as client:
            return await client.get("https://mcp.invalid/mcp")

    assert asyncio.run(go()).status_code == 401 and len(seen) == 2
