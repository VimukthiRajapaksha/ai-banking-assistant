"""HTTP client for the loan system, through the API gateway, with this server's own token."""

from __future__ import annotations

import logging
from urllib.parse import quote

import httpx

from ai_lending_mcp_server.outbound.token import ServerToken, ServerTokenError

logger = logging.getLogger(__name__)


class LoanApiError(Exception):
    """A call to the loan system failed. `status` is the HTTP status, or None
    when the system was never reached."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def path_id(value: str) -> str:
    """An id as one path segment: encoded, so it can never add a segment or a query."""
    return quote(value, safe="")


class GatewayClient:
    def __init__(
        self,
        *,
        base_url: str,
        token: ServerToken,
        verify_tls: bool = True,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._token = token
        self._verify_tls = verify_tls
        self._transport = transport

    async def _send(self, method: str, path: str, *, json=None, params=None, read_limit: int | None = None):
        """One request, retried once with a new token if the gateway says 401."""
        for attempt in (1, 2):
            try:
                token = await self._token.get()
            except ServerTokenError as exc:
                raise LoanApiError(str(exc)) from exc
            try:
                async with httpx.AsyncClient(
                    timeout=15.0, verify=self._verify_tls, transport=self._transport
                ) as client:
                    async with client.stream(
                        method, self._base + path, json=json, params=params,
                        headers={"Authorization": f"Bearer {token}"},
                    ) as response:
                        body = bytearray()
                        async for chunk in response.aiter_bytes():
                            body.extend(chunk)
                            if read_limit is not None and len(body) > read_limit:
                                raise LoanApiError("The file is larger than this server will read.", status=413)
                        status, content_type = response.status_code, response.headers.get("content-type", "")
            except httpx.HTTPError as exc:
                raise LoanApiError(f"{method} {path.split('?')[0]} failed: {type(exc).__name__}") from exc
            logger.debug("%s %s -> %s", method, path, status)
            if status == 401 and attempt == 1:
                await self._token.invalidate(token)
                continue
            if status == 401:
                raise LoanApiError("The loan system rejected this server's token (401).", status=401)
            if status == 403:
                raise LoanApiError(f"The gateway refused {method} {path} (403): the scope does not cover it.", status=403)
            if status >= 300:
                raise LoanApiError(f"{method} {path} returned {status}", status=status)
            return bytes(body), content_type
        raise LoanApiError("unreachable")  # pragma: no cover

    async def json(self, method: str, path: str, *, json=None, params=None):
        import json as jsonlib

        body, _ = await self._send(method, path, json=json, params=params)
        try:
            return jsonlib.loads(body)
        except ValueError as exc:
            raise LoanApiError(f"{method} {path} did not return JSON", status=None) from exc

    async def bytes(self, path: str, *, limit: int) -> tuple[bytes, str]:
        """The response body and its content type, refusing more than `limit` bytes."""
        return await self._send("GET", path, read_limit=limit)
