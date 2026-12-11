"""The get_document tool: only this application's papers, only in the right status, cached."""

import asyncio
from types import SimpleNamespace

import pytest
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from ai_lending_mcp_server.outbound.client import LoanApiError
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import documents as documents_tool

from tests import pdfs
from tests.conftest import bearer

APP = "app-1a2b3c4d"
PAPER = {"id": "doc-aaaaaaaa", "name": "accounts.pdf", "contentType": "application/pdf", "size": 10}


class FakeClient:
    def __init__(self, status="SUBMITTED", files=None, raises=None):
        self.status, self.files, self.raises, self.paths = status, files or {}, raises, []

    async def json(self, method, path, **kw):
        self.paths.append(path)
        return {"id": APP, "businessId": "biz-greenleaf", "amount": 1, "termYears": 1,
                "status": self.status, "documents": [PAPER]}

    async def bytes(self, path, *, limit):
        self.paths.append(path)
        if self.raises:
            raise self.raises
        return self.files[path.rsplit("/", 1)[1]], "application/pdf"


def _tool(client):
    settings = SimpleNamespace(runtime=SimpleNamespace(
        application_claim="application_id", require_application_claim=False, cache_entries=4, conversion_slots=1,
        max_document_bytes=5_000_000, max_pages=30, max_characters=60_000,
    ))
    mcp = MCPServer(name="t")
    documents_tool.register(mcp, settings=settings, client=client, locks=ApplicationLocks())
    return mcp._tool_manager.get_tool("get_document").fn


def _call(fn, document_id, headers=None, application_id=APP):
    ctx = SimpleNamespace(headers=bearer({"application_id": APP}) if headers is None else headers)
    return asyncio.run(fn(ctx, application_id, document_id))


GOOD = pdfs.table_pdf([["Item", "Amount"], ["Revenue", "100"]])


def test_reads_a_paper_of_this_application():
    client = FakeClient(files={"doc-aaaaaaaa": GOOD})
    out = _call(_tool(client), "doc-aaaaaaaa")
    assert out.documentId == "doc-aaaaaaaa" and out.name == "accounts.pdf" and out.pages == 1
    assert "| Revenue | 100 |" in out.markdown
    assert client.paths == [f"/applications/{APP}", f"/applications/{APP}/documents/doc-aaaaaaaa"]


@pytest.mark.parametrize("other", ["doc-bbbbbbbb", "../x", "doc-aaaaaaaa/../../applications/app-deadbeef", ""])
def test_a_paper_that_is_not_in_this_application_is_refused_without_fetching(other):
    client = FakeClient(files={})
    with pytest.raises(ToolError) as err:
        _call(_tool(client), other)
    assert "not one of this application's papers" in str(err.value)
    assert client.paths == [f"/applications/{APP}"]  # the application was read; no paper was fetched


@pytest.mark.parametrize("status", ["PAPERS_COMPLETE", "ANALYSIS", "MANUAL_WORK", "READY_FOR_DECISION", "APPROVED"])
def test_refused_outside_the_papers_stage(status):
    client = FakeClient(status=status, files={"doc-aaaaaaaa": GOOD})
    with pytest.raises(ToolError) as err:
        _call(_tool(client), "doc-aaaaaaaa")
    assert status in str(err.value)
    assert client.paths == [f"/applications/{APP}"]


@pytest.mark.parametrize("status", ["SUBMITTED", "WAITING_FOR_OWNER"])
def test_allowed_while_papers_are_being_read(status):
    out = _call(_tool(FakeClient(status=status, files={"doc-aaaaaaaa": GOOD})), "doc-aaaaaaaa")
    assert out.pages == 1


@pytest.mark.parametrize("bad", ["", "app-1a2b3c4", "../x", "app-1a2b3c4d/../../businesses/b"])
def test_an_invalid_application_id_reads_nothing(bad):
    client = FakeClient(files={"doc-aaaaaaaa": GOOD})
    with pytest.raises(ToolError):
        _call(_tool(client), "doc-aaaaaaaa", application_id=bad)
    assert client.paths == []


def test_a_token_bound_to_another_application_reads_nothing():
    client = FakeClient(files={"doc-aaaaaaaa": GOOD})
    with pytest.raises(ToolError) as err:
        _call(_tool(client), "doc-aaaaaaaa", headers=bearer({"application_id": "app-ffffffff"}))
    assert "different application" in str(err.value) and client.paths == []


def test_an_unbound_call_is_allowed_by_default():
    client = FakeClient(files={"doc-aaaaaaaa": GOOD})
    assert _call(_tool(client), "doc-aaaaaaaa", headers={}).pages == 1


def test_a_second_call_for_the_same_file_does_not_convert_again(monkeypatch):
    calls = []
    real = documents_tool.convert
    monkeypatch.setattr(documents_tool, "convert", lambda *a, **k: calls.append(1) or real(*a, **k))
    fn = _tool(FakeClient(files={"doc-aaaaaaaa": GOOD}))
    _call(fn, "doc-aaaaaaaa")
    _call(fn, "doc-aaaaaaaa")
    assert calls == [1]


def test_an_unreadable_paper_is_reported_as_such_and_remembered(monkeypatch):
    calls = []
    real = documents_tool.convert
    monkeypatch.setattr(documents_tool, "convert", lambda *a, **k: calls.append(1) or real(*a, **k))
    fn = _tool(FakeClient(files={"doc-aaaaaaaa": b"not a pdf"}))
    for _ in range(2):
        with pytest.raises(ToolError) as err:
            _call(fn, "doc-aaaaaaaa")
        assert "not a PDF" in str(err.value) and "unreadable" in str(err.value)
    assert calls == [1]


def test_an_oversized_paper_is_refused():
    fn = _tool(FakeClient(raises=LoanApiError("big", status=413)))
    with pytest.raises(ToolError) as err:
        _call(fn, "doc-aaaaaaaa")
    assert "larger than this tool will read" in str(err.value)


def test_a_loan_system_failure_is_a_plain_refusal():
    fn = _tool(FakeClient(raises=LoanApiError("boom", status=500)))
    with pytest.raises(ToolError) as err:
        _call(fn, "doc-aaaaaaaa")
    assert "Nothing was changed" in str(err.value)
