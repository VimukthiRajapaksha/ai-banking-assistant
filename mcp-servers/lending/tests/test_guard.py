"""The application argument, the optional binding to the token's claim, and the guard."""

import asyncio
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider

from ai_lending_mcp_server.inbound.binding import BindingError, caller_identity, check_binding
from ai_lending_mcp_server.outbound.applications import Application
from ai_lending_mcp_server.outbound.client import LoanApiError
from ai_lending_mcp_server.state import ApplicationLocks
from ai_lending_mcp_server.tools import catalog, guard

from tests.conftest import b64, bearer, make_token

CLAIM = "application_id"
APP = "app-1a2b3c4d"
OTHER = "app-ffffffff"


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


# ---------- the optional binding ----------

def test_no_header_is_unbound_and_fine():
    for headers in (None, {}):
        check_binding(headers, CLAIM, APP)


def test_a_token_without_the_claim_is_unbound_and_fine():
    check_binding(bearer({"sub": "agent"}), CLAIM, APP)


def test_an_equal_claim_is_fine():
    check_binding(bearer({CLAIM: APP}), CLAIM, APP)


def test_a_different_claim_is_refused():
    with pytest.raises(BindingError) as err:
        check_binding(bearer({CLAIM: OTHER}), CLAIM, APP)
    assert OTHER not in str(err.value) and APP not in str(err.value)


@pytest.mark.parametrize("value", [5, None, "", ["app-1a2b3c4d"], "x/../../businesses/b", "APP-1A2B3C4D", "app-1a2b3c4d?x=1", "a" * 5000])
def test_a_claim_that_is_present_but_not_an_application_id_is_refused(value):
    with pytest.raises(BindingError) as err:
        check_binding(bearer({CLAIM: value}), CLAIM, APP)
    assert str(value) not in str(err.value) or value in ("", None, 5)


@pytest.mark.parametrize("token", ["opaque-token-value", "a.b.c.d.e", "a.b", f"x.{b64([1, 2])}.y", "x.!!!.y"])
def test_a_token_that_is_not_a_readable_jwt_counts_as_unbound(token):
    check_binding({"authorization": f"Bearer {token}"}, CLAIM, APP)


def test_a_basic_authorization_header_is_unbound():
    check_binding({"authorization": "Basic abc"}, CLAIM, APP)


def test_two_authorization_headers_are_refused():
    token = make_token({CLAIM: APP})
    with pytest.raises(BindingError):
        check_binding(Headers(("Authorization", f"Bearer {token}"), ("authorization", f"Bearer {token}")), CLAIM, APP)


def test_a_deeply_nested_payload_counts_as_unbound_not_a_crash():
    import base64

    segment = base64.urlsafe_b64encode(("[" * 100_000).encode()).decode().rstrip("=")
    check_binding({"authorization": f"Bearer x.{segment}.y"}, CLAIM, APP)


def test_require_turns_a_missing_claim_into_a_refusal():
    for headers in (None, {}, bearer({"sub": "agent"}), {"authorization": "Bearer opaque"}):
        with pytest.raises(BindingError):
            check_binding(headers, CLAIM, APP, require=True)
    check_binding(bearer({CLAIM: APP}), CLAIM, APP, require=True)


def test_the_caller_identity_is_read_for_the_audit_trail_only():
    assert caller_identity(bearer({"azp": "document-agent", "sub": "x"})) == "document-agent"
    assert caller_identity(bearer({"client_id": "c1"})) == "c1"
    assert caller_identity(bearer({"sub": "s1"})) == "s1"
    assert caller_identity(None) is None and caller_identity({"authorization": "Bearer opaque"}) is None
    assert caller_identity(bearer({"azp": 5})) is None


# ---------- the guard ----------

def _app(status):
    return Application(id=APP, businessId="biz-greenleaf", amount=1.0, termYears=1.0, status=status)


def _enter(tool, status, application_id=APP, headers=None, locks=None, fetch=None, require=False):
    async def go():
        async def default_fetch(app_id):
            return _app(status)

        async with guard.guarded(
            SimpleNamespace(headers=headers), tool, application_id=application_id, claim=CLAIM,
            require_claim=require, locks=locks if locks is not None else ApplicationLocks(), fetch=fetch or default_fetch,
        ) as cleared:
            return cleared

    return asyncio.run(go())


@pytest.mark.parametrize("bad", [
    "", "app-1a2b3c4", "app-1a2b3c4d5", "APP-1a2b3c4d", "app-1A2B3C4D", "app-1a2b3c4g", "x/../../businesses/biz-northside",
    "app-1a2b3c4d/documents", "app-1a2b3c4d?x=1", "app-1a2b3c4d\n", " app-1a2b3c4d", "a" * 5000, None, 5, ["app-1a2b3c4d"],
])
def test_an_invalid_application_id_is_refused_before_anything_is_fetched(bad):
    called = []

    async def fetch(app_id):
        called.append(app_id)
        return _app("ANALYSIS")

    with pytest.raises(ToolError) as err:
        _enter(catalog.GET_APPLICATION, "ANALYSIS", application_id=bad, fetch=fetch)
    assert "not a valid loan application id" in str(err.value) and called == []


def test_the_fetch_uses_the_argument():
    seen = []

    async def fetch(app_id):
        seen.append(app_id)
        return _app("ANALYSIS")

    _enter(catalog.GET_APPLICATION, "ANALYSIS", fetch=fetch)
    assert seen == [APP]


def test_a_token_bound_to_another_application_is_refused_without_a_fetch():
    called = []

    async def fetch(app_id):
        called.append(app_id)
        return _app("ANALYSIS")

    with pytest.raises(ToolError) as err:
        _enter(catalog.GET_APPLICATION, "ANALYSIS", headers=bearer({CLAIM: OTHER}), fetch=fetch)
    assert "different application" in str(err.value) and called == []


def test_require_refuses_an_unbound_call():
    with pytest.raises(ToolError):
        _enter(catalog.GET_APPLICATION, "ANALYSIS", require=True)
    assert _enter(catalog.GET_APPLICATION, "ANALYSIS", headers=bearer({CLAIM: APP}), require=True).application_id == APP


@pytest.mark.parametrize("status", ["SUBMITTED", "ANALYSIS", "MANUAL_WORK", "READY_FOR_DECISION", "APPROVED"])
def test_get_application_works_in_any_status(status):
    assert _enter(catalog.GET_APPLICATION, status).application.status == status


@pytest.mark.parametrize("status,allowed", [
    ("SUBMITTED", False), ("WAITING_FOR_OWNER", False), ("PAPERS_COMPLETE", True), ("ANALYSIS", True),
    ("MANUAL_WORK", False), ("READY_FOR_DECISION", False), ("APPROVED", False), ("DECLINED", False),
])
def test_get_business_status_table(status, allowed):
    if allowed:
        assert _enter(catalog.GET_BUSINESS, status).application_id == APP
    else:
        with pytest.raises(ToolError) as err:
            _enter(catalog.GET_BUSINESS, status)
        assert status in str(err.value)


def test_a_missing_application_becomes_a_plain_refusal():
    async def fetch(app_id):
        raise LoanApiError("nope", status=404)

    with pytest.raises(ToolError) as err:
        _enter(catalog.GET_APPLICATION, "ANALYSIS", fetch=fetch)
    assert "no record" in str(err.value)


def test_a_write_tool_holds_the_lock_while_it_fetches():
    locks = ApplicationLocks()
    observed = []

    async def fetch(app_id):
        observed.append(locks.is_held(app_id))
        return _app("ANALYSIS")

    _enter(catalog.SAVE_RECOMMENDATION, "ANALYSIS", locks=locks, fetch=fetch)
    _enter(catalog.GET_APPLICATION, "ANALYSIS", locks=locks, fetch=fetch)
    assert observed == [True, False]


def test_made_up_ids_do_not_grow_the_lock_table():
    locks = ApplicationLocks()

    async def fetch(app_id):
        raise LoanApiError("nope", status=404)

    for i in range(200):
        with pytest.raises(ToolError):
            _enter(catalog.SAVE_RECOMMENDATION, "ANALYSIS", application_id=f"app-{i:08x}", locks=locks, fetch=fetch)
    assert len(locks) == 0


def test_a_lock_entry_lives_while_someone_waits_and_goes_when_the_last_leaves():
    locks = ApplicationLocks()

    async def go():
        order = []

        async def worker(name, hold):
            async with locks.hold(APP):
                order.append(name)
                await asyncio.sleep(hold)

        await asyncio.gather(worker("a", 0.05), worker("b", 0))
        return order

    assert asyncio.run(go()) == ["a", "b"] and len(locks) == 0


def test_every_write_tool_holds_the_lock_and_names_its_result_status():
    for name, rule in catalog.CATALOG.items():
        assert rule.writes == (rule.result_status is not None), name


# ---------- the audit trail ----------

def test_the_application_and_the_caller_are_recorded_on_the_span():
    provider = TracerProvider()
    tracer = provider.get_tracer("t")

    async def go():
        async with guard.guarded(
            SimpleNamespace(headers=bearer({"azp": "document-agent"})), catalog.GET_APPLICATION, application_id=APP,
            claim=CLAIM, locks=ApplicationLocks(), fetch=lambda a: _fetch(),
        ):
            return trace.get_current_span().attributes

    async def _fetch():
        return _app("SUBMITTED")

    with tracer.start_as_current_span("tool"):
        attrs = asyncio.run(go())
    assert attrs["lending.application_id"] == APP and attrs["lending.caller"] == "document-agent"
