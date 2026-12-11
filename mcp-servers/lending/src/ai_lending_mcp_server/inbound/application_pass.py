"""The application pass: which application this call is about.

The agent's token carries the application's id as a claim. The MCP proxy in
front of this server has already validated that token and forwarded it, so
this server only READS the claim and does not verify the signature. That is
sound only while the server is reachable through the gateways alone.

Because the claim is not verified here and the server's own token can reach
every application, the claim is checked hard before it is used in a path:
a strict id format, a length cap, and nothing else.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from collections.abc import Mapping

#: The backend's application id: `app-` and eight lowercase hex digits.
APPLICATION_ID = re.compile(r"^app-[0-9a-f]{8}$")


class PassError(Exception):
    """The call carries no usable application pass. The message is for the model."""


NO_PASS = "This call carries no application, so there is nothing to work on. Nothing was read or changed."


def _authorization_values(headers: Mapping[str, str] | None) -> list[str]:
    if headers is None:
        return []
    getlist = getattr(headers, "getlist", None)
    if getlist is not None:
        return list(getlist("authorization"))
    value = headers.get("authorization")
    return [value] if value is not None else []


def _payload(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3:  # not a signed JWT (a JWE has five parts)
        raise PassError(NO_PASS)
    segment = parts[1]
    try:
        raw = base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))
        payload = json.loads(raw)
    except (binascii.Error, ValueError, RecursionError):
        raise PassError(NO_PASS) from None
    if not isinstance(payload, dict):
        raise PassError(NO_PASS)
    return payload


def read_pass(headers: Mapping[str, str] | None, claim: str) -> str:
    """The application id the forwarded token names, or a PassError.

    Never logs or returns anything but the id, and refuses a request that
    carries more than one Authorization header, so the pass is never read from
    a header the proxy did not set.
    """
    values = _authorization_values(headers)
    if len(values) != 1:
        raise PassError(NO_PASS)
    scheme, _, token = values[0].partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise PassError(NO_PASS)
    value = _payload(token.strip()).get(claim)
    if not isinstance(value, str) or not APPLICATION_ID.fullmatch(value):
        raise PassError(NO_PASS)
    return value
