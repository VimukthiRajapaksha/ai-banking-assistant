"""What each tool is allowed to do, in one place.

`allowed` is the statuses an application may be in when the tool is called
(None: any). `result_status` is the status a write leaves the application in,
which makes a retry of the same save succeed instead of failing. `mcp_scope`
is the scope the MCP proxy's `mcp-authz` rule must demand for the tool; this
server does not check it.
"""

from __future__ import annotations

from dataclasses import dataclass

GET_APPLICATION = "get_application"
GET_DOCUMENT = "get_document"
SAVE_EXTRACTED_FIGURES = "save_extracted_figures"
GET_BUSINESS = "get_business"
ASSESS_AFFORDABILITY = "assess_affordability"
SAVE_RECOMMENDATION = "save_recommendation"

SUBMITTED = "SUBMITTED"
WAITING_FOR_OWNER = "WAITING_FOR_OWNER"
PAPERS_COMPLETE = "PAPERS_COMPLETE"
ANALYSIS = "ANALYSIS"
MANUAL_WORK = "MANUAL_WORK"
READY_FOR_DECISION = "READY_FOR_DECISION"


@dataclass(frozen=True)
class ToolRule:
    mcp_scope: str
    allowed: frozenset[str] | None = None
    result_status: str | None = None
    #: A status in which a repeat of the same request is answered from what is
    #: stored (never a different request). Kept apart from `result_status`:
    #: assess_affordability may run again in ANALYSIS and must still do its work.
    retry_status: str | None = None
    #: Whether the tool changes the application; such a tool holds the
    #: application's lock across its read, check and write.
    writes: bool = False


CATALOG: dict[str, ToolRule] = {
    GET_APPLICATION: ToolRule(mcp_scope="apex:mcp:applications:read"),
    GET_DOCUMENT: ToolRule(
        mcp_scope="apex:mcp:documents:read",
        allowed=frozenset({SUBMITTED, WAITING_FOR_OWNER}),
    ),
    SAVE_EXTRACTED_FIGURES: ToolRule(
        mcp_scope="apex:mcp:figures:write",
        allowed=frozenset({SUBMITTED, WAITING_FOR_OWNER}),
        result_status=PAPERS_COMPLETE,
        retry_status=PAPERS_COMPLETE,
        writes=True,
    ),
    GET_BUSINESS: ToolRule(
        mcp_scope="apex:mcp:business:read",
        allowed=frozenset({PAPERS_COMPLETE, ANALYSIS}),
    ),
    ASSESS_AFFORDABILITY: ToolRule(
        mcp_scope="apex:mcp:assessment:run",
        allowed=frozenset({PAPERS_COMPLETE, ANALYSIS}),
        result_status=ANALYSIS,
        # Referred to a person: a repeat call gets the same "stop" answer.
        retry_status=MANUAL_WORK,
        writes=True,
    ),
    SAVE_RECOMMENDATION: ToolRule(
        mcp_scope="apex:mcp:recommendation:write",
        allowed=frozenset({ANALYSIS}),
        result_status=READY_FOR_DECISION,
        retry_status=READY_FOR_DECISION,
        writes=True,
    ),
}
