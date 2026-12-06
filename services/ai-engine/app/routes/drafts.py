from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.agents.schemas import AnalysisRequest, AnalysisResponse
from app.cases.service import CaseError
from app.orchestration.pipeline import UnverifiableOutputError
from app.privacy.consent import ConsentError
from app.routes.analysis import profile_role, role_mode_for
from app.schemas import DraftBody
from app.security.auth import get_current_user
from app.security.entitlements import EntitlementError, Feature
from app.services import Services

router = APIRouter(tags=["drafts"])


@router.post("/drafts/generate", response_model=AnalysisResponse)
async def generate_draft(payload: DraftBody, request: Request) -> AnalysisResponse:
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

    feature = (
        Feature.ADVOCATE_TOOLS
        if role in {"advocate", "student"}
        else Feature.DRAFT_GENERATE
    )
    try:
        services.entitlements.require(
            user.id,
            feature,
            case_id=payload.case_id,
        )
    except EntitlementError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    if payload.case_id is not None:
        if services.cases is None:
            raise HTTPException(status_code=503, detail="The case service is unavailable")
        try:
            services.cases.get(user.id, payload.case_id)
        except CaseError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    try:
        return await services.pipeline.analyze(
            user.id,
            AnalysisRequest(
                role_mode=role_mode_for(role),
                query=payload.query,
                facts=payload.facts,
                case_id=payload.case_id,
                clarification_answers=payload.clarification_answers,
                draft_requested=True,
            ),
        )
    except UnverifiableOutputError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
