from __future__ import annotations

import json
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.agents.schemas import AnalysisRequest, AnalysisResponse
from app.cases.service import CaseError
from app.orchestration.pipeline import UnverifiableOutputError
from app.routes.analysis import profile_role, role_mode_for
from app.security.auth import get_current_user
from app.security.entitlements import EntitlementError, Feature
from app.security.file_validator import FileValidationError
from app.services import Services

router = APIRouter(tags=["ocr"])


@router.post("/ocr/analyze", response_model=AnalysisResponse)
async def analyze_document(
    request: Request,
    file: Annotated[UploadFile, File()],
    query: Annotated[str, Form()] = "Analyze this case document and explain the applicable law.",
    facts: Annotated[str, Form()] = "{}",
    case_id: Annotated[str | None, Form()] = None,
) -> AnalysisResponse:
    user = get_current_user(request)
    services = request.app.state.services
    if (
        not isinstance(services, Services)
        or services.pipeline is None
        or services.entitlements is None
    ):
        raise HTTPException(status_code=503, detail="The AI engine is unavailable")

    parsed_case_id = None
    if case_id:
        import uuid

        try:
            parsed_case_id = uuid.UUID(case_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid case id") from exc

    try:
        services.entitlements.require(
            user.id,
            Feature.OCR_ANALYZE,
            case_id=parsed_case_id,
        )
    except EntitlementError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    if parsed_case_id is not None:
        if services.cases is None:
            raise HTTPException(status_code=503, detail="The case service is unavailable")
        try:
            services.cases.get(user.id, parsed_case_id)
        except CaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    try:
        data = await file.read()
        validated = services.validator.validate(
            file.filename or "upload",
            file.content_type,
            data,
        )
        extracted = services.ocr.extract(validated)
    except FileValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    redaction = services.pii.redact(extracted.text)
    try:
        facts_payload = json.loads(facts)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Facts must be valid JSON") from exc
    if not isinstance(facts_payload, dict):
        raise HTTPException(status_code=400, detail="Facts must be a JSON object")

    role = profile_role(services, user.id)
    try:
        return await services.pipeline.analyze(
            user.id,
            AnalysisRequest(
                role_mode=role_mode_for(role),
                query=query,
                facts=facts_payload,
                case_id=parsed_case_id,
                document_text=redaction.redacted_text,
            ),
        )
    except UnverifiableOutputError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
