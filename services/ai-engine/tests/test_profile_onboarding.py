import time
import uuid
from dataclasses import replace
from typing import Any

import jwt
import psycopg
from psycopg.rows import dict_row

from tests.phase2_support import Harness, TestUser


def _auth_user(phase2: Harness) -> TestUser:
    """Create an auth identity with no profile row yet."""

    user_id = uuid.uuid4()
    with psycopg.connect(phase2.database_url) as connection:
        connection.execute("INSERT INTO auth.users (id) VALUES (%s)", (user_id,))
    token = jwt.encode(
        {
            "sub": str(user_id),
            "aud": "authenticated",
            "role": "authenticated",
            "email": "onboarding@example.com",
            "exp": int(time.time()) + 3600,
        },
        phase2.settings.supabase_jwt_secret.get_secret_value(),  # type: ignore[union-attr]
        algorithm="HS256",
    )
    return TestUser(
        id=user_id,
        token=token,
        headers={"Authorization": f"Bearer {token}"},
    )


def _payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "full_name": "Asha Rao",
        "role": "citizen",
        "preferred_language": "en",
        "state_jurisdiction": "Karnataka",
        "city": "Bengaluru",
        "is_adult_confirmed": True,
    }
    payload.update(overrides)
    return payload


def _profile_row(phase2: Harness, user_id: uuid.UUID) -> dict[str, Any] | None:
    with psycopg.connect(phase2.database_url) as connection:
        connection.row_factory = dict_row
        return connection.execute(
            "SELECT role, full_name, is_adult_confirmed "
            "FROM public.profiles WHERE id = %s",
            (user_id,),
        ).fetchone()


def test_onboarding_requires_a_verified_user_token(phase2: Harness) -> None:
    response = phase2.client.post("/api/v1/profile/onboarding", json=_payload())

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


def test_profile_is_absent_before_onboarding(phase2: Harness) -> None:
    user = _auth_user(phase2)

    response = phase2.client.get("/api/v1/profile", headers=user.headers)

    assert response.status_code == 404


def test_onboarding_requires_explicit_adult_confirmation(phase2: Harness) -> None:
    user = _auth_user(phase2)

    response = phase2.client.post(
        "/api/v1/profile/onboarding",
        headers=user.headers,
        json=_payload(is_adult_confirmed=False),
    )

    assert response.status_code == 403
    assert "Adult confirmation" in response.json()["detail"]
    assert _profile_row(phase2, user.id) is None


def test_administrative_roles_cannot_be_self_selected(phase2: Harness) -> None:
    user = _auth_user(phase2)

    for role in ("platform_admin", "police_admin", "service_role"):
        response = phase2.client.post(
            "/api/v1/profile/onboarding",
            headers=user.headers,
            json=_payload(role=role),
        )
        assert response.status_code == 422, role

    assert _profile_row(phase2, user.id) is None


def test_onboarding_sets_a_self_selectable_role_and_audits_it(
    phase2: Harness,
) -> None:
    user = _auth_user(phase2)

    response = phase2.client.post(
        "/api/v1/profile/onboarding",
        headers=user.headers,
        json=_payload(role="advocate", preferred_language="kn"),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == str(user.id)
    assert body["role"] == "advocate"
    assert body["is_adult_confirmed"] is True
    assert body["preferred_language"] == "kn"

    row = _profile_row(phase2, user.id)
    assert row == {
        "role": "advocate",
        "full_name": "Asha Rao",
        "is_adult_confirmed": True,
    }

    with psycopg.connect(phase2.database_url) as connection:
        audit = connection.execute(
            "SELECT action, metadata FROM public.audit_logs "
            "WHERE actor_user_id = %s AND action = 'PROFILE_ONBOARD'",
            (user.id,),
        ).fetchone()
    assert audit is not None
    assert audit[1]["role"] == "advocate"

    fetched = phase2.client.get("/api/v1/profile", headers=user.headers)
    assert fetched.status_code == 200
    assert fetched.json()["role"] == "advocate"


def test_onboarding_can_update_its_own_profile_without_privileged_roles(
    phase2: Harness,
) -> None:
    user = _auth_user(phase2)
    first = phase2.client.post(
        "/api/v1/profile/onboarding",
        headers=user.headers,
        json=_payload(role="student", full_name="Asha R"),
    )
    assert first.status_code == 200

    updated = phase2.client.post(
        "/api/v1/profile/onboarding",
        headers=user.headers,
        json=_payload(role="police_io", full_name="Asha Rao IPS", city="Mysuru"),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["role"] == "police_io"
    assert updated.json()["full_name"] == "Asha Rao IPS"
    assert updated.json()["city"] == "Mysuru"

    escalation = phase2.client.post(
        "/api/v1/profile/onboarding",
        headers=user.headers,
        json=_payload(role="police_admin"),
    )
    assert escalation.status_code == 422
    persisted = _profile_row(phase2, user.id)
    assert persisted is not None
    assert persisted["role"] == "police_io"


def test_onboarded_profile_can_create_a_case_after_consent(phase2: Harness) -> None:
    user = _auth_user(phase2)
    onboarding = phase2.client.post(
        "/api/v1/profile/onboarding",
        headers=user.headers,
        json=_payload(role="advocate"),
    )
    assert onboarding.status_code == 200
    phase2.grant_consent(user)

    created = phase2.client.post(
        "/api/v1/cases",
        headers=user.headers,
        json={
            "title": "Onboarding smoke case",
            "domain": "CRIMINAL",
            "jurisdiction_state": "Karnataka",
            "intake_facts": {"fir_registered": False, "arrest_status": False},
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["role_mode"] == "advocate"


def test_unavailable_profile_service_returns_service_unavailable(
    phase2: Harness,
) -> None:
    user = phase2.create_user()
    phase2.client.app.state.services = replace(  # type: ignore[union-attr]
        phase2.services,
        profile=None,
    )

    response = phase2.client.get("/api/v1/profile", headers=user.headers)

    assert response.status_code == 503
