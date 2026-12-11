"""One affordability assessment of an application: cash summary plus the calculator.

Shared by assess_affordability and save_recommendation, so a recommendation is
always stored with numbers the server recomputed itself.
"""

from __future__ import annotations

from dataclasses import dataclass

from ai_lending_mcp_server import cash
from ai_lending_mcp_server.outbound.applications import Application
from ai_lending_mcp_server.outbound.businesses import fetch_transactions_of
from ai_lending_mcp_server.outbound.client import GatewayClient
from ai_lending_mcp_server.outbound.credit import Assessment, assess


@dataclass(frozen=True)
class Assessed:
    cash: cash.CashSummary
    assessment: Assessment


async def assess_application(client: GatewayClient, application: Application) -> Assessed:
    today = cash.utc_today()
    transactions = await fetch_transactions_of(client, application, cash.window_start(today).isoformat())
    summary = cash.summarise(transactions, today)  # raises NoHistory
    assessment = await assess(
        client, amount=application.amount, term_years=application.termYears,
        monthly_cash=cash.for_calculator(summary),
    )
    return Assessed(summary, assessment)


def affordability_record(assessed: Assessed) -> dict:
    """The numbers as stored on the application. Floats at two places; never null."""
    c, a = assessed.cash, assessed.assessment
    return {
        "monthlyCash": float(c.monthly_cash),
        "monthsCovered": c.months_covered,
        "oneOffExcluded": float(c.one_off_excluded),
        "largestSource": c.largest_source,
        "largestSourcePercent": float(c.largest_source_percent),
        "feeCount": c.fee_count,
        "monthlyRepayment": a.monthlyRepayment,
        "rate": a.rate,
        "cashCover": a.cashCover,
        "verdict": a.verdict,
        "reasonCodes": list(a.reasonCodes),
    }
