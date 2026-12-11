"""The server refuses to start with the decide scope."""

import pytest
from pydantic import ValidationError

from ai_lending_mcp_server.settings import OutboundOAuthSettings

BASE = dict(discovery_url="https://idp.invalid/.well-known/openid-configuration", client_id="c", client_secret="s", audience="urn:apex:lending")


def test_the_decide_scope_is_refused():
    with pytest.raises(ValidationError):
        OutboundOAuthSettings(**BASE, scope="apex:bank:loans:read apex:bank:loans:decide")


def test_the_other_loan_scopes_are_accepted():
    assert OutboundOAuthSettings(**BASE, scope="apex:bank:loans:read apex:bank:loans:update").scope
