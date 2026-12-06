import asyncio

import psycopg
from psycopg.types.json import Jsonb

from app.agents.schemas import AnalysisRequest
from tests.phase2_support import Harness, citation, citizen_payload, pdf_bytes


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


def test_data_export_is_owner_scoped_and_contains_only_that_users_records(
    phase2: Harness,
) -> None:
    owner = phase2.create_user(tier="advocate_pro")
    phase2.grant_consent(owner)
    case_id = phase2.create_case(owner)
    document = phase2.upload_pdf(owner, case_id, "Owner-only export text")

    stranger = phase2.create_user(tier="free")
    phase2.grant_consent(stranger)
    stranger_case = phase2.create_case(stranger, title="Stranger case")

    response = phase2.client.get("/api/v1/privacy/export", headers=owner.headers)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["profile"]["id"] == str(owner.id)
    assert [item["id"] for item in body["cases"]] == [case_id]
    assert [item["id"] for item in body["documents"]] == [document["id"]]
    assert body["consents"]
    assert stranger_case not in response.text
    assert str(stranger.id) not in response.text


def test_withdrawal_is_immediately_enforced_on_case_creation(phase2: Harness) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)
    phase2.create_case(user)

    withdrawn = phase2.client.post(
        "/api/v1/privacy/consent",
        headers=user.headers,
        json={
            "notice_version": phase2.settings.consent_notice_version,
            "purposes": [
                {"purpose_code": "LEGAL_CASE_PROCESSING", "consented": False}
            ],
        },
    )
    assert withdrawn.status_code == 201, withdrawn.text

    history = phase2.client.get(
        "/api/v1/privacy/consent",
        headers=user.headers,
    )
    assert history.status_code == 200
    latest = next(
        row
        for row in history.json()
        if row["purpose_code"] == "LEGAL_CASE_PROCESSING"
    )
    assert latest["consented"] is False
    assert latest["withdrawn_at"] is not None

    blocked = phase2.client.post(
        "/api/v1/cases",
        headers=user.headers,
        json={
            "title": "After withdrawal",
            "domain": "CRIMINAL",
            "jurisdiction_state": "Karnataka",
        },
    )
    assert blocked.status_code == 403
    assert "consent" in blocked.json()["detail"].lower()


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
            "(SELECT count(*) FROM public.case_analyses WHERE id = %s), "
            "(SELECT count(*) FROM auth.users WHERE id = %s)",
            (user.id, case_id, document_id, case_id, user.id),
        ).fetchone()
        event = connection.execute(
            "SELECT actor_user_id, metadata FROM public.audit_logs "
            "WHERE action = 'PII_ERASURE' ORDER BY id DESC LIMIT 1"
        ).fetchone()

    assert counts == (0, 0, 0, 0, 0)
    assert phase2.storage.deleted
    assert not phase2.storage.uploaded
    assert event is not None
    actor_user_id, metadata = event
    assert actor_user_id is None
    assert str(user.id) not in str(metadata)


def test_consent_withdrawal_blocks_ai_and_ocr_endpoints_immediately(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="citizen_plus")
    phase2.grant_consent(user)

    withdrawn = phase2.client.post(
        "/api/v1/privacy/consent",
        headers=user.headers,
        json={
            "notice_version": phase2.settings.consent_notice_version,
            "purposes": [
                {"purpose_code": "LEGAL_CASE_PROCESSING", "consented": False},
                {"purpose_code": "DOCUMENT_OCR", "consented": False},
            ],
        },
    )
    assert withdrawn.status_code == 201, withdrawn.text

    analyze = phase2.client.post(
        "/api/v1/analysis/analyze",
        headers=user.headers,
        json={
            "query": "Explain Article 21",
            "facts": {"jurisdiction_state": "Karnataka"},
        },
    )
    assert analyze.status_code == 403
    assert "consent" in analyze.json()["detail"].lower()

    draft = phase2.client.post(
        "/api/v1/drafts/generate",
        headers=user.headers,
        json={
            "query": "Draft a grievance letter",
            "facts": {"jurisdiction_state": "Karnataka"},
        },
    )
    assert draft.status_code == 403
    assert "consent" in draft.json()["detail"].lower()

    ocr = phase2.client.post(
        "/api/v1/ocr/analyze",
        headers=user.headers,
        files={"file": ("fir.pdf", pdf_bytes("Sample digital FIR text"), "application/pdf")},
        data={"query": "Decode FIR", "facts": "{}"},
    )
    assert ocr.status_code == 403
    assert "consent" in ocr.json()["detail"].lower()
    assert phase2.llm.calls == 0
