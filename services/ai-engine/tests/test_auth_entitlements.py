import json
import time

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.phase2_support import Harness, citation, citizen_payload


def _body() -> dict[str, object]:
    return {
        "query": "IPC 420 cheating",
        "domain": "CRIMINAL",
        "facts": {
            "jurisdiction_state": "Karnataka",
            "fir_registered": True,
            "arrest_status": False,
        },
    }


def test_health_is_public(phase2: Harness) -> None:
    response = phase2.client.get("/api/v1/health")
    assert response.status_code == 200


def test_missing_token_is_unauthorized(phase2: Harness) -> None:
    response = phase2.client.post("/api/v1/analysis/analyze", json=_body())
    assert response.status_code == 401


def test_invalid_token_is_unauthorized(phase2: Harness) -> None:
    response = phase2.client.post(
        "/api/v1/analysis/analyze",
        headers={"Authorization": "Bearer not-a-jwt"},
        json=_body(),
    )
    assert response.status_code == 401


def test_expired_token_is_unauthorized(phase2: Harness) -> None:
    token = jwt.encode(
        {
            "sub": "11111111-1111-4111-8111-111111111111",
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int(time.time()) - 10,
        },
        phase2.settings.supabase_jwt_secret.get_secret_value(),  # type: ignore[union-attr]
        algorithm="HS256",
    )
    response = phase2.client.post(
        "/api/v1/analysis/analyze",
        headers={"Authorization": f"Bearer {token}"},
        json=_body(),
    )
    assert response.status_code == 401


def test_anon_role_claim_is_rejected(phase2: Harness) -> None:
    user = phase2.create_user()
    token = jwt.encode(
        {
            "sub": str(user.id),
            "aud": "authenticated",
            "role": "anon",
            "exp": int(time.time()) + 60,
        },
        phase2.settings.supabase_jwt_secret.get_secret_value(),  # type: ignore[union-attr]
        algorithm="HS256",
    )
    response = phase2.client.post(
        "/api/v1/analysis/analyze",
        headers={"Authorization": f"Bearer {token}"},
        json=_body(),
    )
    assert response.status_code == 401


def test_rs256_token_is_verified_with_jwks(
    phase2: Harness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = phase2.create_user(tier="advocate_pro")
    phase2.grant_consent(user)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    class SigningKey:
        key = public_key

    class JWKS:
        def get_signing_key_from_jwt(self, token: str) -> SigningKey:
            del token
            return SigningKey()

    verifier = phase2.services.auth
    monkeypatch.setattr(verifier, "_jwks", lambda: JWKS())
    token = jwt.encode(
        {
            "sub": str(user.id),
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int(time.time()) + 60,
        },
        private_key,
        algorithm="RS256",
    )
    payload = citizen_payload(citation("BNS_2023", "318"))
    phase2.llm.script(json.dumps(payload))

    response = phase2.client.post(
        "/api/v1/analysis/analyze",
        headers={"Authorization": f"Bearer {token}"},
        json=_body(),
    )
    assert response.status_code == 200, response.text


def test_free_user_is_blocked_on_the_fourth_daily_request(phase2: Harness) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)
    payload = citizen_payload(citation("BNS_2023", "318"))
    phase2.llm.script(json.dumps(payload), json.dumps(payload), json.dumps(payload))

    for expected in (200, 200, 200):
        response = phase2.client.post(
            "/api/v1/analysis/analyze",
            headers=user.headers,
            json=_body(),
        )
        assert response.status_code == expected, response.text

    blocked = phase2.client.post(
        "/api/v1/analysis/analyze",
        headers=user.headers,
        json=_body(),
    )
    assert blocked.status_code == 429
    assert "Daily free query limit" in blocked.json()["detail"]


def test_paid_user_is_not_subject_to_the_free_daily_cap(phase2: Harness) -> None:
    user = phase2.create_user(tier="advocate_pro")
    phase2.grant_consent(user)
    payload = citizen_payload(citation("BNS_2023", "318"))
    phase2.llm.script(*[json.dumps(payload) for _ in range(4)])

    for _ in range(4):
        response = phase2.client.post(
            "/api/v1/analysis/analyze",
            headers=user.headers,
            json=_body(),
        )
        assert response.status_code == 200, response.text


def test_draft_generation_accepts_clarification_answers(phase2: Harness) -> None:
    user = phase2.create_user(tier="citizen_plus")
    phase2.grant_consent(user)
    payload = citizen_payload(citation("BNS_2023", "318"))
    payload["draft"] = "To the Station House Officer,\n\nComplaint under BNS 318."
    phase2.llm.script(json.dumps(payload))

    first = phase2.client.post(
        "/api/v1/drafts/generate",
        headers=user.headers,
        json={"query": "Draft a complaint for cheating", "facts": {}},
    )
    assert first.status_code == 200, first.text
    assert first.json()["state"] == "CLARIFY"

    second = phase2.client.post(
        "/api/v1/drafts/generate",
        headers=user.headers,
        json={
            "query": "Draft a complaint for cheating",
            "facts": {},
            "clarification_answers": {
                "jurisdiction_state": "Karnataka",
                "fir_registered": "No",
                "arrest_status": "No",
            },
        },
    )
    assert second.status_code == 200, second.text
    body = second.json()
    assert body["state"] == "ANALYZE"
    assert body["output"]["draft"].startswith("To the Station House Officer")
