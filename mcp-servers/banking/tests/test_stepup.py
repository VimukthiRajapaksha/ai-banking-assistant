"""How the step-up client reads ThunderID's flow responses."""

import pytest

from ai_banking_mcp_server.outbound.stepup import NoPasskeyError, StepUpClient, StepUpError

CLIENT = StepUpClient(base_url="https://idp.invalid", application_id="app", flow_secret="x")


def test_a_challenge_is_a_passkey_round():
    round_ = CLIENT._interpret({
        "executionId": "e", "challengeToken": "c", "flowStatus": "INCOMPLETE",
        "data": {"additionalData": {"passkeyChallenge": "{\"challenge\":\"abc\"}"}},
    })
    assert round_.mode == "passkey"
    assert round_.passkey_challenge == "{\"challenge\":\"abc\"}"


def test_a_completed_flow_carries_the_assertion():
    round_ = CLIENT._interpret({"flowStatus": "COMPLETE", "assertion": "jwt"})
    assert round_.mode == "complete"
    assert round_.assertion == "jwt"


@pytest.mark.parametrize("payload", [
    {"flowStatus": "ERROR", "error": {"code": "FES-1000", "description": {
        "defaultValue": "No credentials found for the user. Please register a credential first"}}},
    {"flowStatus": "ERROR", "failureReason": "Failed to start passkey: No credentials found for the user."},
])
def test_no_passkey_is_its_own_error(payload):
    with pytest.raises(NoPasskeyError):
        CLIENT._interpret(payload)


def test_any_other_failure_is_a_step_up_error():
    with pytest.raises(StepUpError) as caught:
        CLIENT._interpret({"flowStatus": "ERROR", "error": {"description": {"defaultValue": "Flow unavailable"}}})
    assert not isinstance(caught.value, NoPasskeyError)
