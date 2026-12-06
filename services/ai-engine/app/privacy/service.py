from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import date, datetime
from typing import Any

from psycopg.types.json import Jsonb

from app.db import Database
from app.privacy.audit import AuditLogger
from app.storage.supabase_storage import StorageBackend


def _jsonable(value: Any) -> Any:  # noqa: ANN401
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    return value


def _user_hash(user_id: uuid.UUID) -> str:
    return hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()


_IP_SALT = secrets.token_hex(16)


def hash_ip(address: str | None) -> str:
    return hashlib.sha256(f"{_IP_SALT}:{address or 'unknown'}".encode()).hexdigest()


class PrivacyService:
    def __init__(
        self,
        database: Database,
        storage: StorageBackend,
        audit: AuditLogger,
    ) -> None:
        self._database = database
        self._storage = storage
        self._audit = audit

    def export(self, user_id: uuid.UUID) -> dict[str, Any]:
        with self._database.connection() as connection:
            profile = connection.execute(
                "SELECT * FROM public.profiles WHERE id = %s",
                (user_id,),
            ).fetchone()
            consents = connection.execute(
                "SELECT * FROM public.consent_records WHERE user_id = %s",
                (user_id,),
            ).fetchall()
            cases = connection.execute(
                "SELECT * FROM public.cases WHERE user_id = %s",
                (user_id,),
            ).fetchall()
            documents = connection.execute(
                "SELECT * FROM public.case_documents WHERE user_id = %s",
                (user_id,),
            ).fetchall()
            analyses = connection.execute(
                "SELECT * FROM public.case_analyses WHERE user_id = %s",
                (user_id,),
            ).fetchall()
            subscription = connection.execute(
                "SELECT * FROM public.subscriptions WHERE user_id = %s "
                "ORDER BY created_at DESC LIMIT 1",
                (user_id,),
            ).fetchone()
            invoices = connection.execute(
                "SELECT * FROM public.billing_invoices WHERE user_id = %s "
                "ORDER BY paid_at DESC",
                (user_id,),
            ).fetchall()

        return {
            "profile": _jsonable(profile),
            "consents": _jsonable([dict(row) for row in consents]),
            "cases": _jsonable([dict(row) for row in cases]),
            "documents": _jsonable([dict(row) for row in documents]),
            "analyses": _jsonable([dict(row) for row in analyses]),
            "subscription": _jsonable(subscription),
            "invoices": _jsonable([dict(row) for row in invoices]),
        }

    async def erase_account(self, user_id: uuid.UUID) -> dict[str, Any]:
        with self._database.connection() as connection:
            paths = [
                str(row["storage_path"])
                for row in connection.execute(
                    "SELECT storage_path FROM public.case_documents WHERE user_id = %s",
                    (user_id,),
                ).fetchall()
            ]
            counts = connection.execute(
                "SELECT "
                "(SELECT count(*) FROM public.cases WHERE user_id = %s) AS cases, "
                "(SELECT count(*) FROM public.case_documents WHERE user_id = %s) "
                "AS documents, "
                "(SELECT count(*) FROM public.case_analyses WHERE user_id = %s) "
                "AS analyses",
                (user_id, user_id, user_id),
            ).fetchone()

        deleted_files = 0
        for path in paths:
            await self._storage.delete(path)
            deleted_files += 1

        with self._database.connection() as connection:
            connection.execute(
                "UPDATE public.audit_logs SET actor_user_id = NULL "
                "WHERE actor_user_id = %s",
                (user_id,),
            )
            # Removing the auth identity cascades to the profile and its cases,
            # so the email and password cannot outlive the erasure. The explicit
            # profile delete is a fallback for an already-missing auth row.
            deleted_profile = (
                connection.execute(
                    "DELETE FROM auth.users WHERE id = %s RETURNING id",
                    (user_id,),
                ).fetchone()
                is not None
            )
            if not deleted_profile:
                deleted_profile = (
                    connection.execute(
                        "DELETE FROM public.profiles WHERE id = %s RETURNING id",
                        (user_id,),
                    ).fetchone()
                    is not None
                )
            connection.execute(
                "INSERT INTO public.audit_logs "
                "(actor_user_id, action, resource_type, resource_id, metadata) "
                "VALUES (NULL, 'PII_ERASURE', 'ACCOUNT', NULL, %s)",
                (
                    Jsonb(
                        {
                            "user_hash": _user_hash(user_id),
                            "deleted_documents": (
                                int(counts["documents"]) if counts is not None else 0
                            ),
                            "deleted_files": deleted_files,
                        }
                    ),
                ),
            )

        return {
            "deleted_profile": deleted_profile,
            "deleted_cases": int(counts["cases"]) if counts is not None else 0,
            "deleted_documents": int(counts["documents"]) if counts is not None else 0,
            "deleted_analyses": int(counts["analyses"]) if counts is not None else 0,
            "deleted_files": deleted_files,
            "audit_event_recorded": True,
        }
