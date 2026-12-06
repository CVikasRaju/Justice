from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.cases.service import CaseError
from app.schemas import CaseCreate, CaseUpdate, CaseView, DocumentView
from app.security.auth import get_current_user
from app.services import Services

router = APIRouter(tags=["cases"])


def _services(request: Request) -> Services:
    services = request.app.state.services
    if not isinstance(services, Services) or services.cases is None:
        raise HTTPException(status_code=503, detail="The case service is unavailable")
    return services


@router.post("/cases", response_model=CaseView, status_code=201)
async def create_case(payload: CaseCreate, request: Request) -> CaseView:
    user = get_current_user(request)
    services = _services(request)
    try:
        assert services.cases is not None
        return services.cases.create(user.id, payload)
    except CaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/cases/{case_id}", response_model=CaseView)
async def get_case(case_id: uuid.UUID, request: Request) -> CaseView:
    user = get_current_user(request)
    services = _services(request)
    try:
        assert services.cases is not None
        return services.cases.get(user.id, case_id)
    except CaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.patch("/cases/{case_id}", response_model=CaseView)
async def update_case(
    case_id: uuid.UUID,
    payload: CaseUpdate,
    request: Request,
) -> CaseView:
    user = get_current_user(request)
    services = _services(request)
    try:
        assert services.cases is not None
        return services.cases.update(user.id, case_id, payload)
    except CaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.delete("/cases/{case_id}", status_code=204)
async def delete_case(case_id: uuid.UUID, request: Request) -> None:
    user = get_current_user(request)
    services = _services(request)
    try:
        assert services.cases is not None
        await services.cases.delete(user.id, case_id)
    except CaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.post("/cases/{case_id}/documents", response_model=DocumentView, status_code=201)
async def upload_document(
    case_id: uuid.UUID,
    request: Request,
    file: Annotated[UploadFile, File()],
) -> DocumentView:
    user = get_current_user(request)
    services = _services(request)
    if services.rate_limiter is not None:
        services.rate_limiter.check(
            scope="ocr",
            subject=str(user.id),
            limit=services.settings.rate_limit_ocr_per_ten_minutes,
            window_seconds=600,
            detail="OCR upload rate limit exceeded (5 uploads per 10 minutes).",
        )
    try:
        assert services.cases is not None
        data = await file.read()
        return await services.cases.add_document(
            user.id,
            case_id,
            filename=file.filename or "upload",
            content_type=file.content_type,
            data=data,
        )
    except CaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/documents/{document_id}", response_model=DocumentView)
async def get_document(document_id: uuid.UUID, request: Request) -> DocumentView:
    user = get_current_user(request)
    services = _services(request)
    try:
        assert services.cases is not None
        return await services.cases.get_document(user.id, document_id)
    except CaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(document_id: uuid.UUID, request: Request) -> None:
    user = get_current_user(request)
    services = _services(request)
    try:
        assert services.cases is not None
        await services.cases.delete_document(user.id, document_id)
    except CaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
