"""Every PATCH body this server sends to the loan system is built here, and checked here.

The backend takes any listed field from this server's token, so the check is an
allow-list: only the keys and statuses a tool is meant to write can leave this
module. None, `decision`, `amount`, `documents` and every status a person owns
(SUBMITTED, APPROVED, DECLINED, ACCEPTED) are impossible by construction.

The backend merges `figures`, `checklist` and `recommendation` one level deep
and replaces each key's value whole. Nothing can be removed, because it rejects
null: a figure saved under a name that is later dropped stays. A correction
under the same name replaces the whole entry.
"""

from __future__ import annotations

from ai_lending_mcp_server.tools.catalog import (
    ANALYSIS, MANUAL_WORK, PAPERS_COMPLETE, READY_FOR_DECISION, WAITING_FOR_OWNER,
)

ALLOWED_KEYS = frozenset({"figures", "checklist", "status", "note", "recommendation"})
ALLOWED_STATUSES = frozenset({WAITING_FOR_OWNER, PAPERS_COMPLETE, ANALYSIS, READY_FOR_DECISION, MANUAL_WORK})
RECOMMENDATION_KEYS = ("screening", "affordability", "suggestion", "summary", "reasons", "conditions")

#: What each builder may write as `status`.
_STATUS_OF = {
    "figures": {WAITING_FOR_OWNER, PAPERS_COMPLETE},
    "recommendation": {READY_FOR_DECISION},
    "manual_work": {MANUAL_WORK},
    "analysis": {ANALYSIS},
}

REQUIRED_PAPER_STATUS = "PRESENT"


class PatchError(Exception):
    """A builder produced something it must never send. It is a bug here, not a user error."""


def _no_none(value, where: str) -> None:
    if value is None:
        raise PatchError(f"null at {where}")
    if isinstance(value, dict):
        for key, item in value.items():
            _no_none(item, f"{where}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _no_none(item, f"{where}[{index}]")


def checked(body: dict, kind: str) -> dict:
    extra = set(body) - ALLOWED_KEYS
    if extra:
        raise PatchError(f"keys that may not be written: {sorted(extra)}")
    _no_none(body, "body")
    status = body.get("status")
    if status is not None and (status not in ALLOWED_STATUSES or status not in _STATUS_OF[kind]):
        raise PatchError(f"status {status!r} may not be written by {kind}")
    if "recommendation" in body and set(body["recommendation"]) != set(RECOMMENDATION_KEYS):
        raise PatchError("a recommendation always carries every key")
    return body


def figure_entry(figure: dict) -> dict:
    return {k: figure[k] for k in ("value", "unit", "documentId", "page", "confidence")}


def checklist_entry(item: dict) -> dict:
    entry = {"status": item["status"]}
    if item.get("documentId"):
        entry["documentId"] = item["documentId"]
    if item.get("note"):
        entry["note"] = item["note"]
    return entry


def papers_state(merged_checklist: dict, required_papers: list[str], paper_ids: set[str]) -> tuple[bool, list[str]]:
    """Whether every required paper is PRESENT in the application's own papers, and a
    description of what is not. Built from paper names only, never the agent's words."""
    waiting: list[str] = []
    for paper in required_papers:
        entry = merged_checklist.get(paper)
        if entry is None:
            waiting.append(f"{paper} (not yet checked)")
        elif entry.get("status") != REQUIRED_PAPER_STATUS or entry.get("documentId") not in paper_ids:
            status = entry.get("status")
            waiting.append(f"{paper} ({status.lower() if status in ('MISSING', 'UNREADABLE') else 'not confirmed'})")
    return (not waiting), waiting


def figures_patch(
    *, current_checklist: dict, figures: dict, checklist: dict, required_papers: list[str], paper_ids: set[str]
) -> tuple[dict, bool, list[str]]:
    """The body for saving figures and the checklist, and whether the papers are complete."""
    merged = {**current_checklist, **checklist}
    complete, waiting = papers_state(merged, required_papers, paper_ids)
    body = {
        "figures": figures,
        "checklist": checklist,
        "status": PAPERS_COMPLETE if complete else WAITING_FOR_OWNER,
        # Cleared with "" (null is refused). Never the agent's free text.
        "note": "" if complete else "Waiting for: " + "; ".join(waiting) + ".",
    }
    return checked(body, "figures"), complete, waiting


def recommendation_patch(
    *, screening: dict, affordability: dict, suggestion: str, summary: str, reasons: list[dict], conditions: str
) -> dict:
    body = {
        "recommendation": {
            "screening": screening,
            "affordability": affordability,
            "suggestion": suggestion,
            "summary": summary,
            "reasons": reasons,
            "conditions": conditions,
        },
        "status": READY_FOR_DECISION,
        "note": "",
    }
    return checked(body, "recommendation")


def manual_work_patch(note: str) -> dict:
    return checked({"status": MANUAL_WORK, "note": note}, "manual_work")


def analysis_patch() -> dict:
    return checked({"status": ANALYSIS}, "analysis")
