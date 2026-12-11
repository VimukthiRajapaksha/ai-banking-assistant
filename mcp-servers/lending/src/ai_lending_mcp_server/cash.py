"""The monthly cash a business has left, from its account history. Pure: no I/O.

This is the server's own definition of "monthly cash": everything that went in
and out over the months the history covers, except one-off items, divided by
the months covered. A real bank would map its own categories to "one-off".
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

ONE_OFF = "One-off"
SALES = "Sales"
FEES = "Fees"
WINDOW_DAYS = 360
CENTS = Decimal("0.01")


class NoHistory(Exception):
    """The business has no transactions to assess."""


def utc_today() -> date:
    return datetime.now(timezone.utc).date()


def window_start(today: date) -> date:
    return today - timedelta(days=WINDOW_DAYS)


@dataclass(frozen=True)
class CashSummary:
    #: May be negative: a business spending more than it earns.
    monthly_cash: Decimal
    months_covered: int
    one_off_excluded: Decimal
    largest_source: str
    largest_source_percent: Decimal
    fee_count: int


def _money(value) -> Decimal:
    return Decimal(str(value))


def summarise(transactions: list[dict], today: date) -> CashSummary:
    if not transactions:
        raise NoHistory()
    earliest = min(date.fromisoformat(t["date"]) for t in transactions)
    days = max(0, (today - earliest).days)
    months = max(1, min(12, math.ceil(days / 30)))

    counted = sum((_money(t["amount"]) for t in transactions if t.get("category") != ONE_OFF), Decimal(0))
    one_off = sum((_money(t["amount"]) for t in transactions if t.get("category") == ONE_OFF), Decimal(0))

    sales: dict[str, Decimal] = {}
    for t in transactions:
        if t.get("category") == SALES:
            sales[t["description"]] = sales.get(t["description"], Decimal(0)) + _money(t["amount"])
    total_sales = sum(sales.values(), Decimal(0))
    if sales and total_sales > 0:
        name, amount = max(sales.items(), key=lambda kv: kv[1])
        share = (amount * 100 / total_sales).quantize(Decimal("0.1"), ROUND_HALF_UP)
    else:
        name, share = "", Decimal("0.0")

    return CashSummary(
        monthly_cash=(counted / months).quantize(CENTS, ROUND_HALF_UP),
        months_covered=months,
        one_off_excluded=one_off.quantize(CENTS, ROUND_HALF_UP),
        largest_source=name,
        largest_source_percent=share,
        fee_count=sum(1 for t in transactions if t.get("category") == FEES),
    )


def for_calculator(summary: CashSummary) -> float:
    """What the calculator is told: never negative (it refuses that). The true figure is reported alongside."""
    return float(max(Decimal(0), summary.monthly_cash))
