"""Pydantic models for the LLM's structured output and the final report."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

Status = Literal["compliant", "partially_compliant", "non_compliant", "not_applicable"]


# ---- What the LLM returns (kept minimal; metadata is added in Python) ----

class LLMStandardResult(BaseModel):
    standard_id: str = Field(description="Standard ID, e.g. 'S01'.")
    status: Status
    evidence: Optional[List[str]] = Field(
        description=(
            "Exact verbatim excerpts copied from the note that support the decision. "
            "null when the required information is absent from the note."
        )
    )
    explanation: str = Field(
        description="Brief explanation of the decision; say what is missing or unclear when not compliant."
    )


class LLMAssessment(BaseModel):
    results: List[LLMStandardResult]


# ---- Final report ----

class StandardResult(BaseModel):
    standard_id: str
    name: str
    mandatory: bool
    status: Status
    evidence: Optional[List[str]]
    evidence_verified: Optional[bool] = Field(
        description="True if every evidence quote was found verbatim in the note; null when evidence is null."
    )
    explanation: str


class DocumentReport(BaseModel):
    document_id: str
    source_path: str
    overall_status: Literal["compliant", "partially_compliant", "non_compliant"]
    results: List[StandardResult]
    model: str
    warnings: List[str] = []
