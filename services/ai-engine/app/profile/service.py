"""Self-service onboarding profile.

The database trigger `enforce_profile_privileged_columns` blocks clients from
assigning their own role. Role assignment therefore belongs to the backend
service, which marks the transaction as the service role before writing and
still refuses any administrative role in the API schema.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, cast

from app.db import Database
from app.privacy.audit import AuditLogger
from app.schemas import ProfileOnboardingRequest, ProfileView

SELF_SELECTABLE_ROLES = frozenset({"citizen", "advocate", "student", "police_io"})

PROFILE_COLUMNS = (
    "id, role, full_name, preferred_language, state_jurisdiction, city, "
    "is_adult_confirmed"
)


class ProfileError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _profile_view(row: dict[str, Any]) -> ProfileView:
    return ProfileView(
        id=row["id"],
        role=str(row["role"]),
        full_name=str(row["full_name"]),
        preferred_language=str(row["preferred_language"]),
        state_jurisdiction=(
            str(row["state_jurisdiction"]) if row["state_jurisdiction"] else None
        ),
        city=str(row["city"]) if row["city"] else None,
        is_adult_confirmed=bool(row["is_adult_confirmed"]),
    )


@dataclass(frozen=True)
class ProfileService:
    database: Database
    audit: AuditLogger

    def _mark_service_role(self, connection: object) -> None:
        # The trigger trusts this transaction-local marker. Only the backend
        # holds a database connection, so a browser cannot set it.
        cast(Any, connection).execute(
            "SELECT set_config('request.jwt.claim.role', 'service_role', true)"
        )

    def get(self, user_id: uuid.UUID) -> ProfileView:
        with self.database.connection() as connection:
            row = connection.execute(
                "SELECT " + PROFILE_COLUMNS + " FROM public.profiles WHERE id = %s",
                (user_id,),
            ).fetchone()
        if row is None:
            raise ProfileError(404, "Complete onboarding before using the workspace")
        return _profile_view(row)

    def onboard(
        self,
        user_id: uuid.UUID,
        payload: ProfileOnboardingRequest,
    ) -> ProfileView:
        if payload.role not in SELF_SELECTABLE_ROLES:
            raise ProfileError(403, "This role cannot be self-selected")
        if not payload.is_adult_confirmed:
            raise ProfileError(403, "Adult confirmation is required")

        with self.database.connection() as connection:
            self._mark_service_role(connection)
            row = connection.execute(
                "INSERT INTO public.profiles "
                "(id, role, full_name, preferred_language, state_jurisdiction, "
                "city, is_adult_confirmed) "
                "VALUES (%s, %s::public.user_role, %s, %s, %s, %s, TRUE) "
                "ON CONFLICT (id) DO UPDATE SET "
                "role = EXCLUDED.role, "
                "full_name = EXCLUDED.full_name, "
                "preferred_language = EXCLUDED.preferred_language, "
                "state_jurisdiction = EXCLUDED.state_jurisdiction, "
                "city = EXCLUDED.city, "
                "is_adult_confirmed = TRUE, "
                "updated_at = NOW() "
                "RETURNING " + PROFILE_COLUMNS,
                (
                    user_id,
                    payload.role,
                    payload.full_name,
                    payload.preferred_language,
                    payload.state_jurisdiction,
                    payload.city,
                ),
            ).fetchone()
        if row is None:
            raise ProfileError(503, "The profile could not be saved")

        self.audit.record(
            actor_user_id=user_id,
            action="PROFILE_ONBOARD",
            resource_type="PROFILE",
            resource_id=str(user_id),
            metadata={
                "role": payload.role,
                "adult_confirmed": True,
                "language": payload.preferred_language,
            },
        )
        return _profile_view(row)
