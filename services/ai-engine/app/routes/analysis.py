from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, Request

from app.agents.schemas import AnalysisRequest, AnalysisResponse, RoleMode
from app.cases.service import CaseError
from app.orchestration.pipeline import UnverifiableOutputError
from app.privacy.consent import ConsentError
from app.schemas import AnalysisBody
from app.security.auth import get_current_user
from app.security.entitlements import EntitlementError, Feature
from app.services import Services

router = APIRouter(tags=["analysis"])


def role_mode_for(role: str) -> RoleMode:
    if role == "police_io":
        return "police_io"
    if role in {"advocate", "student"}:
        return "advocate"
    return "citizen"


def profile_role(services: Services, user_id: uuid.UUID) -> str:
    if services.database is None:
        raise HTTPException(status_code=503, detail="The database is unavailable")
    with services.database.connection() as connection:
        row = connection.execute(
            "SELECT role FROM public.profiles WHERE id = %s",
            (user_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=403, detail="Complete onboarding first")
    return str(row["role"])


@router.post("/analysis/analyze", response_model=AnalysisResponse)
async def analyze_text(payload: AnalysisBody, request: Request) -> AnalysisResponse:
    user = get_current_user(request)
    services = request.app.state.services
    if (
        not isinstance(services, Services)
        or services.pipeline is None
        or services.entitlements is None
    ):
        raise HTTPException(status_code=503, detail="The AI engine is unavailable")

    if services.rate_limiter is not None:
        services.rate_limiter.check(
            scope="ai",
            subject=str(user.id),
            limit=services.settings.rate_limit_ai_per_minute,
            window_seconds=60,
            detail="AI request rate limit exceeded. Please wait a minute.",
        )

    role = profile_role(services, user.id)
    if services.consent is not None:
        try:
            services.consent.require(user.id, "LEGAL_CASE_PROCESSING")
        except ConsentError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    # Advocate and student tools are paid; a free user is stopped here, before a
    # query is counted or the LLM is called.
    feature = (
        Feature.ADVOCATE_TOOLS
        if role in {"advocate", "student"}
        else Feature.BASIC_ANALYSIS
    )
    try:
        services.entitlements.require(user.id, feature)
    except EntitlementError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    if payload.case_id is not None:
        if services.cases is None:
            raise HTTPException(
                status_code=503,
                detail="The case service is unavailable",
            )
        try:
            services.cases.get(user.id, payload.case_id)
        except CaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    request_model = AnalysisRequest(
        role_mode=role_mode_for(role),
        query=payload.query,
        domain=payload.domain,
        facts=payload.facts,
        case_id=payload.case_id,
        clarification_answers=payload.clarification_answers,
    )
    try:
        return await services.pipeline.analyze(user.id, request_model)
    except UnverifiableOutputError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
