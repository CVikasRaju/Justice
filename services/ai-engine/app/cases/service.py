from __future__ import annotations

import uuid
from typing import Any

from psycopg.types.json import Jsonb

from app.config import Settings
from app.db import Database
from app.ocr.extractor import OCRUnavailableError, PDFOCRExtractor
from app.privacy.audit import AuditLogger
from app.privacy.consent import ConsentError, ConsentService
from app.schemas import CaseCreate, CaseUpdate, CaseView, DocumentView
from app.security.entitlements import EntitlementError, EntitlementService, Feature
from app.security.file_validator import FileValidationError, FileValidator
from app.security.pii_redactor import PIIRedactor
from app.storage.supabase_storage import StorageBackend, random_document_path

CASE_COLUMNS = (
    "id, title, domain, jurisdiction_state, status, role_mode, "
    "is_case_pack_unlocked, created_at"
)


class CaseError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _case_view(row: dict[str, Any]) -> CaseView:
    return CaseView(
        id=row["id"],
        title=str(row["title"]),
        domain=str(row["domain"]),
        jurisdiction_state=(
            str(row["jurisdiction_state"]) if row["jurisdiction_state"] else None
        ),
        status=str(row["status"]),
        role_mode=str(row["role_mode"]),
        is_case_pack_unlocked=bool(row["is_case_pack_unlocked"]),
        created_at=row["created_at"],
    )


class CaseService:
    def __init__(
        self,
        *,
        database: Database,
        settings: Settings,
        consent: ConsentService,
        entitlements: EntitlementService,
        validator: FileValidator,
        ocr: PDFOCRExtractor,
        redactor: PIIRedactor,
        storage: StorageBackend,
        audit: AuditLogger,
    ) -> None:
        self._database = database
        self._settings = settings
        self._consent = consent
        self._entitlements = entitlements
        self._validator = validator
        self._ocr = ocr
        self._redactor = redactor
        self._storage = storage
        self._audit = audit

    def _profile_role(self, connection: object, user_id: uuid.UUID) -> str:
        from typing import cast

        conn = cast(Any, connection)
        row = conn.execute(
            "SELECT role, is_adult_confirmed FROM public.profiles WHERE id = %s",
            (user_id,),
        ).fetchone()
        if row is None:
            raise CaseError(403, "Complete onboarding before creating a case")
        if not bool(row["is_adult_confirmed"]):
            raise CaseError(403, "Adult confirmation is required")
        return str(row["role"])

    def create(self, user_id: uuid.UUID, payload: CaseCreate) -> CaseView:
        with self._database.connection() as connection:
            role = self._profile_role(connection, user_id)
            try:
                self._consent.require(
                    user_id,
                    "LEGAL_CASE_PROCESSING",
                    connection=connection,
                )
            except ConsentError as exc:
                raise CaseError(exc.status_code, exc.detail) from exc

            row = connection.execute(
                "INSERT INTO public.cases "
                "(user_id, role_mode, title, domain, jurisdiction_state, intake_facts) "
                "VALUES (%s, %s::public.user_role, %s, %s, %s, %s) "
                "RETURNING " + CASE_COLUMNS,
                (
                    user_id,
                    role,
                    payload.title,
                    payload.domain,
                    payload.jurisdiction_state,
                    Jsonb(payload.intake_facts),
                ),
            ).fetchone()
        if row is None:
            raise CaseError(503, "The case could not be created")

        self._audit.record(
            actor_user_id=user_id,
            action="CASE_CREATE",
            resource_type="CASE",
            resource_id=str(row["id"]),
        )
        return _case_view(row)

    def _owned_case(
        self,
        connection: object,
        user_id: uuid.UUID,
        case_id: uuid.UUID,
    ) -> dict[str, Any]:
        from typing import cast

        conn = cast(Any, connection)
        row = conn.execute(
            "SELECT " + CASE_COLUMNS + " FROM public.cases "
            "WHERE id = %s AND user_id = %s",
            (case_id, user_id),
        ).fetchone()
        if row is None:
            raise CaseError(404, "Case not found")
        return dict(row)

    def get(self, user_id: uuid.UUID, case_id: uuid.UUID) -> CaseView:
        with self._database.connection() as connection:
            row = self._owned_case(connection, user_id, case_id)
            try:
                self._consent.require(
                    user_id,
                    "LEGAL_CASE_PROCESSING",
                    connection=connection,
                )
            except ConsentError as exc:
                raise CaseError(exc.status_code, exc.detail) from exc
        return _case_view(row)

    def update(
        self,
        user_id: uuid.UUID,
        case_id: uuid.UUID,
        payload: CaseUpdate,
    ) -> CaseView:
        with self._database.connection() as connection:
            self._owned_case(connection, user_id, case_id)
            try:
                self._consent.require(
                    user_id,
                    "LEGAL_CASE_PROCESSING",
                    connection=connection,
                )
            except ConsentError as exc:
                raise CaseError(exc.status_code, exc.detail) from exc

            values: list[Any] = []
            assignments: list[str] = []
            if payload.title is not None:
                assignments.append("title = %s")
                values.append(payload.title)
            if payload.intake_facts is not None:
                assignments.append("intake_facts = %s")
                values.append(Jsonb(payload.intake_facts))
            if payload.status is not None:
                assignments.append("status = %s")
                values.append(payload.status)
            if assignments:
                values.extend([case_id, user_id])
                connection.execute(
                    "UPDATE public.cases SET "
                    + ", ".join(assignments)
                    + ", updated_at = NOW() WHERE id = %s AND user_id = %s",
                    values,
                )
            row = self._owned_case(connection, user_id, case_id)

        self._audit.record(
            actor_user_id=user_id,
            action="CASE_UPDATE",
            resource_type="CASE",
            resource_id=str(case_id),
        )
        return _case_view(row)

    async def delete(self, user_id: uuid.UUID, case_id: uuid.UUID) -> None:
        with self._database.connection() as connection:
            self._owned_case(connection, user_id, case_id)
            try:
                self._consent.require(
                    user_id,
                    "LEGAL_CASE_PROCESSING",
                    connection=connection,
                )
            except ConsentError as exc:
                raise CaseError(exc.status_code, exc.detail) from exc
            paths = [
                str(row["storage_path"])
                for row in connection.execute(
                    "SELECT storage_path FROM public.case_documents "
                    "WHERE case_id = %s AND user_id = %s",
                    (case_id, user_id),
                ).fetchall()
            ]

        for path in paths:
            await self._storage.delete(path)

        with self._database.connection() as connection:
            connection.execute(
                "DELETE FROM public.cases WHERE id = %s AND user_id = %s",
                (case_id, user_id),
            )

        self._audit.record(
            actor_user_id=user_id,
            action="CASE_DELETE",
            resource_type="CASE",
            resource_id=str(case_id),
        )

    async def add_document(
        self,
        user_id: uuid.UUID,
        case_id: uuid.UUID,
        *,
        filename: str,
        content_type: str | None,
        data: bytes,
    ) -> DocumentView:
        with self._database.connection() as connection:
            self._owned_case(connection, user_id, case_id)
            try:
                self._consent.require(
                    user_id,
                    "DOCUMENT_OCR",
                    connection=connection,
                )
            except ConsentError as exc:
                raise CaseError(exc.status_code, exc.detail) from exc

        try:
            self._entitlements.require(user_id, Feature.OCR_ANALYZE, case_id=case_id)
        except EntitlementError as exc:
            raise CaseError(exc.status_code, exc.detail) from exc

        try:
            validated = self._validator.validate(filename, content_type, data)
            extracted = self._ocr.extract(validated)
        except FileValidationError as exc:
            raise CaseError(exc.status_code, exc.detail) from exc
        except OCRUnavailableError as exc:
            raise CaseError(exc.status_code, exc.detail) from exc

        redaction = self._redactor.redact(extracted.text)
        storage_path = random_document_path(validated.extension)
        await self._storage.upload(storage_path, validated.data, validated.mime_type)

        with self._database.connection() as connection:
            row = connection.execute(
                "INSERT INTO public.case_documents "
                "(case_id, user_id, storage_path, mime_type, file_size_bytes, "
                "ocr_status, extracted_text_redacted) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) "
                "RETURNING id, case_id, mime_type, file_size_bytes, ocr_status, "
                "extracted_text_redacted",
                (
                    case_id,
                    user_id,
                    storage_path,
                    validated.mime_type,
                    len(validated.data),
                    "COMPLETE",
                    redaction.redacted_text,
                ),
            ).fetchone()
        if row is None:
            raise CaseError(503, "The document metadata could not be stored")

        download_url = await self._storage.signed_url(storage_path, 60)
        self._audit.record(
            actor_user_id=user_id,
            action="DOC_UPLOAD",
            resource_type="DOCUMENT",
            resource_id=str(row["id"]),
            metadata={"ocr_used": extracted.used_ocr},
        )
        return DocumentView(
            id=row["id"],
            case_id=row["case_id"],
            mime_type=str(row["mime_type"]),
            file_size_bytes=int(row["file_size_bytes"]),
            ocr_status=str(row["ocr_status"]),
            redacted_text=(
                str(row["extracted_text_redacted"])
                if row["extracted_text_redacted"] is not None
                else None
            ),
            download_url=download_url,
        )

    async def get_document(
        self,
        user_id: uuid.UUID,
        document_id: uuid.UUID,
    ) -> DocumentView:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT d.id, d.case_id, d.mime_type, d.file_size_bytes, "
                "d.ocr_status, d.extracted_text_redacted, d.storage_path "
                "FROM public.case_documents d "
                "JOIN public.cases c ON c.id = d.case_id "
                "WHERE d.id = %s AND d.user_id = %s AND c.user_id = %s",
                (document_id, user_id, user_id),
            ).fetchone()
            if row is None:
                raise CaseError(404, "Document not found")
            try:
                self._consent.require(
                    user_id,
                    "DOCUMENT_OCR",
                    connection=connection,
                )
            except ConsentError as exc:
                raise CaseError(exc.status_code, exc.detail) from exc

        download_url = await self._storage.signed_url(str(row["storage_path"]), 60)
        return DocumentView(
            id=row["id"],
            case_id=row["case_id"],
            mime_type=str(row["mime_type"]),
            file_size_bytes=int(row["file_size_bytes"]),
            ocr_status=str(row["ocr_status"]),
            redacted_text=(
                str(row["extracted_text_redacted"])
                if row["extracted_text_redacted"] is not None
                else None
            ),
            download_url=download_url,
        )

    async def delete_document(self, user_id: uuid.UUID, document_id: uuid.UUID) -> None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT d.storage_path FROM public.case_documents d "
                "JOIN public.cases c ON c.id = d.case_id "
                "WHERE d.id = %s AND d.user_id = %s AND c.user_id = %s",
                (document_id, user_id, user_id),
            ).fetchone()
            if row is None:
                raise CaseError(404, "Document not found")
            try:
                self._consent.require(
                    user_id,
                    "DOCUMENT_OCR",
                    connection=connection,
                )
            except ConsentError as exc:
                raise CaseError(exc.status_code, exc.detail) from exc
            storage_path = str(row["storage_path"])

        await self._storage.delete(storage_path)
        with self._database.connection() as connection:
            connection.execute(
                "DELETE FROM public.case_documents WHERE id = %s AND user_id = %s",
                (document_id, user_id),
            )

        self._audit.record(
            actor_user_id=user_id,
            action="DOC_DELETE",
            resource_type="DOCUMENT",
            resource_id=str(document_id),
        )
