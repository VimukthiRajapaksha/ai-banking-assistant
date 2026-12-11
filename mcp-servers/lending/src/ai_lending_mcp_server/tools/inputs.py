"""What the agent may send to the write tools, as strict models.

Closed (`extra="forbid"`), with patterns and caps, because every value here
ends up stored on the application. Numbers must be finite; the agent's words
(`summary`, `reasons`, notes) are length-limited and stored as the agent's.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

#: The backend's paper id format; a documentId must also be one of the application's papers.
DOCUMENT_ID = r"^doc-[0-9a-f]{8}$"
MAX_FIGURES_PER_CALL = 50
MAX_FIGURES_STORED = 100
MAX_CHECKLIST_PER_CALL = 10


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FigureInput(_Input):
    name: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$", description="A short name, letters, digits and underscores, for example `turnover_2025`.")
    value: Annotated[StrictFloat | StrictInt, Field(allow_inf_nan=False)] = Field(description="The number as printed on the paper.")
    unit: str = Field(min_length=1, max_length=20, description="For example `USD`, `percent` or `count`.")
    documentId: str = Field(pattern=DOCUMENT_ID, description="The paper it was read from: its `id` from get_application.")
    page: int = Field(ge=1, le=10_000, description="The page of that paper, from its `## Page N` heading.")
    confidence: Literal["HIGH", "MEDIUM", "LOW"] = Field(description="How sure the reading is.")


class ChecklistInput(_Input):
    paper: str = Field(min_length=1, max_length=40, description="Which required paper this line is about.")
    status: Literal["PRESENT", "MISSING", "UNREADABLE"]
    documentId: str | None = Field(default=None, pattern=DOCUMENT_ID, description="Required when PRESENT: the paper that is it.")
    note: str | None = Field(default=None, max_length=300)


class ReasonInput(_Input):
    point: str = Field(min_length=1, max_length=300, description="One reason for the suggestion.")
    evidence: str = Field(max_length=500, description="What it rests on: a figure and its paper, or the assessment.")


#: The loan application a call works on. It is the LOAN application's id (not an OAuth client id).
ApplicationId = Annotated[
    str,
    Field(
        pattern=r"^app-[0-9a-f]{8}$",
        description="The loan application to work on: its id, as given in your task (it looks like app-1a2b3c4d).",
    ),
]
Figures = Annotated[list[FigureInput], Field(max_length=MAX_FIGURES_PER_CALL)]
Checklist = Annotated[list[ChecklistInput], Field(max_length=MAX_CHECKLIST_PER_CALL)]
Reasons = Annotated[list[ReasonInput], Field(min_length=1, max_length=10)]
