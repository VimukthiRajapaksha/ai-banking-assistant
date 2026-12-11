"""This server's own token for the loan system: client credentials.

Cached per process and refreshed a minute early. It says nothing about any
application, so isolation between applications rests on the guard in tools/.
"""

from __future__ import annotations

import asyncio
import logging
import time

import httpx
from opentelemetry.instrumentation.utils import suppress_http_instrumentation

logger = logging.getLogger(__name__)

REFRESH_MARGIN_SECONDS = 60.0


class ServerTokenError(Exception):
    """This server could not get its own token."""


def _oauth_error(response: httpx.Response) -> str:
    """`error` and `error_description` only: a token endpoint's body can carry
    token material, which must never reach a log."""
    try:
        payload = response.json()
    except ValueError:
        return f"Token endpoint returned {response.status_code}"
    code = payload.get("error", "unknown_error")
    description = payload.get("error_description")
    return f"{code}: {description}" if description else str(code)


class ServerToken:
    def __init__(
        self,
        *,
        token_endpoint,
        client_id: str,
        client_secret: str,
        audience: str,
        scope: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        # A callable, so discovery happens on first use and not at start-up.
        self._token_endpoint = token_endpoint
        self._client_id = client_id
        self._client_secret = client_secret
        self._audience = audience
        self._scope = scope
        self._transport = transport
        self._token: str | None = None
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    async def get(self) -> str:
        async with self._lock:
            if self._token is None or time.time() >= self._expires_at - REFRESH_MARGIN_SECONDS:
                self._token, expires_in = await self._mint()
                self._expires_at = time.time() + expires_in
            return self._token

    async def invalidate(self, rejected: str) -> None:
        """Drop the cached token, but only if it is the one that was rejected,
        so a burst of 401s mints once."""
        async with self._lock:
            if self._token == rejected:
                self._token = None

    async def _mint(self) -> tuple[str, float]:
        endpoint = self._token_endpoint() if callable(self._token_endpoint) else self._token_endpoint
        try:
            # Not traced: credential plumbing, not part of the work.
            with suppress_http_instrumentation():
                async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
                    response = await client.post(
                        endpoint,
                        auth=(self._client_id, self._client_secret),
                        data={
                            "grant_type": "client_credentials",
                            "resource": self._audience,
                            "scope": self._scope,
                        },
                        headers={"Accept": "application/json"},
                    )
        except httpx.HTTPError as exc:
            raise ServerTokenError(f"The token endpoint could not be reached: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise ServerTokenError(f"client_credentials failed: {_oauth_error(response)}")
        try:
            payload = response.json()
            access_token = payload["access_token"]
            expires_in = float(payload.get("expires_in", 3600))
        except (ValueError, KeyError, TypeError, AttributeError):
            raise ServerTokenError("client_credentials returned a response without an access token") from None
        logger.info("Minted this server's token")
        return access_token, expires_in
