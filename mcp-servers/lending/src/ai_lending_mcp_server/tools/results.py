"""What each tool returns, as strict models.

The SDK derives every tool's `outputSchema` from these. Fields are chosen for
the model that reads them: a field is here only if a tool takes it as input or
it answers something the agent needs. No tool returns an application id or a
business id, because no tool takes one.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Result(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Paper(_Result):
    id: str = Field(description="The paper's identifier; get_document takes it as `document_id`.")
    name: str
    type: str = Field(description="The file's content type, for example application/pdf.")
    size: int = Field(description="Size in bytes.")


class Consent(_Result):
    accounting: bool = Field(description="The owner agreed to the accounts being read.")
    transactions: bool = Field(description="The owner agreed to the account transactions being read.")


class ChecklistEntry(_Result):
    status: str = Field(description="PRESENT, MISSING or UNREADABLE.")
    documentId: str | None = None
    note: str | None = None


class Figure(_Result):
    value: float
    unit: str
    documentId: str
    page: int
    confidence: str = Field(description="HIGH, MEDIUM or LOW.")


class StoredReason(_Result):
    point: str
    evidence: str


class StoredAffordability(_Result):
    verdict: str = Field(description="COMFORTABLE, TIGHT or NOT_AFFORDABLE, as the server calculated it.")
    cashCover: float
    monthlyRepayment: float
    monthlyCash: float
    rate: float = Field(description="Annual rate used, as a fraction: 0.085 is 8.5%.")


class StoredRecommendation(_Result):
    suggestion: str = Field(description="APPROVE or DECLINE.")
    summary: str
    reasons: list[StoredReason]
    conditions: str | None = None
    affordability: StoredAffordability | None = Field(
        default=None, description="The numbers the server calculated when this was saved."
    )


class ApplicationResult(_Result):
    amount: float = Field(description="The amount asked for.")
    termYears: float = Field(description="The term asked for, in years.")
    purpose: str
    description: str | None = None
    status: str = Field(description="Where the application is in the process.")
    consent: Consent
    papers: list[Paper] = Field(description="The papers attached; their content is read with get_document.")
    checklist: dict[str, ChecklistEntry] = Field(description="The papers checklist saved so far, by paper name.")
    figures: dict[str, Figure] = Field(description="The figures saved so far, by name.")
    note: str | None = Field(description="A note left on the application, or null.")
    recommendation: StoredRecommendation | None = Field(
        description="The recommendation saved so far, or null. It may have been edited by a person."
    )


class BusinessResult(_Result):
    name: str
    customerSince: str = Field(description="YYYY-MM-DD.")
    watchListMatch: bool = Field(description="Whether the bank's screening matched the business to a watch list.")


class DocumentResult(_Result):
    documentId: str = Field(description="The paper's identifier, as listed by get_application.")
    name: str = Field(description="The paper's file name.")
    pages: int = Field(description="How many pages the paper has.")
    pagesIncluded: int = Field(description="How many pages are in `markdown`; fewer than `pages` when truncated.")
    truncated: bool = Field(description="True when the paper was cut at the size limit.")
    markdown: str = Field(
        description="The paper's text as Markdown. Each page starts with `## Page N`; tables are Markdown tables."
    )


class FiguresSaved(_Result):
    status: str = Field(description="PAPERS_COMPLETE when every required paper is present, else WAITING_FOR_OWNER.")
    figuresSaved: int = Field(description="How many figures this call saved.")
    papersWaitingFor: list[str] = Field(description="Required papers still missing, unreadable or unchecked; empty when complete.")


class LargestSource(_Result):
    name: str = Field(description="The customer or payer that paid the most.")
    percentOfSales: float


class AffordabilityResult(_Result):
    outcome: str = Field(description="ASSESSED, or REFERRED_TO_PERSON when the business must be handled by a person.")
    message: str
    monthlyCash: float | None = Field(description="Cash left each month, one-off items set aside; can be negative. Null when referred.")
    monthsCovered: int | None
    oneOffExcluded: float | None = Field(description="Total of one-off items set aside.")
    largestSource: LargestSource | None
    feeCount: int | None = Field(description="How many bank fees appear in the history.")
    monthlyRepayment: float | None
    rate: float | None = Field(description="Annual rate used, as a fraction: 0.085 is 8.5%.")
    cashCover: float | None = Field(description="Monthly cash divided by the repayment.")
    verdict: str | None = Field(description="COMFORTABLE, TIGHT or NOT_AFFORDABLE.")
    reasonCodes: list[str] | None


class RecommendationSaved(_Result):
    status: str = Field(description="READY_FOR_DECISION once saved.")
    suggestion: str
    verdict: str = Field(description="The affordability verdict the server calculated.")
    cashCover: float
