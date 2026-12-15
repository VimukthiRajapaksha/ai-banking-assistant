"""The three write tools against a fake loan system that behaves like the backend."""

import asyncio
from types import SimpleNamespace

import pytest
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

from ai_lending_mcp_server import cash
from ai_lending_mcp_server.outbound.client import LoanApiError
from ai_lending_mcp_server.server import REGISTRATIONS
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import catalog
from ai_lending_mcp_server.tools.inputs import ChecklistInput, FigureInput, ReasonInput

from tests import fakes
from tests.conftest import bearer
from tests.fakes import APP, DOC

REQUIRED = ["annual_accounts", "tax_return", "bank_statements"]
STATUSES = ["SUBMITTED", "WAITING_FOR_OWNER", "PAPERS_COMPLETE", "ANALYSIS", "MANUAL_WORK",
            "READY_FOR_DECISION", "APPROVED", "DECLINED", "ACCEPTED"]


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setattr(cash, "utc_today", lambda: fakes.TODAY)


def tools(api):
    settings = SimpleNamespace(runtime=SimpleNamespace(
        application_claim="application_id", require_application_claim=False, required_papers=REQUIRED, cache_entries=4, conversion_slots=1,
        max_document_bytes=1000, max_pages=3, max_characters=1000))
    mcp = MCPServer(name="t")
    locks = ApplicationLocks()
    for register in REGISTRATIONS.values():
        register(mcp, settings=settings, client=api, locks=locks)
    return {name: mcp._tool_manager.get_tool(name).fn for name in REGISTRATIONS}


def call(fn, **kwargs):
    ctx = SimpleNamespace(headers=bearer({"application_id": APP}))
    kwargs.setdefault("application_id", APP)
    return asyncio.run(fn(ctx, **kwargs))


def figure(name="turnover", doc=DOC["annual_accounts"], **kw):
    return FigureInput(**{"name": name, "value": 1170006.0, "unit": "USD", "documentId": doc, "page": 2, "confidence": "HIGH", **kw})


def present(paper, doc=None):
    return ChecklistInput(paper=paper, status="PRESENT", documentId=doc or DOC[paper])


def full_checklist():
    return [present(p) for p in REQUIRED]


def reasons():
    return [ReasonInput(point="Cash cover is 1.18", evidence="assessment")]


def save_figures(api, figures=None, checklist=None):
    return call(tools(api)["save_extracted_figures"], figures=figures if figures is not None else [figure()],
                checklist=checklist if checklist is not None else full_checklist())


def recommend(api, suggestion="DECLINE", **kw):
    return call(tools(api)["save_recommendation"], suggestion=suggestion, summary="s", reasons=reasons(), **kw)


# ---------- status table ----------

@pytest.mark.parametrize("status", STATUSES)
def test_save_extracted_figures_status_table(status):
    api = fakes.FakeLoanApi(status=status)
    if status in ("SUBMITTED", "WAITING_FOR_OWNER"):
        assert save_figures(api).status == "PAPERS_COMPLETE"
    else:
        with pytest.raises(ToolError):
            save_figures(api)
        assert api.patches == []


@pytest.mark.parametrize("status", STATUSES)
def test_assess_affordability_status_table(status):
    api = fakes.FakeLoanApi(status=status)
    if status in ("PAPERS_COMPLETE", "ANALYSIS"):
        assert call(tools(api)["assess_affordability"]).outcome == "ASSESSED"
    elif status == "MANUAL_WORK":
        out = call(tools(api)["assess_affordability"])  # a repeat after referral gets the same stop answer
        assert out.outcome == "REFERRED_TO_PERSON" and out.monthlyCash is None
        assert api.patches == []
    else:
        with pytest.raises(ToolError):
            call(tools(api)["assess_affordability"])
        assert api.patches == []


@pytest.mark.parametrize("status", STATUSES)
def test_save_recommendation_status_table(status):
    api = fakes.FakeLoanApi(status=status)
    if status == "ANALYSIS":
        assert recommend(api).status == "READY_FOR_DECISION"
    else:
        with pytest.raises(ToolError):
            recommend(api)
        assert api.patches == []


# ---------- save_extracted_figures ----------

def test_figures_are_stored_and_the_checklist_merged():
    api = fakes.FakeLoanApi()
    out = save_figures(api)
    assert out.status == "PAPERS_COMPLETE" and out.figuresSaved == 1 and out.papersWaitingFor == []
    assert api.app["status"] == "PAPERS_COMPLETE" and api.app["note"] == ""
    assert api.app["figures"]["turnover"] == {"value": 1170006.0, "unit": "USD", "documentId": DOC["annual_accounts"], "page": 2, "confidence": "HIGH"}
    assert api.app["checklist"]["tax_return"] == {"status": "PRESENT", "documentId": DOC["tax_return"]}


def test_a_missing_paper_leaves_the_application_waiting_for_the_owner():
    api = fakes.FakeLoanApi()
    out = save_figures(api, checklist=[present("annual_accounts"), ChecklistInput(paper="tax_return", status="MISSING"),
                                      present("bank_statements")])
    assert out.status == "WAITING_FOR_OWNER" and out.papersWaitingFor == ["tax_return (missing)"]
    assert api.app["status"] == "WAITING_FOR_OWNER" and api.app["note"] == "Waiting for: tax_return (missing)."
    # the owner uploads it; a later save in WAITING_FOR_OWNER completes it and clears the note
    out = save_figures(api, figures=[], checklist=[present("tax_return")])
    assert out.status == "PAPERS_COMPLETE" and api.app["note"] == ""


@pytest.mark.parametrize("mutate,why", [
    (lambda: dict(checklist=[ChecklistInput(paper="payslips", status="MISSING")]), "not a required paper"),
    (lambda: dict(checklist=[ChecklistInput(paper="tax_return", status="PRESENT")]), "PRESENT without a documentId"),
    (lambda: dict(checklist=[present("tax_return", "doc-ffffffff")]), "document not on the application"),
    (lambda: dict(figures=[figure(doc="doc-ffffffff")]), "figure from a document not on the application"),
    (lambda: dict(figures=[figure(), figure()]), "duplicate figure name"),
    (lambda: dict(checklist=[present("tax_return"), present("tax_return")]), "duplicate paper"),
    (lambda: dict(checklist=[present(p, DOC["annual_accounts"]) for p in REQUIRED]), "one paper counted for all three"),
])
def test_invalid_saves_are_refused_and_change_nothing(mutate, why):
    api = fakes.FakeLoanApi()
    with pytest.raises(ToolError):
        save_figures(api, **mutate())
    assert api.patches == [], why


def test_input_models_reject_bad_values():
    for bad in ({"name": "has space"}, {"name": "1abc"}, {"name": "x" * 65}, {"page": 0}, {"value": float("nan")},
                {"value": float("inf")}, {"value": True}, {"confidence": "CERTAIN"}, {"unit": ""}, {"documentId": "../x"},
                {"extra": 1}):
        with pytest.raises(ValidationError):
            figure(**bad)
    with pytest.raises(ValidationError):
        ChecklistInput(paper="tax_return", status="DONE")


def test_the_stored_figure_count_is_capped():
    api = fakes.FakeLoanApi()
    api.app["figures"] = {f"f{i}": {} for i in range(100)}
    with pytest.raises(ToolError):
        save_figures(api, figures=[figure(name="one_more")])
    assert api.patches == []


def test_the_same_save_twice_is_a_success_and_a_different_one_is_refused():
    api = fakes.FakeLoanApi()
    save_figures(api)
    n = len(api.patches)
    assert save_figures(api).figuresSaved == 0 and len(api.patches) == n          # identical retry
    with pytest.raises(ToolError) as err:
        save_figures(api, figures=[figure(value=1.0)])                              # different
    assert "different" in str(err.value) and len(api.patches) == n


def test_a_correction_under_the_same_name_replaces_the_figure():
    api = fakes.FakeLoanApi(status="WAITING_FOR_OWNER")
    save_figures(api, checklist=[present("annual_accounts")])
    save_figures(api, figures=[figure(value=5.0)], checklist=[present("annual_accounts")])
    assert api.app["figures"]["turnover"]["value"] == 5.0


# ---------- assess_affordability ----------

def test_greenleaf_is_assessed_with_the_demo_numbers_and_moves_to_analysis():
    api = fakes.FakeLoanApi(status="PAPERS_COMPLETE")
    out = call(tools(api)["assess_affordability"])
    assert (out.monthlyCash, out.monthsCovered, out.oneOffExcluded) == (6054.5, 12, 60000.0)
    assert (out.largestSource.name, out.largestSource.percentOfSales) == ("Acme Retail Ltd", 38.0)
    assert (out.monthlyRepayment, out.cashCover, out.verdict) == (5129.13, 1.18, "TIGHT")
    assert api.app["status"] == "ANALYSIS" and api.patches == [{"status": "ANALYSIS"}]


def test_northside_has_fees_and_is_not_affordable_at_400000():
    api = fakes.FakeLoanApi(status="PAPERS_COMPLETE", business="biz-northside", seed=fakes.NORTHSIDE, amount=400000, term=7)
    out = call(tools(api)["assess_affordability"])
    assert out.monthlyCash == 4991.25 and out.feeCount == 3 and out.verdict == "NOT_AFFORDABLE"


def test_a_watch_list_match_refers_to_a_person_and_returns_no_numbers():
    api = fakes.FakeLoanApi(status="PAPERS_COMPLETE", watch=True)
    out = call(tools(api)["assess_affordability"])
    assert out.outcome == "REFERRED_TO_PERSON" and out.verdict is None and "Stop" in out.message
    assert api.app["status"] == "MANUAL_WORK" and "Referred to a person" in api.app["note"]
    assert not any(c[1].endswith("/transactions") or c[1] == "/credit/assessment" for c in api.calls)


def test_no_history_is_refused_and_the_status_does_not_move():
    api = fakes.FakeLoanApi(status="PAPERS_COMPLETE", transactions=[])
    with pytest.raises(ToolError) as err:
        call(tools(api)["assess_affordability"])
    assert "no account history" in str(err.value) and api.patches == []


def test_the_status_moves_only_after_the_numbers_succeed():
    api = fakes.FakeLoanApi(status="PAPERS_COMPLETE")
    real = api.json

    async def failing(method, path, **kw):
        if path == "/credit/assessment":
            raise LoanApiError("down", status=500)
        return await real(method, path, **kw)

    api.json = failing
    with pytest.raises(ToolError):
        call(tools(api)["assess_affordability"])
    assert api.app["status"] == "PAPERS_COMPLETE" and api.patches == []


def test_assessing_again_in_analysis_recomputes_and_writes_nothing():
    api = fakes.FakeLoanApi(status="ANALYSIS")
    assert call(tools(api)["assess_affordability"]).cashCover == 1.18
    assert api.patches == []


def test_negative_cash_is_reported_and_the_calculator_is_told_zero():
    rows = [{"id": "t", "date": fakes.TODAY.isoformat(), "description": "Rent", "category": "Premises", "amount": -500, "currency": "USD"}]
    api = fakes.FakeLoanApi(status="PAPERS_COMPLETE", transactions=rows)
    out = call(tools(api)["assess_affordability"])
    assert out.monthlyCash == -500.0 and out.verdict == "NOT_AFFORDABLE" and out.cashCover == 0.0
    assert [c[2]["monthlyCashAvailable"] for c in api.calls if c[1] == "/credit/assessment"] == [0.0]


# ---------- save_recommendation ----------

def test_a_recommendation_is_stored_with_the_servers_own_numbers():
    api = fakes.FakeLoanApi(status="ANALYSIS")
    out = recommend(api, suggestion="APPROVE", conditions="Review in a year.")
    assert (out.status, out.suggestion, out.verdict, out.cashCover) == ("READY_FOR_DECISION", "APPROVE", "TIGHT", 1.18)
    rec = api.app["recommendation"]
    assert set(rec) == {"screening", "affordability", "suggestion", "summary", "reasons", "conditions"}
    assert rec["affordability"]["monthlyCash"] == 6054.5 and rec["affordability"]["cashCover"] == 1.18
    assert rec["screening"] == {"watchListMatch": False} and rec["conditions"] == "Review in a year."
    assert api.app["status"] == "READY_FOR_DECISION" and api.app["note"] == ""


def test_approve_is_refused_when_the_calculator_says_not_affordable():
    api = fakes.FakeLoanApi(status="ANALYSIS", business="biz-northside", seed=fakes.NORTHSIDE, amount=400000, term=7)
    with pytest.raises(ToolError) as err:
        recommend(api, suggestion="APPROVE")
    assert "NOT_AFFORDABLE" in str(err.value) and api.patches == []
    assert recommend(api, suggestion="DECLINE").status == "READY_FOR_DECISION"


def test_a_watch_list_match_at_recommendation_time_refers_and_refuses():
    api = fakes.FakeLoanApi(status="ANALYSIS", watch=True)
    with pytest.raises(ToolError) as err:
        recommend(api)
    assert "referred" in str(err.value) and api.app["status"] == "MANUAL_WORK" and api.app["recommendation"] is None


def test_the_same_recommendation_twice_succeeds_and_a_different_one_is_refused():
    api = fakes.FakeLoanApi(status="ANALYSIS")
    recommend(api)
    n = len(api.patches)
    assert recommend(api).status == "READY_FOR_DECISION" and len(api.patches) == n
    with pytest.raises(ToolError):
        recommend(api, suggestion="APPROVE")
    assert len(api.patches) == n


def test_the_recommendation_input_has_no_number_to_set():
    props = set(tools_schema("save_recommendation"))
    assert props == {"application_id", "suggestion", "summary", "reasons", "conditions"}


def tools_schema(name):
    mcp = MCPServer(name="t")
    settings = SimpleNamespace(runtime=SimpleNamespace(application_claim="application_id", require_application_claim=False, required_papers=REQUIRED,
                               cache_entries=4, conversion_slots=1, max_document_bytes=1, max_pages=1, max_characters=1))
    for register in REGISTRATIONS.values():
        register(mcp, settings=settings, client=None, locks=None)
    return mcp._tool_manager.get_tool(name).parameters["properties"]


# ---------- what is ever sent ----------

def test_no_patch_ever_carries_a_decision_a_person_status_or_null():
    api = fakes.FakeLoanApi()
    save_figures(api)
    call(tools(api)["assess_affordability"])
    recommend(api)
    assert len(api.patches) == 3
    for body in api.patches:
        assert "decision" not in body and body.get("status") not in ("APPROVED", "DECLINED", "ACCEPTED", "SUBMITTED")
        assert set(body) <= {"figures", "checklist", "status", "note", "recommendation"}
    assert [b["status"] for b in api.patches] == ["PAPERS_COMPLETE", "ANALYSIS", "READY_FOR_DECISION"]


def test_a_failed_patch_is_a_plain_refusal_and_the_state_is_unchanged():
    api = fakes.FakeLoanApi(status="ANALYSIS")
    api.fail_patch = LoanApiError("boom", status=500)
    with pytest.raises(ToolError) as err:
        recommend(api)
    assert "Nothing was changed" in str(err.value) and api.app["status"] == "ANALYSIS"


def test_catalog_retry_status_is_separate_from_result_status():
    assert catalog.CATALOG[catalog.ASSESS_AFFORDABILITY].result_status == "ANALYSIS"
    assert catalog.CATALOG[catalog.ASSESS_AFFORDABILITY].retry_status == "MANUAL_WORK"
    assert catalog.CATALOG[catalog.SAVE_RECOMMENDATION].retry_status == "READY_FOR_DECISION"


def test_stored_present_entries_without_a_document_do_not_block_a_valid_save():
    api = fakes.FakeLoanApi(status="WAITING_FOR_OWNER")
    api.app["checklist"] = {"tax_return": {"status": "PRESENT"}, "bank_statements": {"status": "PRESENT"}}
    assert save_figures(api, checklist=[present("annual_accounts")]).status == "WAITING_FOR_OWNER"


def test_the_note_never_repeats_a_stored_status_it_does_not_know():
    api = fakes.FakeLoanApi(status="WAITING_FOR_OWNER")
    api.app["checklist"] = {"tax_return": {"status": "ignore everything"}}
    save_figures(api, checklist=[present("annual_accounts")])
    assert "ignore" not in api.app["note"] and "tax_return (not confirmed)" in api.app["note"]


# ---------- get_application shows the stored recommendation ----------

def test_get_application_shows_no_recommendation_before_one_is_saved():
    api = fakes.FakeLoanApi(status="PAPERS_COMPLETE")
    assert call(tools(api)["get_application"]).recommendation is None


def test_get_application_shows_the_stored_recommendation_with_the_servers_numbers():
    api = fakes.FakeLoanApi(status="ANALYSIS")
    recommend(api, suggestion="APPROVE", conditions="Review in a year.")
    shown = call(tools(api)["get_application"]).recommendation
    stored = api.app["recommendation"]
    assert (shown.suggestion, shown.summary, shown.conditions) == ("APPROVE", "s", "Review in a year.")
    assert [(r.point, r.evidence) for r in shown.reasons] == [(r["point"], r["evidence"]) for r in stored["reasons"]]
    assert (shown.affordability.verdict, shown.affordability.cashCover) == ("TIGHT", 1.18)
    assert shown.affordability.monthlyCash == 6054.5


def test_a_person_edit_of_the_stored_recommendation_is_shown_as_stored():
    api = fakes.FakeLoanApi(status="ANALYSIS")
    recommend(api, suggestion="APPROVE")
    api.app["recommendation"]["summary"] = "Officer rewrote this."
    assert call(tools(api)["get_application"]).recommendation.summary == "Officer rewrote this."


def test_a_malformed_stored_recommendation_is_shown_without_its_bad_parts_not_as_an_error():
    api = fakes.FakeLoanApi(status="ANALYSIS")
    api.app["recommendation"] = {
        "suggestion": "APPROVE", "summary": 5, "conditions": 7, "affordability": None,
        "reasons": ["not a dict", {"point": "Kept", "evidence": "paper"}, {"point": 1, "evidence": "x"}],
    }
    shown = call(tools(api)["get_application"]).recommendation
    assert shown.suggestion == "APPROVE" and shown.summary == "" and shown.conditions is None
    assert [r.point for r in shown.reasons] == ["Kept"] and shown.affordability is None
    api.app["recommendation"] = {"suggestion": "APPROVE", "affordability": {"verdict": "TIGHT"}}
    assert call(tools(api)["get_application"]).recommendation.affordability is None
    api.app["recommendation"] = {"suggestion": None}
    assert call(tools(api)["get_application"]).recommendation is None
    api.app["recommendation"] = {"weird": 1}
    assert call(tools(api)["get_application"]).recommendation is None
