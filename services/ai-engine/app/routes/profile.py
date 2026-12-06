from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.profile.service import ProfileError, ProfileService
from app.schemas import ProfileOnboardingRequest, ProfileView
from app.security.auth import get_current_user
from app.services import Services

router = APIRouter(tags=["profile"])


def _profile(request: Request) -> ProfileService:
    services = request.app.state.services
    if not isinstance(services, Services) or services.profile is None:
        raise HTTPException(status_code=503, detail="The profile service is unavailable")
    return services.profile


@router.get("/profile", response_model=ProfileView)
async def get_profile(request: Request) -> ProfileView:
    user = get_current_user(request)
    try:
        return _profile(request).get(user.id)
    except ProfileError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/profile/onboarding", response_model=ProfileView)
async def onboard_profile(
    payload: ProfileOnboardingRequest,
    request: Request,
) -> ProfileView:
    user = get_current_user(request)
    services = request.app.state.services
    if isinstance(services, Services) and services.rate_limiter is not None:
        client_host = request.client.host if request.client else "unknown"
        services.rate_limiter.check(
            scope="auth",
            subject=f"{client_host}:{user.id}",
            limit=services.settings.rate_limit_auth_per_minute,
            window_seconds=60,
            detail="Too many profile updates. Please wait a minute.",
        )
    try:
        return _profile(request).onboard(user.id, payload)
    except ProfileError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
