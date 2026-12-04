from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.privacy.consent import ConsentError
from app.privacy.service import hash_ip
from app.schemas import ConsentRequest, ConsentView, ErasureResponse
from app.security.auth import get_current_user
from app.services import Services

router = APIRouter(tags=["privacy"])


def _services(request: Request) -> Services:
    services = request.app.state.services
    if not isinstance(services, Services) or services.database is None:
        raise HTTPException(status_code=503, detail="The privacy service is unavailable")
    return services


@router.post("/privacy/consent", response_model=list[ConsentView], status_code=201)
async def record_consent(payload: ConsentRequest, request: Request) -> list[ConsentView]:
    user = get_current_user(request)
    services = _services(request)
    if services.privacy is None:
        raise HTTPException(status_code=503, detail="The privacy service is unavailable")

    from app.privacy.consent import ConsentService

    consent = ConsentService(services.database, services.settings)  # type: ignore[arg-type]
    try:
        consent.record(
            user.id,
            notice_version=payload.notice_version,
            purposes=[(item.purpose_code, item.consented) for item in payload.purposes],
            ip_hash=hash_ip(request.client.host if request.client else None),
            user_agent=request.headers.get("User-Agent"),
        )
    except ConsentError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    if services.audit is not None:
        services.audit.record(
            actor_user_id=user.id,
            action="CONSENT_RECORD",
            resource_type="CONSENT",
            ip_hash=hash_ip(request.client.host if request.client else None),
            metadata={
                "notice_version": payload.notice_version,
                "purpose_count": len(payload.purposes),
            },
        )

    rows = consent.history(user.id)
    return [
        ConsentView(
            purpose_code=str(row["purpose_code"]),
            consented=bool(row["consented"]),
            consented_at=row["consented_at"],
            withdrawn_at=row["withdrawn_at"],
            notice_version=str(row["notice_version"]),
        )
        for row in rows
    ]


@router.get("/privacy/consent", response_model=list[ConsentView])
async def list_consent(request: Request) -> list[ConsentView]:
    user = get_current_user(request)
    services = _services(request)
    if services.database is None:
        raise HTTPException(status_code=503, detail="The privacy service is unavailable")

    from app.privacy.consent import ConsentService

    consent = ConsentService(services.database, services.settings)
    rows = consent.history(user.id)
    return [
        ConsentView(
            purpose_code=str(row["purpose_code"]),
            consented=bool(row["consented"]),
            consented_at=row["consented_at"],
            withdrawn_at=row["withdrawn_at"],
            notice_version=str(row["notice_version"]),
        )
        for row in rows
    ]


@router.get("/privacy/export")
async def export_account(request: Request) -> dict[str, Any]:
    user = get_current_user(request)
    services = _services(request)
    if services.privacy is None:
        raise HTTPException(status_code=503, detail="The privacy service is unavailable")
    return services.privacy.export(user.id)


@router.delete("/privacy/erase-account", response_model=ErasureResponse)
async def erase_account(request: Request) -> ErasureResponse:
    user = get_current_user(request)
    services = _services(request)
    if services.privacy is None:
        raise HTTPException(status_code=503, detail="The privacy service is unavailable")
    result = await services.privacy.erase_account(user.id)
    return ErasureResponse(**result)
