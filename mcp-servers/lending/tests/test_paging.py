"""Reading a business's whole history: every page, and never forever."""

import asyncio

import pytest

from ai_lending_mcp_server.outbound.applications import Application
from ai_lending_mcp_server.outbound.businesses import MAX_PAGES, fetch_transactions_of
from ai_lending_mcp_server.outbound.client import LoanApiError
from tests import fakes


def _app():
    return Application(id=fakes.APP, businessId="biz-x", amount=1, termYears=1, status="PAPERS_COMPLETE")


def _rows(n):
    return [{"date": "2026-12-01", "description": "s", "category": "Sales", "amount": 1} for _ in range(n)]


def test_more_than_one_page_is_read_and_summed():
    api = fakes.FakeLoanApi(transactions=_rows(450))
    items = asyncio.run(fetch_transactions_of(api, _app(), "2025-12-16"))
    assert len(items) == 450
    offsets = [c[3]["offset"] for c in api.calls]
    assert offsets == [0, 200, 400]


def test_exactly_one_full_page_stops():
    api = fakes.FakeLoanApi(transactions=_rows(200))
    assert len(asyncio.run(fetch_transactions_of(api, _app(), "2025-12-16"))) == 200
    assert len(api.calls) == 1


def test_the_page_cap_holds():
    api = fakes.FakeLoanApi(transactions=_rows(200 * MAX_PAGES + 1))
    with pytest.raises(LoanApiError):
        asyncio.run(fetch_transactions_of(api, _app(), "2025-12-16"))
    assert len(api.calls) == MAX_PAGES


def test_a_page_with_no_items_while_more_are_promised_stops():
    class Liar:
        calls = 0

        async def json(self, method, path, *, json=None, params=None):
            Liar.calls += 1
            return {"items": [], "total": 999, "limit": 200, "offset": params["offset"]}

    with pytest.raises(LoanApiError):
        asyncio.run(fetch_transactions_of(Liar(), _app(), "2025-12-16"))
    assert Liar.calls == 1


def test_a_page_without_a_total_is_an_error_not_an_empty_history():
    class NoTotal:
        async def json(self, method, path, *, json=None, params=None):
            return {"items": [{"date": "2026-12-01", "description": "s", "category": "Sales", "amount": 1}]}

    with pytest.raises(LoanApiError):
        asyncio.run(fetch_transactions_of(NoTotal(), _app(), "2025-12-16"))
