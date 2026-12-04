from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from psycopg.types.json import Jsonb

from app.db import Database


@dataclass(frozen=True)
class PostgresAnalysisStore:
    database: Database

    def save(
        self,
        user_id: uuid.UUID,
        case_id: uuid.UUID,
        analysis_type: str,
        structured_output: dict[str, Any],
        verified_citations: list[dict[str, Any]],
        citation_verification_passed: bool,
        model_used: str,
    ) -> None:
        with self.database.connection() as connection:
            connection.execute(
                "INSERT INTO public.case_analyses "
                "(case_id, user_id, analysis_type, structured_output, "
                "verified_citations, citation_verification_passed, model_used) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    case_id,
                    user_id,
                    analysis_type,
                    Jsonb(structured_output),
                    Jsonb(verified_citations),
                    citation_verification_passed,
                    model_used,
                ),
            )
