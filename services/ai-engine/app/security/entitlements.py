"""Server-side entitlements.

The client can never promote itself. Tier and usage are read from PostgreSQL
inside a transaction with an advisory lock, so forged JSON headers are ignored
and concurrent free-tier requests cannot exceed the daily quota.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any

from app.config import Settings
from app.db import Database


class Feature(StrEnum):
    BASIC_ANALYSIS = "BASIC_ANALYSIS"
    OCR_ANALYZE = "OCR_ANALYZE"
    DRAFT_GENERATE = "DRAFT_GENERATE"
    ADVOCATE_TOOLS = "ADVOCATE_TOOLS"


PAID_TIERS = frozenset(
    {
        "citizen_case_pack",
        "citizen_plus",
        "student",
        "advocate_pro",
        "police_station",
    }
)
PAYWALLED_FEATURES = frozenset({Feature.OCR_ANALYZE, Feature.DRAFT_GENERATE})
# Advocate and student workspaces are paid tools, never a free-tier feature.
ADVOCATE_TIERS = frozenset({"student", "advocate_pro"})


class EntitlementError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class Entitlement:
    tier: str
    feature: Feature
    remaining_queries: int | None = None


class EntitlementService:
    def __init__(self, database: Database, settings: Settings) -> None:
        self._database = database
        self._settings = settings

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC)

    def _lock_subscription(
        self,
        connection: object,
        user_id: uuid.UUID,
    ) -> dict[str, Any]:
        # `connection` is a psycopg connection; typed as object to keep this
        # helper honest without importing a protocol just for one call.
        from typing import Any, cast

        conn = cast(Any, connection)
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s::text, 0))",
            (str(user_id),),
        )
        row = conn.execute(
            "SELECT id, tier, status, daily_query_count, daily_query_reset_at "
            "FROM public.subscriptions WHERE user_id = %s "
            "ORDER BY created_at DESC LIMIT 1 FOR UPDATE",
            (user_id,),
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO public.subscriptions (user_id, tier) VALUES (%s, 'free')",
                (user_id,),
            )
            row = conn.execute(
                "SELECT id, tier, status, daily_query_count, daily_query_reset_at "
                "FROM public.subscriptions WHERE user_id = %s "
                "ORDER BY created_at DESC LIMIT 1 FOR UPDATE",
                (user_id,),
            ).fetchone()
        if row is None:
            raise EntitlementError(503, "Entitlements are unavailable")
        return dict(row)

    def _case_pack_active(
        self,
        connection: object,
        user_id: uuid.UUID,
        case_id: uuid.UUID,
    ) -> bool:
        from typing import Any, cast

        conn = cast(Any, connection)
        row = conn.execute(
            "SELECT is_case_pack_unlocked, case_pack_expires_at "
            "FROM public.cases WHERE id = %s AND user_id = %s",
            (case_id, user_id),
        ).fetchone()
        if row is None or not bool(row["is_case_pack_unlocked"]):
            return False
        expires_at = row["case_pack_expires_at"]
        return expires_at is None or expires_at > self._now()

    @staticmethod
    def _check_profile(connection: object, user_id: uuid.UUID) -> None:
        from typing import Any, cast

        conn = cast(Any, connection)
        row = conn.execute(
            "SELECT is_adult_confirmed FROM public.profiles WHERE id = %s",
            (user_id,),
        ).fetchone()
        if row is None:
            raise EntitlementError(403, "Complete onboarding before using AI features")
        if not bool(row["is_adult_confirmed"]):
            raise EntitlementError(403, "Adult confirmation is required")

    def require(
        self,
        user_id: uuid.UUID,
        feature: Feature,
        case_id: uuid.UUID | None = None,
    ) -> Entitlement:
        with self._database.connection() as connection:
            self._check_profile(connection, user_id)
            row = self._lock_subscription(connection, user_id)

            tier = str(row["tier"])
            status = str(row["status"])
            if status != "active":
                raise EntitlementError(403, "Your subscription is not active")

            if feature is Feature.ADVOCATE_TOOLS:
                if tier not in ADVOCATE_TIERS:
                    raise EntitlementError(
                        403,
                        "Advocate Pro or Student is required for advocate tools",
                    )
                return Entitlement(tier=tier, feature=feature)

            if feature in PAYWALLED_FEATURES:
                if tier == "free":
                    if case_id is None or not self._case_pack_active(
                        connection,
                        user_id,
                        case_id,
                    ):
                        raise EntitlementError(403, "Payment required for this feature")
                    if feature is Feature.DRAFT_GENERATE:
                        from typing import cast

                        conn = cast(Any, connection)
                        draft_row = conn.execute(
                            "SELECT count(*) AS cnt FROM public.case_analyses "
                            "WHERE case_id = %s AND user_id = %s "
                            "AND structured_output->>'draft' IS NOT NULL",
                            (case_id, user_id),
                        ).fetchone()
                        if draft_row is not None and int(draft_row["cnt"]) >= 5:
                            raise EntitlementError(
                                403,
                                "Case Pack draft limit reached (5 drafts per case). "
                                "Upgrade to Citizen Plus for unlimited drafts.",
                            )
                return Entitlement(tier=tier, feature=feature)

            if feature is not Feature.BASIC_ANALYSIS:
                raise EntitlementError(403, "Unknown feature")

            if tier != "free":
                return Entitlement(tier=tier, feature=feature)

            now = self._now()
            reset_at = row["daily_query_reset_at"]
            count = int(row["daily_query_count"])
            if not isinstance(reset_at, datetime) or reset_at <= now:
                count = 0
                reset_at = now + timedelta(days=1)

            limit = self._settings.rate_limit_free_queries_per_day
            if count >= limit:
                raise EntitlementError(
                    429,
                    "Daily free query limit reached. Upgrade for more queries.",
                )

            from typing import cast

            conn = cast(Any, connection)
            conn.execute(
                "UPDATE public.subscriptions "
                "SET daily_query_count = %s, daily_query_reset_at = %s, "
                "updated_at = NOW() WHERE id = %s",
                (count + 1, reset_at, row["id"]),
            )
            return Entitlement(
                tier=tier,
                feature=feature,
                remaining_queries=max(limit - count - 1, 0),
            )
