"""The application pass and the guard: a call is about one application, or it is refused."""

import asyncio
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from ai_lending_mcp_server.inbound.application_pass import PassError, read_pass
from ai_lending_mcp_server.outbound.applications import Application
from ai_lending_mcp_server.outbound.client import LoanApiError
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import catalog, guard

from tests.conftest import b64, bearer, make_token

CLAIM = "application_id"
APP = "app-1a2b3c4d"


class Headers:
    """Like Starlette's Headers: case-insensitive, with getlist."""

    def __init__(self, *pairs):
        self._pairs = [(k.lower(), v) for k, v in pairs]

    def get(self, key, default=None):
        for k, v in self._pairs:
            if k == key.lower():
                return v
        return default

    def getlist(self, key):
        return [v for k, v in self._pairs if k == key.lower()]


def test_reads_the_claim_from_the_forwarded_token():
    assert read_pass(bearer({CLAIM: APP}), CLAIM) == APP


def test_scheme_is_case_insensitive():
    token = make_token({CLAIM: APP})
    assert read_pass({"authorization": f"bEaReR {token}"}, CLAIM) == APP


@pytest.mark.parametrize("headers", [None, {}, {"authorization": ""}, {"authorization": "Bearer"},
                                      {"authorization": "Basic abc"}])
def test_missing_or_unusable_header_is_refused(headers):
    with pytest.raises(PassError):
        read_pass(headers, CLAIM)


def test_two_authorization_headers_are_refused():
    token = make_token({CLAIM: APP})
    headers = Headers(("Authorization", f"Bearer {token}"), ("authorization", f"Bearer {token}"))
    with pytest.raises(PassError):
        read_pass(headers, CLAIM)


@pytest.mark.parametrize("claims", [
    {}, {CLAIM: ""}, {CLAIM: 5}, {CLAIM: None}, {CLAIM: ["app-1a2b3c4d"]},
    {CLAIM: "x/../../businesses/biz-northside"},   # path injection
    {CLAIM: "app-1a2b3c4d/documents"},
    {CLAIM: "app-1a2b3c4d?x=1"},
    {CLAIM: "app-1A2B3C4D"},                       # not the backend's format
    {CLAIM: "app-1a2b3c4"},
    {CLAIM: "app-1a2b3c4d\n"},
    {CLAIM: "a" * 5000},
])
def test_a_claim_that_is_not_an_application_id_is_refused(claims):
    with pytest.raises(PassError):
        read_pass(bearer(claims), CLAIM)


def test_a_token_that_is_not_a_signed_jwt_is_refused():
    jwe = ".".join(["a", "b", "c", "d", "e"])
    for token in (jwe, "not-a-token", "a.b", f"x.{b64([1, 2])}.y", "x.!!!.y"):
        with pytest.raises(PassError):
            read_pass({"authorization": f"Bearer {token}"}, CLAIM)


def test_the_pass_error_does_not_echo_the_header():
    secret = make_token({CLAIM: "bad-value-xyz"})
    with pytest.raises(PassError) as err:
        read_pass({"authorization": f"Bearer {secret}"}, CLAIM)
    assert "bad-value-xyz" not in str(err.value) and secret not in str(err.value)


def _app(status):
    return Application(id=APP, businessId="biz-greenleaf", amount=1.0, termYears=1.0, status=status)


def _ctx(headers):
    return SimpleNamespace(headers=headers)


def _run(coro):
    return asyncio.run(coro)


def _enter(tool, status, headers, locks=None, fetch=None):
    async def go():
        async def default_fetch(application_id):
            return _app(status)

        async with guard.guarded(
            _ctx(headers), tool, claim=CLAIM, locks=locks or ApplicationLocks(), fetch=fetch or default_fetch
        ) as cleared:
            return cleared

    return _run(go())


@pytest.mark.parametrize("status", ["SUBMITTED", "ANALYSIS", "MANUAL_WORK", "READY_FOR_DECISION", "APPROVED"])
def test_get_application_works_in_any_status(status):
    assert _enter(catalog.GET_APPLICATION, status, bearer({CLAIM: APP})).application.status == status


@pytest.mark.parametrize("status,allowed", [
    ("SUBMITTED", False), ("WAITING_FOR_OWNER", False), ("PAPERS_COMPLETE", True), ("ANALYSIS", True),
    ("MANUAL_WORK", False), ("READY_FOR_DECISION", False), ("APPROVED", False), ("DECLINED", False),
])
def test_get_business_status_table(status, allowed):
    if allowed:
        assert _enter(catalog.GET_BUSINESS, status, bearer({CLAIM: APP})).application_id == APP
    else:
        with pytest.raises(ToolError) as err:
            _enter(catalog.GET_BUSINESS, status, bearer({CLAIM: APP}))
        assert status in str(err.value)


def test_a_call_without_a_pass_never_fetches():
    called = []

    async def fetch(application_id):
        called.append(application_id)
        return _app("ANALYSIS")

    with pytest.raises(ToolError):
        _enter(catalog.GET_APPLICATION, "ANALYSIS", {}, fetch=fetch)
    assert called == []


def test_the_fetch_uses_the_id_from_the_pass():
    seen = []

    async def fetch(application_id):
        seen.append(application_id)
        return _app("ANALYSIS")

    _enter(catalog.GET_APPLICATION, "ANALYSIS", bearer({CLAIM: APP}), fetch=fetch)
    assert seen == [APP]


def test_a_missing_application_becomes_a_plain_refusal():
    async def fetch(application_id):
        raise LoanApiError("nope", status=404)

    with pytest.raises(ToolError) as err:
        _enter(catalog.GET_APPLICATION, "ANALYSIS", bearer({CLAIM: APP}), fetch=fetch)
    assert "no record" in str(err.value)


def test_a_write_tool_holds_the_lock_while_it_fetches():
    """The lock is taken before the application is read, so read, check and write cannot interleave."""
    locks = ApplicationLocks()
    observed = []

    async def fetch(application_id):
        observed.append(locks.for_application(application_id).locked())
        return _app("ANALYSIS")

    _enter(catalog.SAVE_RECOMMENDATION, "ANALYSIS", bearer({CLAIM: APP}), locks=locks, fetch=fetch)
    _enter(catalog.GET_APPLICATION, "ANALYSIS", bearer({CLAIM: APP}), locks=locks, fetch=fetch)
    assert observed == [True, False]


def test_every_write_tool_holds_the_lock_and_names_its_result_status():
    for name, rule in catalog.CATALOG.items():
        assert rule.writes == (rule.result_status is not None), name


def test_a_deeply_nested_payload_is_refused_not_crashed():
    deep = "[" * 100_000
    import base64

    segment = base64.urlsafe_b64encode(deep.encode()).decode().rstrip("=")
    with pytest.raises(PassError):
        read_pass({"authorization": f"Bearer x.{segment}.y"}, CLAIM)
