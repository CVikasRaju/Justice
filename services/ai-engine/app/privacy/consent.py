from __future__ import annotations

import uuid
from datetime import datetime

from psycopg.types.json import Jsonb

from app.config import Settings
from app.db import Database


class ConsentError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ConsentService:
    def __init__(self, database: Database, settings: Settings) -> None:
        self._database = database
        self._settings = settings

    @staticmethod
    def current_purpose(
        connection: object,
        user_id: uuid.UUID,
        purpose_code: str,
    ) -> bool:
        from typing import Any, cast

        conn = cast(Any, connection)
        row = conn.execute(
            "SELECT consented, withdrawn_at FROM public.consent_records "
            "WHERE user_id = %s AND purpose_code = %s "
            "ORDER BY consented_at DESC, id DESC LIMIT 1",
            (user_id, purpose_code),
        ).fetchone()
        return bool(row is not None and row["consented"] and row["withdrawn_at"] is None)

    def require(
        self,
        user_id: uuid.UUID,
        purpose_code: str,
        connection: object | None = None,
    ) -> None:
        if connection is not None:
            if not self.current_purpose(connection, user_id, purpose_code):
                raise ConsentError(
                    403,
                    f"Explicit consent is required for {purpose_code}",
                )
            return
        with self._database.connection() as conn:
            if not self.current_purpose(conn, user_id, purpose_code):
                raise ConsentError(
                    403,
                    f"Explicit consent is required for {purpose_code}",
                )

    def record(
        self,
        user_id: uuid.UUID,
        *,
        notice_version: str,
        purposes: list[tuple[str, bool]],
        ip_hash: str,
        user_agent: str | None,
    ) -> None:
        if notice_version != self._settings.consent_notice_version:
            raise ConsentError(400, "This privacy notice version is no longer current")

        with self._database.connection() as connection:
            profile = connection.execute(
                "SELECT is_adult_confirmed FROM public.profiles WHERE id = %s",
                (user_id,),
            ).fetchone()
            if profile is None:
                raise ConsentError(403, "Complete onboarding before recording consent")
            if not bool(profile["is_adult_confirmed"]):
                raise ConsentError(403, "Adult confirmation is required")

            for purpose_code, consented in purposes:
                connection.execute(
                    "INSERT INTO public.consent_records "
                    "(user_id, notice_version, purpose_code, consented, "
                    "withdrawn_at, ip_hash, user_agent) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (
                        user_id,
                        notice_version,
                        purpose_code,
                        consented,
                        None if consented else datetime.now().astimezone(),
                        ip_hash,
                        user_agent[:200] if user_agent else None,
                    ),
                )

    def history(self, user_id: uuid.UUID) -> list[dict[str, object]]:
        with self._database.connection() as connection:
            rows = connection.execute(
                "SELECT purpose_code, consented, consented_at, withdrawn_at, notice_version "
                "FROM public.consent_records WHERE user_id = %s "
                "ORDER BY consented_at DESC, id DESC",
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    @staticmethod
    def audit_consent(
        *,
        actor_user_id: uuid.UUID,
        purposes: list[tuple[str, bool]],
        ip_hash: str,
    ) -> dict[str, object]:
        return {
            "actor_user_id": actor_user_id,
            "purpose_count": len(purposes),
            "consented_purposes": [
                purpose for purpose, consented in purposes if consented
            ],
            "ip_hash": ip_hash,
        }


def serialize_metadata(metadata: dict[str, object]) -> Jsonb:
    return Jsonb(metadata)
