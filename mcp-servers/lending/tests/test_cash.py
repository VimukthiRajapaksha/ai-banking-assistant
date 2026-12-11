"""The monthly cash rule, on the seed shapes and on edge cases."""

from datetime import date
from decimal import Decimal

import pytest

from ai_lending_mcp_server import cash
from tests import fakes

TODAY = fakes.TODAY


def _summary(seed):
    return cash.summarise(fakes.resolve(seed), TODAY)


def test_greenleaf_seed_numbers():
    s = _summary(fakes.GREENLEAF)
    assert s.monthly_cash == Decimal("6054.50")
    assert s.months_covered == 12
    assert s.one_off_excluded == Decimal("60000.00")
    assert s.largest_source == "Acme Retail Ltd" and s.largest_source_percent == Decimal("38.0")
    assert s.fee_count == 0


def test_northside_seed_numbers():
    s = _summary(fakes.NORTHSIDE)
    assert s.monthly_cash == Decimal("4991.25") and s.fee_count == 3 and s.months_covered == 12


def test_the_calculator_cover_for_greenleaf_matches_the_demo():
    s = _summary(fakes.GREENLEAF)
    five = fakes.calculator(250000, 5, cash.for_calculator(s))
    seven = fakes.calculator(250000, 7, cash.for_calculator(s))
    assert (five["monthlyRepayment"], five["cashCover"]) == (5129.13, 1.18)
    assert (seven["monthlyRepayment"], seven["cashCover"]) == (3959.12, 1.53)


def test_the_window_is_360_days():
    assert cash.window_start(date(2026, 12, 11)) == date(2025, 12, 16)


def test_negative_cash_is_reported_but_sent_to_the_calculator_as_zero():
    rows = [{"date": TODAY.isoformat(), "description": "Rent", "category": "Premises", "amount": -500}]
    s = cash.summarise(rows, TODAY)
    assert s.monthly_cash == Decimal("-500.00") and cash.for_calculator(s) == 0.0


def test_no_history_is_refused():
    with pytest.raises(cash.NoHistory):
        cash.summarise([], TODAY)


def test_a_single_day_history_counts_as_one_month():
    rows = [{"date": TODAY.isoformat(), "description": "Acme", "category": "Sales", "amount": 1000}]
    assert cash.summarise(rows, TODAY).months_covered == 1


@pytest.mark.parametrize("days,months", [(0, 1), (1, 1), (30, 1), (31, 2), (75, 3), (355, 12), (360, 12), (400, 12)])
def test_months_covered(days, months):
    from datetime import timedelta
    rows = [{"date": (TODAY - timedelta(days=days)).isoformat(), "description": "x", "category": "Sales", "amount": 1}]
    assert cash.summarise(rows, TODAY).months_covered == months


def test_rounding_is_half_up_in_cents():
    from datetime import timedelta
    rows = [{"date": (TODAY - timedelta(days=75)).isoformat(), "description": "x", "category": "Sales", "amount": "0.05"}]
    assert cash.summarise(rows, TODAY).monthly_cash == Decimal("0.02")  # 0.05 / 3 = 0.01666.. -> 0.02
