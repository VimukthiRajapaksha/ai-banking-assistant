"""The bank's transactions resource API."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlencode

from ai_banking_mcp_server.outbound.client import BankApiError, request
from ai_banking_mcp_server.outbound.oauth import BankToken


@dataclass(frozen=True)
class TransactionPage:
    items: list[dict]
    #: Every matching transaction, not the page size.
    total: int


async def fetch_transactions(
    *,
    base_url: str,
    verify_tls: bool = True,
    account_id: str | None,
    limit: int,
    offset: int,
    bank_token: BankToken,
) -> TransactionPage:
    """One page of transactions, newest first; every account when `account_id` is None."""
    query = {"limit": limit, "offset": offset}
    if account_id:
        query["accountId"] = account_id
    payload = await request(
        "GET",
        f"{base_url.rstrip('/')}/transactions?{urlencode(query)}",
        bank_token=bank_token,
        verify_tls=verify_tls,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise BankApiError("The bank's transactions response has no `items` list")
    items = payload["items"]
    # The bank may ignore `limit`; the caller asked for a number, so honour it here.
    return TransactionPage(items=items[:limit], total=int(payload.get("total", len(items))))
