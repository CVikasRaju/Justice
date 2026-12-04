from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

RoleMode = Literal["citizen", "advocate", "police_io"]


class Citation(BaseModel):
    act_code: str
    section_number: str
    quote_snippet: str | None = None


class ChargeBreakdown(BaseModel):
    offence: str
    section: str
    nature: str
    punishment: str


class ComplianceItem(BaseModel):
    requirement: str
    authority: str
    status: str
    note: str


class CitizenOutput(BaseModel):
    role_mode: Literal["citizen"] = "citizen"
    plain_language_summary: str
    rights: list[str]
    charge_breakdown: list[ChargeBreakdown]
    immediate_steps: list[str]
    draft: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_questions: list[str] = Field(default_factory=list)


class AdvocateOutput(BaseModel):
    role_mode: Literal["advocate"] = "advocate"
    issue_summary: str
    applicable_law: list[str]
    legal_ingredients: list[str]
    supporting_arguments: list[str]
    opposing_arguments: list[str]
    procedural_lapses: list[str]
    draft: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_questions: list[str] = Field(default_factory=list)


class PoliceOutput(BaseModel):
    role_mode: Literal["police_io"] = "police_io"
    incident_summary: str
    recommended_sections: list[str]
    compliance_checklist: list[ComplianceItem]
    charge_sheet_gaps: list[str]
    draft: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_questions: list[str] = Field(default_factory=list)


StructuredOutput = CitizenOutput | AdvocateOutput | PoliceOutput


class AnalysisRequest(BaseModel):
    role_mode: RoleMode
    query: str = Field(min_length=3, max_length=5000)
    domain: str | None = None
    facts: dict[str, Any] = Field(default_factory=dict)
    case_id: uuid.UUID | None = None
    document_text: str | None = Field(default=None, max_length=200_000)
    clarification_answers: dict[str, str] = Field(default_factory=dict)
    draft_requested: bool = False


class VerifiedCitationView(BaseModel):
    act_code: str
    section_number: str
    heading: str
    canonical_text: str
    status: str
    quote_snippet: str | None = None
    cited_subsection: str | None = None


class AnalysisResponse(BaseModel):
    state: Literal["CLARIFY", "ANALYZE"]
    clarification_questions: list[str] = Field(default_factory=list)
    output: StructuredOutput | None = None
    verified_citations: list[VerifiedCitationView] = Field(default_factory=list)
    citation_verification_passed: bool = False
    unverified_citations_removed: int = 0
    requires_regeneration: bool = False
    disclaimer: str
    model_used: str
