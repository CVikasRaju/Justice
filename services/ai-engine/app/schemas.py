from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

CaseDomain = Literal["CRIMINAL", "CONSTITUTIONAL", "CYBER", "CONSUMER", "PROPERTY"]


class CaseCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    domain: CaseDomain
    jurisdiction_state: str = Field(min_length=2, max_length=100)
    intake_facts: dict[str, Any] = Field(default_factory=dict)


class CaseUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    intake_facts: dict[str, Any] | None = None
    status: Literal["INTAKE", "CLARIFYING", "ANALYZED", "ARCHIVED"] | None = None


class CaseView(BaseModel):
    id: uuid.UUID
    title: str
    domain: str
    jurisdiction_state: str | None
    status: str
    role_mode: str
    is_case_pack_unlocked: bool
    created_at: datetime


class DocumentView(BaseModel):
    id: uuid.UUID
    case_id: uuid.UUID
    mime_type: str
    file_size_bytes: int
    ocr_status: str
    redacted_text: str | None = None
    download_url: str | None = None


class ConsentPurpose(BaseModel):
    purpose_code: str = Field(min_length=3, max_length=80)
    consented: bool


class ConsentRequest(BaseModel):
    notice_version: str = Field(min_length=1, max_length=40)
    purposes: list[ConsentPurpose] = Field(min_length=1, max_length=20)


class ConsentView(BaseModel):
    purpose_code: str
    consented: bool
    consented_at: datetime
    withdrawn_at: datetime | None
    notice_version: str


class ErasureResponse(BaseModel):
    deleted_profile: bool
    deleted_cases: int
    deleted_documents: int
    deleted_analyses: int
    deleted_files: int
    audit_event_recorded: bool


class AnalysisBody(BaseModel):
    query: str = Field(min_length=3, max_length=5000)
    domain: str | None = None
    facts: dict[str, Any] = Field(default_factory=dict)
    case_id: uuid.UUID | None = None
    clarification_answers: dict[str, str] = Field(default_factory=dict)


class DraftBody(BaseModel):
    query: str = Field(min_length=3, max_length=5000)
    facts: dict[str, Any] = Field(default_factory=dict)
    case_id: uuid.UUID | None = None
    clarification_answers: dict[str, str] = Field(default_factory=dict)


SelfSelectableRole = Literal["citizen", "advocate", "student", "police_io"]


class ProfileOnboardingRequest(BaseModel):
    """Self-service profile fields.

    Institutional roles (police_admin, platform_admin) are provisioned by the
    platform and are deliberately absent from this schema, so a user can never
    post themselves into an administrative role.
    """

    full_name: str = Field(min_length=2, max_length=120)
    role: SelfSelectableRole
    preferred_language: str = Field(min_length=2, max_length=12)
    state_jurisdiction: str = Field(min_length=2, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    is_adult_confirmed: bool = False


class ProfileView(BaseModel):
    id: uuid.UUID
    role: str
    full_name: str
    preferred_language: str
    state_jurisdiction: str | None
    city: str | None
    is_adult_confirmed: bool


PaidPlanCode = Literal[
    "citizen_case_pack",
    "citizen_plus",
    "student",
    "advocate_pro",
]


class CheckoutRequest(BaseModel):
    plan_code: PaidPlanCode
    case_id: uuid.UUID | None = None


class CheckoutSessionView(BaseModel):
    key_id: str
    order_id: str | None
    subscription_id: str | None
    amount: int
    currency: str
    plan_code: str
    name: str
    description: str
