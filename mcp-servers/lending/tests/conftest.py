"""Test helpers: a forwarded token the way the MCP proxy would forward one."""

import base64
import json


def b64(obj) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")


def make_token(claims: dict) -> str:
    """Three segments, any signature: this server reads the payload and never verifies."""
    return f"{b64({'alg': 'none'})}.{b64(claims)}.sig"


def bearer(claims: dict) -> dict:
    return {"authorization": f"Bearer {make_token(claims)}"}
