"""The identity bundle's block for this agent: exactly the scopes the agent asks for, and nothing it must not hold."""

from pathlib import Path

import yaml

from ai_lending_credit_agent.settings import IdentitySettings

BUNDLE = Path(__file__).resolve().parents[3] / "platform" / "identity" / "thunderid" / "04-lending.yaml"


def blocks():
    return {b["id"]: b for b in yaml.safe_load_all(BUNDLE.read_text()) if b and "id" in b and "resource_type" in b}


def test_the_agent_holds_exactly_the_four_scopes_it_asks_for():
    agent = blocks()["apex-lending-credit-agent"]
    config = agent["inboundAuthConfig"][0]["config"]
    asked = set(IdentitySettings.model_fields["self_scope"].default.split())
    assert set(config["scopes"]) == asked and len(asked) == 4
    assert config["grantTypes"] == ["client_credentials"]
    assert "includeActClaim" not in str(agent)


def test_the_role_grants_the_same_four_and_is_assigned_to_the_agent():
    role = blocks()["apex-lending-role-credit-agent"]
    granted = {p for entry in role["permissions"] for p in entry["permissions"]}
    assert granted == set(blocks()["apex-lending-credit-agent"]["inboundAuthConfig"][0]["config"]["scopes"])
    assert role["assignments"] == [{"id": "apex-lending-credit-agent", "type": "agent"}]


def test_the_agent_never_holds_a_scope_it_must_not():
    config = blocks()["apex-lending-credit-agent"]["inboundAuthConfig"][0]["config"]
    for scope in config["scopes"]:
        assert scope.startswith("apex:mcp:")
        assert not any(word in scope for word in ("documents", "figures", "decide", "create", "update", "reset"))
