"""Reading the business behind an application.

There is deliberately no function here that takes a business id from anywhere
but a fetched application: the id is never a claim and never tool input.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from ai_lending_mcp_server.outbound.applications import Application
from ai_lending_mcp_server.outbound.client import GatewayClient, LoanApiError, path_id


class Business(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    customerSince: str
    watchListMatch: bool = False


async def fetch_business_of(client: GatewayClient, application: Application) -> Business:
    data = await client.json("GET", f"/businesses/{path_id(application.businessId)}")
    return Business.model_validate(data)


MAX_PAGES = 10
PAGE_SIZE = 200


async def fetch_transactions_of(client: GatewayClient, application: Application, since: str) -> list[dict]:
    """The business's transactions from `since` (YYYY-MM-DD), every page.

    Stops with an error rather than loop: a page with no items while more are
    promised, or more than MAX_PAGES pages. `total` is read again on each page.
    """
    items: list[dict] = []
    offset = 0
    for _ in range(MAX_PAGES):
        page = await client.json(
            "GET", f"/businesses/{path_id(application.businessId)}/transactions",
            params={"from": since, "limit": PAGE_SIZE, "offset": offset},
        )
        if not isinstance(page, dict) or "total" not in page or not isinstance(page.get("items"), list):
            raise LoanApiError("The transaction history came back in a shape this server does not read.")
        total = int(page["total"])
        got = page["items"]
        items.extend(got)
        offset += len(got)
        if offset >= total:
            return items
        if not got:
            raise LoanApiError("The transaction history ended before its stated length.")
    raise LoanApiError("The transaction history is longer than this server will read.")
