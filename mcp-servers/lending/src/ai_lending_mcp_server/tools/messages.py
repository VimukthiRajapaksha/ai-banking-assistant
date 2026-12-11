"""Plain messages a tool returns to the model when it cannot proceed.

They say what happened and what the model may do next, and nothing about how
the server is built.
"""

from __future__ import annotations

from ai_lending_mcp_server.outbound.client import LoanApiError


def wrong_status(status: str, allowed: frozenset[str]) -> str:
    return (
        f"This application is {status}, and this tool only works on an application that is "
        f"{' or '.join(sorted(allowed))}. Nothing was read or changed. "
        "Do not try to move the application to another step yourself."
    )


def loan_api_failure(action: str, exc: LoanApiError) -> str:
    if exc.status == 404:
        return f"The loan system has no record to {action}."
    if exc.status in (401, 403):
        return f"The loan system refused to {action}. This is a setup problem, not something to retry."
    return f"The loan system could not {action} right now. Nothing was changed; you may try again once."
