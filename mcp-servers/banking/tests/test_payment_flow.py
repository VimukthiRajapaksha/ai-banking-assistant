"""make_payment's two rounds: the card with its challenge, then the approval signed with a passkey."""

import asyncio
import base64
import json
import time
from types import SimpleNamespace

import pytest
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import SecretStr

from ai_banking_mcp_server.outbound.consent import ConsentRecord
from ai_banking_mcp_server.outbound.stepup import StepUpRound, StepUpState
from ai_banking_mcp_server.state import SessionLocks
from ai_banking_mcp_server.tools import payments

ACCOUNTS = [
    {"id": "acc-chk", "accountNumber": "50318021120", "name": "Everyday Checking", "currency": "USD"},
    {"id": "acc-sav", "accountNumber": "50318048842", "name": "High-Yield Savings", "currency": "USD"},
]
PAYEE = {"name": "Dana Lee", "bank": "Meridian Trust", "accountNumber": "40218834417", "currency": "USD"}


def _assertion(sub: str) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"sub": sub}).encode()).decode().rstrip("=")
    return f"x.{body}.y"


class FakeStepUp:
    def __init__(self, *, sub: str = "user-1"):
        self.begun = 0
        self.submitted = []
        self.sub = sub

    async def begin(self, username):
        self.begun += 1
        return StepUpRound(mode="passkey", state=StepUpState(f"exec-{self.begun}", "chal"),
                           passkey_challenge='{"challenge":"abc"}')

    async def submit(self, state, inputs, action_id=None):
        self.submitted.append((state, inputs))
        return StepUpRound(mode="complete", assertion=_assertion(self.sub))


class FakeConsents:
    def __init__(self):
        self.created, self.approved, self.revoked = [], [], []

    async def create_payment(self, **kw):
        self.created.append(kw)
        return ConsentRecord(consent_id="c-1", status="PENDING", permissions=frozenset(), expiration_time=0)

    async def approve(self, **kw):
        self.approved.append(kw)

    async def revoke(self, consent_id, *, user_id):
        self.revoked.append(consent_id)


@pytest.fixture
def world(monkeypatch):
    """The tool, registered against fakes for ThunderID, the bank and the consent store."""
    step_up, consents = FakeStepUp(), FakeConsents()
    bank = SimpleNamespace(payee=dict(PAYEE), accounts=list(ACCOUNTS), paid=[])

    async def saved_payee(**kw):
        return dict(bank.payee)

    async def fundable(**kw):
        return list(bank.accounts)

    async def token(**kw):
        # Any non-string is a granted token; a string is the refusal reason.
        return SimpleNamespace(access_token="bank-token")

    async def execute(**kw):
        bank.paid.append(kw)
        return {"paymentId": "p-1", "status": "Executed", "payee": kw["payee"], "amount": kw["amount"],
                "balanceAfter": 1.0, "currency": "USD", "executedAt": "now"}

    monkeypatch.setattr(payments, "StepUpClient", lambda **kw: step_up)
    monkeypatch.setattr(payments, "_saved_payee", saved_payee)
    monkeypatch.setattr(payments, "_fundable_accounts", fundable)
    monkeypatch.setattr(payments, "_payment_token", token)
    monkeypatch.setattr(payments, "execute_payment", execute)
    monkeypatch.setattr(payments, "session_key", lambda ctx: "session-1")
    monkeypatch.setattr(payments, "_identity",
                        lambda: ("user-1", "agent-1", "client-1", "dana", ["apex:mcp:payments:write"]))

    captured = {}

    class Server:
        def tool(self, **kw):
            def decorate(fn):
                captured["fn"] = fn
                return fn
            return decorate

    settings = SimpleNamespace(
        stepup=SimpleNamespace(base_url="https://idp.invalid", application_id="app", flow_secret=SecretStr("x")),
        outbound=SimpleNamespace(
            api=SimpleNamespace(base_url="https://bank.invalid", verify_tls=True),
            consent=SimpleNamespace(payment_validity_seconds=600),
        ),
    )
    payments.register(Server(), settings=settings, consent_client=consents, token_cache=None,
                      locks=SessionLocks(), actor_chain=None)

    def call(state=None, answer=None, **args):
        ctx = SimpleNamespace(
            request_state=json.dumps(state) if state is not None else None,
            input_responses={"payment_authorization": SimpleNamespace(**answer)} if answer else {},
        )
        args = {"payee": "Dana Lee", "amount": "20", "reason": "Lunch", "pay_from": "", **args}
        return asyncio.run(captured["fn"](ctx, **args))

    return SimpleNamespace(call=call, step_up=step_up, consents=consents, bank=bank)


def _approve(account="acc-sav", signed='{"credentialId":"c"}'):
    return {"action": "accept", "content": {"approve": True, "accountId": account, "passkey_response": signed}}


def _first_round(world):
    result = world.call()
    return json.loads(result.request_state), result.input_requests["payment_authorization"].params


def test_the_card_comes_first_with_the_challenge_and_nothing_is_recorded(world):
    state, card = _first_round(world)
    assert state["stage"] == "approve" and state["payee"]["accountNumber"] == PAYEE["accountNumber"]
    assert card.requested_schema["properties"]["passkey_challenge"]["default"]
    assert world.step_up.begun == 1 and world.step_up.submitted == []
    assert world.consents.created == []


def test_an_approval_signed_with_a_passkey_pays_from_the_chosen_account(world):
    state, _ = _first_round(world)
    payment = world.call(state=state, answer=_approve("acc-sav"))
    assert payment.paymentId == "p-1"
    assert world.bank.paid[0]["debtor_account"] == "acc-sav"
    assert world.consents.created[0]["payee_account_number"] == PAYEE["accountNumber"]
    assert world.consents.approved[0]["account_id"] == "acc-sav"
    assert world.consents.revoked == ["c-1"]


def test_a_declined_card_never_reaches_the_step_up_or_the_bank(world):
    state, _ = _first_round(world)
    with pytest.raises(ToolError, match="cancelled"):
        world.call(state=state, answer={"action": "decline", "content": None})
    assert world.step_up.submitted == [] and world.bank.paid == [] and world.consents.created == []


def test_an_account_that_is_not_the_customers_is_refused(world):
    state, _ = _first_round(world)
    with pytest.raises(ToolError, match="not one of the customer's accounts"):
        world.call(state=state, answer=_approve("acc-someone-else"))
    assert world.step_up.submitted == [] and world.bank.paid == []


def test_no_accounts_to_check_against_means_no_payment(world):
    state, _ = _first_round(world)
    world.bank.accounts = []
    with pytest.raises(ToolError, match="could not be reached"):
        world.call(state=state, answer=_approve())
    assert world.bank.paid == []


def test_an_approval_without_the_signature_is_refused(world):
    state, _ = _first_round(world)
    with pytest.raises(ToolError, match="did not arrive"):
        world.call(state=state, answer=_approve(signed=""))
    assert world.bank.paid == []


def test_a_passkey_from_someone_else_is_refused(world):
    world.step_up.sub = "user-2"
    state, _ = _first_round(world)
    with pytest.raises(ToolError, match="someone other than"):
        world.call(state=state, answer=_approve())
    assert world.bank.paid == [] and world.consents.created == []


def test_an_expired_card_is_reissued_with_the_chosen_account_kept(world):
    state, _ = _first_round(world)
    state["issued"] = int(time.time()) - payments.CHALLENGE_WINDOW_SECONDS - 5
    again = world.call(state=state, answer=_approve("acc-sav"))
    card = again.input_requests["payment_authorization"].params
    assert "timed out" in card.message
    assert card.requested_schema["properties"]["accountId"]["default"] == "acc-sav"
    assert world.step_up.begun == 2 and world.step_up.submitted == [] and world.bank.paid == []


def test_a_payee_changed_since_the_card_is_refused(world):
    state, _ = _first_round(world)
    world.bank.payee["accountNumber"] = "99999999999"
    with pytest.raises(ToolError, match="changed after"):
        world.call(state=state, answer=_approve())
    assert world.bank.paid == [] and world.consents.created == []


def test_an_answer_to_another_stage_is_refused(world):
    with pytest.raises(ToolError, match="expired or no longer matches"):
        world.call(state={"stage": "confirm"}, answer=_approve())
    assert world.bank.paid == []
