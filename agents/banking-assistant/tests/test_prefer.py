"""Prefer: respond-async is the only switch into background turns."""

import pytest
from starlette.requests import Request

from ai_banking_agent.server import _wants_async


def _request(prefer: str | None) -> Request:
    headers = [(b"prefer", prefer.encode())] if prefer is not None else []
    return Request({"type": "http", "headers": headers})


@pytest.mark.parametrize(
    ("prefer", "expected"),
    [
        (None, False),
        ("", False),
        ("respond-async", True),
        ("Respond-Async", True),
        ("return=minimal, respond-async", True),
        ("respond-async-ish", False),
        ("wait=10", False),
    ],
)
def test_prefer_header(prefer, expected):
    assert _wants_async(_request(prefer)) is expected
