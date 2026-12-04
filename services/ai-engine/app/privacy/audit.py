"""Append-only access and erasure audit writer."""

from __future__ import annotations

import uuid
from typing import Any

from psycopg.types.json import Jsonb

from app.db import Database


class AuditLogger:
    """Insert-only; no API or service may update or delete these rows."""

    def __init__(self, database: Database) -> None:
        self._database = database

    def record(
        self,
        *,
        actor_user_id: uuid.UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        ip_hash: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        with self._database.connection() as connection:
            connection.execute(
                "INSERT INTO public.audit_logs "
                "(actor_user_id, action, resource_type, resource_id, ip_hash, metadata) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    actor_user_id,
                    action,
                    resource_type,
                    resource_id,
                    ip_hash,
                    Jsonb(metadata or {}),
                ),
            )
