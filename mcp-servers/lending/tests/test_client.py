"""The outbound client: the server's own token, one retry on 401, encoded ids, a size cap."""

import asyncio

import httpx
import pytest

from ai_lending_mcp_server.outbound.client import GatewayClient, LoanApiError, path_id
from ai_lending_mcp_server.outbound.token import ServerToken, ServerTokenError


def _token(transport, mints):
    def handler(request: httpx.Request):
        mints.append(request.content.decode())
        return httpx.Response(200, json={"access_token": f"tok-{len(mints)}", "expires_in": 3600})

    return ServerToken(
        token_endpoint="https://idp.invalid/oauth2/token", client_id="c", client_secret="s",
        audience="urn:apex:lending", scope="apex:bank:loans:read", transport=httpx.MockTransport(handler),
    )


def _client(handler, mints):
    return GatewayClient(
        base_url="https://gw.invalid/apex-bank", token=_token(None, mints),
        transport=httpx.MockTransport(handler),
    )


def test_path_id_cannot_add_a_segment_or_a_query():
    assert path_id("a/b?c") == "a%2Fb%3Fc"
    assert "/" not in path_id("../x")


def test_the_token_request_names_the_resource_and_the_scope():
    mints = []
    client = _client(lambda r: httpx.Response(200, json={"ok": True}), mints)
    asyncio.run(client.json("GET", "/applications/app-1"))
    assert "grant_type=client_credentials" in mints[0]
    assert "resource=urn%3Aapex%3Alending" in mints[0]
    assert "scope=apex%3Abank%3Aloans%3Aread" in mints[0]


def test_bearer_is_the_servers_token_and_it_is_reused():
    mints, seen = [], []

    def handler(request):
        seen.append(request.headers["authorization"])
        return httpx.Response(200, json={})

    client = _client(handler, mints)
    asyncio.run(client.json("GET", "/a"))
    asyncio.run(client.json("GET", "/b"))
    assert seen == ["Bearer tok-1", "Bearer tok-1"] and len(mints) == 1


def test_a_401_drops_the_token_and_retries_once():
    mints, seen = [], []

    def handler(request):
        seen.append(request.headers["authorization"])
        return httpx.Response(401) if len(seen) == 1 else httpx.Response(200, json={"ok": True})

    client = _client(handler, mints)
    assert asyncio.run(client.json("GET", "/a")) == {"ok": True}
    assert seen == ["Bearer tok-1", "Bearer tok-2"]


def test_two_401s_stop_after_one_retry():
    client = _client(lambda r: httpx.Response(401), [])
    with pytest.raises(LoanApiError) as err:
        asyncio.run(client.json("GET", "/a"))
    assert err.value.status == 401


def test_403_and_404_are_reported_with_their_status():
    for code in (403, 404, 500):
        client = _client(lambda r, c=code: httpx.Response(c), [])
        with pytest.raises(LoanApiError) as err:
            asyncio.run(client.json("GET", "/a"))
        assert err.value.status == code


def test_bytes_returns_the_body_and_content_type_and_enforces_the_cap():
    big = b"x" * 100
    client = _client(lambda r: httpx.Response(200, content=big, headers={"content-type": "application/pdf"}), [])
    body, content_type = asyncio.run(client.bytes("/d", limit=1000))
    assert body == big and content_type == "application/pdf"
    with pytest.raises(LoanApiError) as err:
        asyncio.run(client.bytes("/d", limit=10))
    assert err.value.status == 413


def test_a_token_failure_is_a_loan_api_error_without_the_response_body():
    token = ServerToken(
        token_endpoint="https://idp.invalid/t", client_id="c", client_secret="s", audience="a", scope="s",
        transport=httpx.MockTransport(lambda r: httpx.Response(400, json={"error": "invalid_target", "access_token": "LEAK"})),
    )
    client = GatewayClient(base_url="https://gw.invalid", token=token)
    with pytest.raises(LoanApiError) as err:
        asyncio.run(client.json("GET", "/a"))
    assert "invalid_target" in str(err.value) and "LEAK" not in str(err.value)


def test_a_token_response_without_an_access_token_is_a_token_error():
    for response in (httpx.Response(200, content=b"not json"), httpx.Response(200, json={"expires_in": 5})):
        token = ServerToken(
            token_endpoint="https://idp.invalid/t", client_id="c", client_secret="s", audience="a", scope="s",
            transport=httpx.MockTransport(lambda r, resp=response: resp),
        )
        with pytest.raises(ServerTokenError):
            asyncio.run(token.get())
