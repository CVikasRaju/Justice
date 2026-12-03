from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness probe",
    status_code=200,
)
async def health() -> HealthResponse:
    """Return a lightweight liveness response with no database dependency."""

    return HealthResponse(
        status="ok",
        service="nyayasetu-ai-engine",
        version="0.1.0",
    )
