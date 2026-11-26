"""This server's own token, presented as the actor on every bank exchange.

The bank should see who acted, hop by hop:

    { "sub": "<customer>",
      "act": { "sub": "apex-mcp-client",
               "act": { "sub": "apex-banking-agent" } } }

ThunderID builds that from what this server already holds. The delegated token
the agent presents carries `act: {sub: apex-banking-agent}`; exchanging it with
this server's own client-credentials token as the actor makes this server the
current actor and nests the delegated token's chain under it (RFC 8693 section
4.1; ThunderID `extendDelegationChain`, since thunderid e3d6490f3).

Before that change ThunderID replaced `act` instead of nesting it, so the agent
forwarded its own token on `X-Agent-Actor-Token` and this server built the
chain from it. That handed this server a credential it could replay as the
agent; it is no longer needed and no longer accepted.

The token says nothing about any customer, so it is cached per process and
reused across customers until it expires.
"""

from __future__ import annotations

import asyncio
import logging
import time

import httpx
from opentelemetry.instrumentation.utils import suppress_http_instrumentation

logger = logging.getLogger(__name__)

REFRESH_MARGIN_SECONDS = 60.0


class ActorChainError(Exception):
    """Raised when the MCP server cannot mint its own actor token."""


def _oauth_error(response: httpx.Response) -> str:
    """`error`/`error_description` only -- a token endpoint's body carries
    token material and must never reach a log."""
    try:
        payload = response.json()
    except ValueError:
        return f"Token endpoint returned {response.status_code}"
    code = payload.get("error", "unknown_error")
    description = payload.get("error_description")
    return f"{code}: {description}" if description else str(code)


class ActorChain:
    """Caches this server's own client-credentials token, per process."""

    def __init__(self, *, token_endpoint: str, client_id: str, client_secret: str, resource: str) -> None:
        self._token_endpoint = token_endpoint
        self._client_id = client_id
        self._client_secret = client_secret
        self._resource = resource
        self._token: str | None = None
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    async def actor_token(self) -> str:
        async with self._lock:
            if self._token is None or time.time() >= self._expires_at - REFRESH_MARGIN_SECONDS:
                self._token, expires_in = await self._mint()
                self._expires_at = time.time() + expires_in
            return self._token

    async def _mint(self) -> tuple[str, float]:
        # Not traced: credential plumbing, not part of what the customer asked.
        with suppress_http_instrumentation():
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    self._token_endpoint,
                    auth=(self._client_id, self._client_secret),
                    data={"grant_type": "client_credentials", "resource": self._resource, "scope": "openid"},
                    headers={"Accept": "application/json"},
                )
        if response.status_code != 200:
            raise ActorChainError(f"client_credentials failed: {_oauth_error(response)}")
        payload = response.json()
        logger.info("Minted this server's actor token")
        return payload["access_token"], float(payload.get("expires_in", 3600))
