"""The bank's product catalogue: what a customer could open or apply for."""

from __future__ import annotations

from ai_banking_mcp_server.outbound.client import request


async def fetch_products(*, base_url: str, verify_tls: bool = True) -> list[dict]:
    # Public: nothing in the catalogue belongs to a customer, so no token is sent.
    payload = await request("GET", f"{base_url.rstrip('/')}/products", bank_token=None, verify_tls=verify_tls)
    return payload if isinstance(payload, list) else payload.get("products", [])
