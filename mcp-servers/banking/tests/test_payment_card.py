"""What the payment approval card shows, and which account it preselects."""

import json

from ai_banking_mcp_server.tools.payments import _authorization_form, preselected_account

ACCOUNTS = [
    {"id": "acc-chk", "accountNumber": "50318021120", "name": "Everyday Checking", "type": "CURRENT",
     "currency": "USD", "balance": 8450.32},
    {"id": "acc-sav", "accountNumber": "50318048842", "name": "High-Yield Savings", "type": "SAVINGS",
     "currency": "USD", "balance": 24310.87},
]
PAYEE = {"name": "Dana Lee", "bank": "Meridian Trust", "accountNumber": "40218834417", "currency": "USD"}


def _card(**kw):
    result = _authorization_form(payee="Dana Lee", amount="20.00", reason="Lunch", accounts=ACCOUNTS,
                                 state={}, passkey_challenge='{"challenge":"abc"}', saved_payee=PAYEE, **kw)
    request = result.input_requests["payment_authorization"].params
    return request.message, request.requested_schema["properties"]


def test_the_card_shows_currency_payee_account_and_masked_sources():
    message, props = _card()
    assert props["amount_due"]["default"] == "USD 20.00"
    assert props["beneficiary_account"]["default"] == "Meridian Trust · ••••4417"
    assert "Everyday Checking ••••1120 (balance USD 8,450.32)" in props["accountId"]["description"]
    assert "USD 20.00" in message and props["approve"]["title"] == "Pay USD 20.00 to Dana Lee"


def test_the_named_account_is_preselected():
    assert preselected_account(ACCOUNTS, "savings") == "acc-sav"
    assert preselected_account(ACCOUNTS, "my savings account") == "acc-sav"
    assert preselected_account(ACCOUNTS, "checking") == "acc-chk"
    assert _card(pay_from="savings")[1]["accountId"]["default"] == "acc-sav"


def test_otherwise_the_first_account_is_preselected():
    assert preselected_account(ACCOUNTS, "") == "acc-chk"
    assert preselected_account(ACCOUNTS, "credit card") == "acc-chk"
    two_savings = ACCOUNTS + [{"id": "acc-hol", "name": "Holiday Savings", "type": "SAVINGS"}]
    assert preselected_account(two_savings, "savings") == "acc-chk"


def test_no_payee_record_still_shows_the_amount_in_the_account_currency():
    result = _authorization_form(payee="Dana Lee", amount="20.00", reason="", accounts=ACCOUNTS, state={},
                                 passkey_challenge='{"challenge":"abc"}')
    props = result.input_requests["payment_authorization"].params.requested_schema["properties"]
    assert props["amount_due"]["default"] == "USD 20.00"
    assert "beneficiary_account" not in props
    json.dumps(props)


def test_the_card_carries_the_passkey_challenge_and_needs_the_signature():
    result = _authorization_form(payee="Dana Lee", amount="20.00", reason="", accounts=ACCOUNTS, state={},
                                 passkey_challenge='{"challenge":"abc"}')
    schema = result.input_requests["payment_authorization"].params.requested_schema
    assert schema["properties"]["passkey_challenge"]["default"] == '{"challenge":"abc"}'
    assert "passkey_response" in schema["required"]


def test_a_reissued_card_keeps_the_account_the_customer_picked():
    assert _card(pay_from="checking", selected="acc-sav")[1]["accountId"]["default"] == "acc-sav"
    # Not one of theirs: falls back to the normal preselection.
    assert _card(pay_from="checking", selected="acc-xyz")[1]["accountId"]["default"] == "acc-chk"
