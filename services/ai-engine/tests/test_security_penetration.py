from tests.phase2_support import Harness, pdf_bytes


def test_cross_tenant_case_and_document_access_is_denied(phase2: Harness) -> None:
    owner = phase2.create_user(tier="advocate_pro")
    attacker = phase2.create_user(tier="free")
    phase2.grant_consent(owner)
    case_id = phase2.create_case(owner)
    document = phase2.upload_pdf(owner, case_id, "FIR text for owner only")
    document_id = document["id"]

    for response in (
        phase2.client.get(f"/api/v1/cases/{case_id}", headers=attacker.headers),
        phase2.client.patch(
            f"/api/v1/cases/{case_id}",
            headers=attacker.headers,
            json={"title": "Hijacked case"},
        ),
        phase2.client.delete(f"/api/v1/cases/{case_id}", headers=attacker.headers),
        phase2.client.get(
            f"/api/v1/documents/{document_id}",
            headers=attacker.headers,
        ),
        phase2.client.delete(
            f"/api/v1/documents/{document_id}",
            headers=attacker.headers,
        ),
        phase2.client.post(
            f"/api/v1/cases/{case_id}/documents",
            headers=attacker.headers,
            files={"file": ("fir.pdf", pdf_bytes("attacker"), "application/pdf")},
        ),
    ):
        assert response.status_code == 404, response.text

    owner_still_has_case = phase2.client.get(
        f"/api/v1/cases/{case_id}",
        headers=owner.headers,
    )
    assert owner_still_has_case.status_code == 200


def test_free_user_cannot_bypass_ocr_or_draft_paywall(phase2: Harness) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)

    ocr_response = phase2.client.post(
        "/api/v1/ocr/analyze",
        headers={**user.headers, "X-Tier": "advocate_pro"},
        files={"file": ("fir.pdf", pdf_bytes("cheating"), "application/pdf")},
        data={
            "query": "Analyze this FIR",
            "facts": '{"jurisdiction_state":"Karnataka","fir_registered":true,'
            '"arrest_status":false}',
        },
    )
    assert ocr_response.status_code == 403

    draft_response = phase2.client.post(
        "/api/v1/drafts/generate",
        headers={**user.headers, "X-Tier": "advocate_pro"},
        json={
            "query": "Draft a bail application",
            "facts": {"jurisdiction_state": "Karnataka", "tier": "advocate_pro"},
        },
    )
    assert draft_response.status_code == 403
    assert "Payment required" in draft_response.json()["detail"]


def test_upload_rejects_executable_magic_bytes_and_page_limit(phase2: Harness) -> None:
    user = phase2.create_user(tier="advocate_pro")
    phase2.grant_consent(user)
    case_id = phase2.create_case(user)

    disguised = phase2.client.post(
        f"/api/v1/cases/{case_id}/documents",
        headers=user.headers,
        files={"file": ("fir.pdf", b"MZ\x90\x00executable", "application/pdf")},
    )
    assert disguised.status_code == 400

    too_many_pages = phase2.client.post(
        f"/api/v1/cases/{case_id}/documents",
        headers=user.headers,
        files={
            "file": (
                "fir.pdf",
                pdf_bytes("FIR page", pages=31),
                "application/pdf",
            )
        },
    )
    assert too_many_pages.status_code == 400

    oversized = phase2.client.post(
        f"/api/v1/cases/{case_id}/documents",
        headers=user.headers,
        files={
            "file": (
                "fir.pdf",
                b"%PDF-1.4\n" + b"A" * (10 * 1024 * 1024 + 1),
                "application/pdf",
            )
        },
    )
    assert oversized.status_code == 413
