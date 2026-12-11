"""A stand-in for the loan system that behaves like the real backend where it matters:
PATCH merges `figures`/`checklist`/`recommendation` one level deep, refuses null, and
refuses a decision without the decide scope; transactions are paged newest first;
the calculator is the backend's formula."""

from __future__ import annotations

import copy
from datetime import date, timedelta

from ai_lending_mcp_server.outbound.client import LoanApiError

APP = "app-1a2b3c4d"
DOC = {"annual_accounts": "doc-aaaaaaa1", "tax_return": "doc-aaaaaaa2", "bank_statements": "doc-aaaaaaa3"}
TODAY = date(2026, 12, 11)


def monthly(months, items):
    out = []
    for block in range(months):
        for it in items:
            amount = it["amount"]
            if it.get("dip") and block == it["dip"]["block"]:
                amount = round(amount * it["dip"]["factor"])
            out.append({"days": block * 30 + it["day"], "description": it["description"],
                        "category": it["category"], "amount": amount})
    return out


DIP = {"block": 11, "factor": 0.75}
GREENLEAF = monthly(12, [
    {"day": 3, "description": "Acme Retail Ltd", "category": "Sales", "amount": 37839, "dip": DIP},
    {"day": 9, "description": "Brightside Grocers", "category": "Sales", "amount": 33500, "dip": DIP},
    {"day": 18, "description": "Delta Foods Co", "category": "Sales", "amount": 28236, "dip": DIP},
    {"day": 1, "description": "Rent", "category": "Premises", "amount": -9500},
    {"day": 12, "description": "Supplies", "category": "Materials", "amount": -39946},
    {"day": 25, "description": "Payroll", "category": "Staff", "amount": -42000},
]) + [{"days": 8 * 30 + 14, "description": "Equipment sale: old press", "category": "One-off", "amount": 60000}]
NORTHSIDE = monthly(12, [
    {"day": 4, "description": "Printworks Ltd", "category": "Sales", "amount": 34000},
    {"day": 10, "description": "Metro Media", "category": "Sales", "amount": 26000},
    {"day": 20, "description": "Local Council", "category": "Sales", "amount": 20000},
    {"day": 1, "description": "Rent", "category": "Premises", "amount": -7000},
    {"day": 14, "description": "Supplies", "category": "Materials", "amount": -32000},
    {"day": 26, "description": "Payroll", "category": "Staff", "amount": -36000},
]) + [{"days": d * 30 + 27, "description": "Overdraft fee", "category": "Fees", "amount": -35} for d in (1, 2, 4)]


def resolve(seed, today=TODAY):
    rows = [{"id": f"t{i}", "date": (today - timedelta(days=t["days"])).isoformat(), "description": t["description"],
             "category": t["category"], "amount": t["amount"], "currency": "USD"} for i, t in enumerate(seed)]
    return sorted(rows, key=lambda r: r["date"], reverse=True)


def calculator(amount, term_years, cash):
    rate = 0.085 / 12
    months = term_years * 12
    repayment = amount * rate / (1 - (1 + rate) ** -months)
    cover = round(cash / repayment, 2)
    verdict, codes = "COMFORTABLE", []
    if cover < 1.1:
        verdict, codes = "NOT_AFFORDABLE", ["CASH_COVER_BELOW_1_1"]
    elif cover < 1.5:
        verdict = "TIGHT"
    return {"monthlyRepayment": round(repayment, 2), "rate": 0.085, "cashCover": cover, "verdict": verdict, "reasonCodes": codes}


class FakeLoanApi:
    """Records every call as (method, path, body)."""

    def __init__(self, *, status="SUBMITTED", business="biz-greenleaf", seed=None, watch=False,
                 amount=250000, term=5, transactions=None, today=TODAY):
        self.app = {
            "id": APP, "businessId": business, "amount": amount, "termYears": term, "purpose": "Equipment",
            "description": None, "consent": {"accounting": True, "transactions": True}, "status": status,
            "documents": [{"id": d, "name": f"{n}.pdf", "contentType": "application/pdf", "size": 100} for n, d in DOC.items()],
            "checklist": {}, "figures": {}, "recommendation": None, "decision": None, "note": None,
        }
        self.transactions = transactions if transactions is not None else resolve(seed or GREENLEAF, today)
        self.watch = watch
        self.calls: list[tuple] = []
        self.fail_patch: LoanApiError | None = None

    async def json(self, method, path, *, json=None, params=None):
        self.calls.append((method, path, copy.deepcopy(json), params))
        if path == f"/applications/{APP}" and method == "GET":
            return copy.deepcopy(self.app)
        if path == f"/applications/{APP}" and method == "PATCH":
            if self.fail_patch:
                raise self.fail_patch
            return self._patch(json)
        if path.startswith("/businesses/") and path.endswith("/transactions"):
            frm = params["from"]
            rows = [t for t in self.transactions if t["date"] >= frm]
            offset, limit = params["offset"], min(params["limit"], 200)
            return {"items": rows[offset: offset + limit], "total": len(rows), "limit": limit, "offset": offset}
        if path.startswith("/businesses/"):
            return {"id": self.app["businessId"], "name": "Test Ltd", "customerSince": "2019-03-14", "watchListMatch": self.watch}
        if path == "/credit/assessment" and method == "POST":
            if json["monthlyCashAvailable"] < 0:
                raise LoanApiError("400", status=400)
            return calculator(json["amount"], json["termYears"], json["monthlyCashAvailable"])
        raise AssertionError(f"unexpected call {method} {path}")

    def _patch(self, body):
        def has_null(v):
            return v is None or (isinstance(v, dict) and any(has_null(x) for x in v.values())) or (
                isinstance(v, list) and any(has_null(x) for x in v))
        if has_null(body):
            raise LoanApiError("null is not allowed", status=400)
        if body.get("status") in ("APPROVED", "DECLINED") or "decision" in body:
            raise LoanApiError("needs the decide scope", status=403)
        allowed = {"amount", "termYears", "purpose", "description", "status", "note", "checklist", "figures", "recommendation", "decision", "documents"}
        if set(body) - allowed:
            raise LoanApiError("cannot be changed", status=400)
        for k, v in body.items():
            if k in ("checklist", "figures", "recommendation", "decision"):
                self.app[k] = {**(self.app[k] or {}), **v}
            else:
                self.app[k] = v
        return copy.deepcopy(self.app)

    @property
    def patches(self):
        return [c[2] for c in self.calls if c[0] == "PATCH"]
