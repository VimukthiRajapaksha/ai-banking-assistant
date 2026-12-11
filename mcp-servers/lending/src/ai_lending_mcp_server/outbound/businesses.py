"""Reading the business behind an application.

There is deliberately no function here that takes a business id from anywhere
but a fetched application: the id is never a claim and never tool input.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from ai_lending_mcp_server.outbound.applications import Application
from ai_lending_mcp_server.outbound.client import GatewayClient, path_id


class Business(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    name: str
    customerSince: str
    watchListMatch: bool = False


async def fetch_business_of(client: GatewayClient, application: Application) -> Business:
    data = await client.json("GET", f"/businesses/{path_id(application.businessId)}")
    return Business.model_validate(data)
