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
