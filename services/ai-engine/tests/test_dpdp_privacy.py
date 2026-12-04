import asyncio

import psycopg
from psycopg.types.json import Jsonb

from app.agents.schemas import AnalysisRequest
from tests.phase2_support import Harness, citation, citizen_payload


def test_zero_raw_pii_reaches_the_mocked_llm(phase2: Harness) -> None:
    user = phase2.create_user(tier="advocate_pro")
    phase2.llm.script(citizen_payload(citation("BNS", "318")))

    response = asyncio.run(
        phase2.services.pipeline.analyze(  # type: ignore[union-attr]
            user.id,
            AnalysisRequest(
                role_mode="citizen",
                query=(
                    "My Aadhaar is 2345 6789 0123, PAN ABCDE1234F, "
                    "phone +91 9876543210, email victim@example.com. "
                    "Explain IPC 420 cheating."
                ),
                domain="CRIMINAL",
                facts={
                    "jurisdiction_state": "Karnataka",
                    "fir_registered": True,
                    "arrest_status": False,
                    "complainant": "Shri Ravi Kumar",
                },
                document_text="Address: 12 MG Road, Bengaluru 560001",
            ),
        )
    )

    assert response.citation_verification_passed is True
    all_messages = "\n".join(
        message["content"]
        for conversation in phase2.llm.messages_seen
        for message in conversation
    )
    for raw in (
        "2345 6789 0123",
        "ABCDE1234F",
        "+91 9876543210",
        "victim@example.com",
        "Shri Ravi Kumar",
        "12 MG Road",
    ):
        assert raw not in all_messages

    for placeholder in ("[AADHAAR_1]", "[PAN_1]", "[PHONE_1]", "[EMAIL_1]"):
        assert placeholder in all_messages


def test_case_creation_is_blocked_until_explicit_consent_is_recorded(phase2: Harness) -> None:
    user = phase2.create_user(tier="free")

    blocked = phase2.client.post(
        "/api/v1/cases",
        headers=user.headers,
        json={
            "title": "Unconsented case",
            "domain": "CRIMINAL",
            "jurisdiction_state": "Karnataka",
        },
    )
    assert blocked.status_code == 403
    assert "consent" in blocked.json()["detail"].lower()

    phase2.grant_consent(user)
    created = phase2.client.post(
        "/api/v1/cases",
        headers=user.headers,
        json={
            "title": "Consented case",
            "domain": "CRIMINAL",
            "jurisdiction_state": "Karnataka",
        },
    )
    assert created.status_code == 201

    with psycopg.connect(phase2.database_url) as connection:
        count = connection.execute(
            "SELECT count(*) FROM public.consent_records WHERE user_id = %s",
            (user.id,),
        ).fetchone()
    assert count is not None and int(count[0]) == 2


def test_cascading_erasure_removes_private_data_and_records_an_anonymized_event(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="advocate_pro")
    phase2.grant_consent(user)
    case_id = phase2.create_case(user)
    document = phase2.upload_pdf(user, case_id, "Private FIR text")
    document_id = document["id"]

    with psycopg.connect(phase2.database_url) as connection:
        connection.execute(
            "INSERT INTO public.case_analyses "
            "(case_id, user_id, analysis_type, structured_output, "
            "verified_citations, citation_verification_passed, model_used) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                case_id,
                user.id,
                "TEST",
                Jsonb({}),
                Jsonb([]),
                True,
                "test-model",
            ),
        )

    erased = phase2.client.delete(
        "/api/v1/privacy/erase-account",
        headers=user.headers,
    )
    assert erased.status_code == 200, erased.text
    body = erased.json()
    assert body["deleted_profile"] is True
    assert body["deleted_cases"] == 1
    assert body["deleted_documents"] == 1
    assert body["deleted_analyses"] == 1
    assert body["deleted_files"] == 1
    assert body["audit_event_recorded"] is True

    with psycopg.connect(phase2.database_url) as connection:
        counts = connection.execute(
            "SELECT "
            "(SELECT count(*) FROM public.profiles WHERE id = %s), "
            "(SELECT count(*) FROM public.cases WHERE id = %s), "
            "(SELECT count(*) FROM public.case_documents WHERE id = %s), "
            "(SELECT count(*) FROM public.case_analyses WHERE id = %s)",
            (user.id, case_id, document_id, case_id),
        ).fetchone()
        event = connection.execute(
            "SELECT actor_user_id, metadata FROM public.audit_logs "
            "WHERE action = 'PII_ERASURE' ORDER BY id DESC LIMIT 1"
        ).fetchone()

    assert counts == (0, 0, 0, 0)
    assert phase2.storage.deleted
    assert not phase2.storage.uploaded
    assert event is not None
    actor_user_id, metadata = event
    assert actor_user_id is None
    assert str(user.id) not in str(metadata)
