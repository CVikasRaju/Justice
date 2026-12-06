from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.billing.razorpay_service import BillingError
from app.schemas import CheckoutRequest, CheckoutSessionView
from app.security.auth import get_current_user
from app.services import Services

router = APIRouter(tags=["billing"])


@router.post("/billing/checkout", response_model=CheckoutSessionView)
async def create_checkout(
    payload: CheckoutRequest,
    request: Request,
) -> CheckoutSessionView:
    user = get_current_user(request)
    services = request.app.state.services
    if not isinstance(services, Services) or services.billing is None:
        raise HTTPException(status_code=503, detail="Billing is unavailable")

    try:
        return await services.billing.create_checkout(
            user.id,
            payload.plan_code,
            case_id=payload.case_id,
        )
    except BillingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/billing/razorpay-webhook")
async def razorpay_webhook(request: Request) -> dict[str, Any]:
    """Razorpay calls this endpoint; the signature is the only credential."""

    services = request.app.state.services
    if not isinstance(services, Services) or services.billing is None:
        raise HTTPException(status_code=503, detail="Billing is unavailable")

    body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature")
    event_id = request.headers.get("X-Razorpay-Event-Id")

    try:
        result = await services.billing.handle_webhook(
            body,
            signature,
            event_id=event_id,
        )
    except BillingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    return {"status": result.status}
