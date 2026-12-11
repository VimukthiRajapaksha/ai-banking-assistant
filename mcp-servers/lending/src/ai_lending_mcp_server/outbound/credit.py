"""The bank's credit calculator. Every number a recommendation quotes comes from here."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ai_lending_mcp_server.outbound.client import GatewayClient


class Assessment(BaseModel):
    model_config = ConfigDict(extra="ignore")

    monthlyRepayment: float
    rate: float
    cashCover: float
    verdict: str
    reasonCodes: list[str] = Field(default_factory=list)


async def assess(client: GatewayClient, *, amount: float, term_years: float, monthly_cash: float) -> Assessment:
    data = await client.json(
        "POST", "/credit/assessment",
        json={"amount": amount, "termYears": term_years, "monthlyCashAvailable": monthly_cash},
    )
    return Assessment.model_validate(data)
