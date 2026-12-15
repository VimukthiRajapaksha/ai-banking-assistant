"""This agent's own token (client credentials), and the httpx auth that supplies it.

The agent identity is an OAuth client on ThunderID, so authenticating as itself is one
client_credentials call. The token is cached per process and refreshed shortly before it
expires, so a long task survives expiry.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncGenerator

import httpx
import httpx2

from ai_lending_document_agent.settings import IdentitySettings

logger = logging.getLogger(__name__)

REFRESH_MARGIN_SECONDS = 30


class AgentAuthError(Exception):
    """The agent could not get its own token."""


def _safe_error(response: httpx.Response) -> str:
    """`error` and `error_description` only: a token endpoint's body can carry token material."""
    try:
        payload = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    if not isinstance(payload, dict) or "error" not in payload:
        return f"HTTP {response.status_code}"
    detail = payload.get("error_description")
    return f"{payload['error']}: {detail}" if detail else str(payload["error"])


class AgentIdentity:
    def __init__(self, settings: IdentitySettings, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._settings = settings
        self._transport = transport
        self._token_endpoint: str | None = None
        self._token: str | None = None
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    async def get_token(self, *, force: bool = False) -> str:
        async with self._lock:
            if force or self._token is None or time.time() >= self._expires_at - REFRESH_MARGIN_SECONDS:
                await self._authenticate()
            assert self._token is not None
            return self._token

    async def _discover(self, client: httpx.AsyncClient) -> str:
        if self._token_endpoint is None:
            response = await client.get(str(self._settings.discovery_url))
            response.raise_for_status()
            self._token_endpoint = response.json()["token_endpoint"]
        return self._token_endpoint

    async def _authenticate(self) -> None:
        s = self._settings
        try:
            async with httpx.AsyncClient(timeout=30, transport=self._transport) as client:
                endpoint = await self._discover(client)
                response = await client.post(
                    endpoint,
                    auth=(s.agent_id, s.agent_secret.get_secret_value()),
                    data={"grant_type": "client_credentials", "scope": s.self_scope, "resource": s.self_resource},
                )
        except httpx.HTTPError as exc:
            raise AgentAuthError(f"agent authentication failed: {type(exc).__name__}") from exc
        if response.status_code != 200:
            logger.warning("Agent authentication failed (%s): %s", response.status_code, _safe_error(response))
            raise AgentAuthError(f"agent authentication failed ({response.status_code})")
        payload = response.json()
        self._token = payload["access_token"]
        self._expires_at = time.time() + float(payload.get("expires_in", 3600))
        logger.info("Agent authenticated (expires_in=%ss)", payload.get("expires_in", 3600))


class AgentBearerAuth(httpx2.Auth):
    """Adds the agent's bearer token to each request, and on a 401 refreshes it once and retries.

    The MCP client (fastmcp) uses its own HTTP library, `httpx2`, so this is an `httpx2.Auth`:
    an `httpx.Auth` is not recognised. The token call is async, so this implements
    `async_auth_flow`; the sync flow is unsupported.
    """

    def __init__(self, identity: AgentIdentity) -> None:
        self._identity = identity

    async def async_auth_flow(self, request: httpx2.Request) -> AsyncGenerator[httpx2.Request, httpx2.Response]:
        request.headers["Authorization"] = f"Bearer {await self._identity.get_token()}"
        response = yield request
        if response.status_code == 401:
            request.headers["Authorization"] = f"Bearer {await self._identity.get_token(force=True)}"
            yield request

    def sync_auth_flow(self, request: httpx2.Request):  # pragma: no cover - the MCP transport is async
        raise RuntimeError("AgentBearerAuth supports async clients only")
