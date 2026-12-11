"""The optional binding between a call's token and the application it names.

The loan application a call works on is the tool's `application_id` argument.
If the forwarded token ALSO carries the same claim, it must equal the argument:
then a model cannot name a different loan than the one the platform bound the
token to. The claim is read WITHOUT verifying the signature, like everything
else here: the MCP proxy has already validated the token, and this server must be
reachable through the gateways only. So the binding is a safety rail for honest
agents behind the gateways, never a control against an attacker.

Absent is fine, unless `require` is set (turn it on when the identity platform
issues the claim, or a missing claim stays a permanent downgrade). A token that is
not a readable JWT (opaque, encrypted, garbled) counts as unbound, so the proxy can
change token formats without breaking calls. Error messages never echo a claim.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Mapping

#: The backend's application id: `app-` and eight lowercase hex digits.
APPLICATION_ID = re.compile(r"^app-[0-9a-f]{8}$")


class BindingError(Exception):
    """The call may not proceed. The message is for the model."""


NOT_BOUND = "This call is not bound to an application, so nothing was read or changed."
MISMATCH = "This call is bound to a different application than the one named. Nothing was read or changed."
BAD_BINDING = "The token's application binding is not valid, so nothing was read or changed."
DUPLICATE = "The request carries more than one Authorization header, so nothing was read or changed."


def is_application_id(value: object) -> bool:
    return isinstance(value, str) and APPLICATION_ID.fullmatch(value) is not None


def _authorization_values(headers: Mapping[str, str] | None) -> list[str]:
    if headers is None:
        return []
    getlist = getattr(headers, "getlist", None)
    if getlist is not None:
        return list(getlist("authorization"))
    value = headers.get("authorization")
    return [value] if value is not None else []


def _payload(headers: Mapping[str, str] | None) -> dict | None:
    """The forwarded token's payload, or None when there is no readable JWT.
    Raises BindingError for more than one Authorization header."""
    values = _authorization_values(headers)
    if len(values) > 1:
        raise BindingError(DUPLICATE)
    if not values:
        return None
    scheme, _, token = values[0].partition(" ")
    parts = token.strip().split(".")
    if scheme.lower() != "bearer" or len(parts) != 3:  # opaque, or a JWE (five parts)
        return None
    segment = parts[1]
    try:
        payload = json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))
    except (binascii.Error, ValueError, RecursionError):
        return None
    return payload if isinstance(payload, dict) else None


def check_binding(headers: Mapping[str, str] | None, claim: str, application_id: str, *, require: bool = False) -> None:
    """Refuse a call whose token is bound to a different application. `application_id`
    has already been validated by the caller."""
    payload = _payload(headers)
    if payload is None or claim not in payload:
        if require:
            raise BindingError(NOT_BOUND)
        return
    bound = payload[claim]
    if not is_application_id(bound):
        raise BindingError(BAD_BINDING)
    if bound != application_id:
        raise BindingError(MISMATCH)


def caller_identity(headers: Mapping[str, str] | None) -> str | None:
    """Who the forwarded token says is calling (`azp`, `client_id` or `sub`), unverified,
    for the audit trail only."""
    try:
        payload = _payload(headers)
    except BindingError:
        return None
    if not payload:
        return None
    for key in ("azp", "client_id", "sub"):
        value = payload.get(key)
        if isinstance(value, str) and 0 < len(value) <= 128:
            return value
    return None
