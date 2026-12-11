"""Reading a loan application. The id is the call's validated `application_id` argument."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from ai_lending_mcp_server.outbound.client import GatewayClient, LoanApiError, path_id


class _Backend(BaseModel):
    # The backend's records may grow fields; ignore what this server does not use.
    model_config = ConfigDict(extra="ignore")


class StoredPaper(_Backend):
    id: str
    name: str
    contentType: str = ""
    size: int = 0


class StoredConsent(_Backend):
    accounting: bool = False
    transactions: bool = False


class Application(_Backend):
    id: str
    businessId: str
    amount: float
    termYears: float
    purpose: str = ""
    description: str | None = None
    consent: StoredConsent = Field(default_factory=StoredConsent)
    status: str
    documents: list[StoredPaper] = Field(default_factory=list)
    checklist: dict = Field(default_factory=dict)
    figures: dict = Field(default_factory=dict)
    recommendation: dict | None = None
    note: str | None = None


async def fetch_application(client: GatewayClient, application_id: str) -> Application:
    try:
        data = await client.json("GET", f"/applications/{path_id(application_id)}")
    except LoanApiError as exc:
        if exc.status == 404:
            raise LoanApiError("The application was not found.", status=404) from exc
        raise
    return Application.model_validate(data)


async def patch_application(client: GatewayClient, application_id: str, body: dict) -> Application:
    """Send one PATCH. The body comes from patch.py, which has already checked it."""
    data = await client.json("PATCH", f"/applications/{path_id(application_id)}", json=body)
    return Application.model_validate(data)
