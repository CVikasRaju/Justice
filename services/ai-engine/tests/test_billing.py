import hashlib
import hmac
import json
import uuid
from typing import Any

import psycopg
from psycopg.rows import dict_row

from tests.phase2_support import (
    Harness,
    TestUser,
    advocate_payload,
    citation,
    citizen_payload,
    pdf_bytes,
)


def _checkout(
    harness: Harness,
    user: TestUser,
    plan_code: str,
    case_id: str | None = None,
) -> Any:
    return harness.client.post(
        "/api/v1/billing/checkout",
        headers=user.headers,
        json={"plan_code": plan_code, "case_id": case_id},
    )


def _sign(harness: Harness, event: dict[str, Any]) -> tuple[bytes, str]:
    body = json.dumps(event, separators=(",", ":")).encode("utf-8")
    secret = harness.settings.razorpay_webhook_secret
    assert secret is not None
    signature = hmac.new(
        secret.get_secret_value().encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()
    return body, signature


def _post_webhook(
    harness: Harness,
    event: dict[str, Any],
    *,
    event_id: str,
    signature: str | None = None,
) -> Any:
    body, expected = _sign(harness, event)
    headers = {
        "Content-Type": "application/json",
        "X-Razorpay-Signature": signature if signature is not None else expected,
        "X-Razorpay-Event-Id": event_id,
    }
    return harness.client.post(
        "/api/v1/billing/razorpay-webhook",
        content=body,
        headers=headers,
    )


def _fetch(harness: Harness, sql: str, params: tuple[Any, ...] = ()) -> Any:
    with psycopg.connect(
        harness.database_url,
        row_factory=dict_row,
    ) as connection:
        return connection.execute(sql, params).fetchone()


def _onboard_advocate(harness: Harness, user: TestUser) -> None:
    response = harness.client.post(
        "/api/v1/profile/onboarding",
        headers=user.headers,
        json={
            "full_name": "Test Advocate",
            "role": "advocate",
            "preferred_language": "en",
            "state_jurisdiction": "Karnataka",
            "city": "Bengaluru",
            "is_adult_confirmed": True,
        },
    )
    assert response.status_code == 200, response.text


def _case_pack_event(
    user_id: uuid.UUID,
    case_id: str,
    *,
    payment_id: str = "pay_test_case_pack",
) -> dict[str, Any]:
    return {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "id": payment_id,
                    "amount": 19900,
                    "created_at": 1767225600,
                    "notes": {
                        "user_id": str(user_id),
                        "plan_code": "citizen_case_pack",
                        "case_id": case_id,
                    },
                }
            }
        },
    }


def _subscription_event(
    user_id: uuid.UUID,
    *,
    event: str = "subscription.activated",
    plan_code: str = "advocate_pro",
    payment_id: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "subscription": {
            "entity": {
                "id": "sub_test_advocate",
                "current_end": 1769904000,
                "notes": {
                    "user_id": str(user_id),
                    "plan_code": plan_code,
                },
            }
        }
    }
    if payment_id is not None:
        payload["payment"] = {
            "entity": {
                "id": payment_id,
                "amount": 69900,
                "created_at": 1767225600,
            }
        }
    return {"event": event, "payload": payload}


def test_billing_checkout_requires_authentication(phase2: Harness) -> None:
    response = phase2.client.post(
        "/api/v1/billing/checkout",
        json={"plan_code": "citizen_plus"},
    )
    assert response.status_code == 401


def test_case_pack_checkout_creates_an_order_for_the_owned_case(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="advocate_pro")
    phase2.grant_consent(user)
    case_id = phase2.create_case(user)

    response = _checkout(phase2, user, "citizen_case_pack", case_id)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body == {
        "key_id": "rzp_test_key",
        "order_id": "order_test_0001",
        "subscription_id": None,
        "amount": 19900,
        "currency": "INR",
        "plan_code": "citizen_case_pack",
        "name": "Citizen Case Pack",
        "description": (
            "Unlock OCR analysis and complaint drafting for one case."
        ),
    }

    path, payload = phase2.razorpay.calls[0]
    assert path == "/orders"
    assert len(payload["receipt"]) <= 40
    assert payload["amount"] == 19900
    assert payload["currency"] == "INR"
    assert payload["notes"] == {
        "user_id": str(user.id),
        "plan_code": "citizen_case_pack",
        "case_id": case_id,
    }


def test_case_pack_checkout_rejects_another_users_case(
    phase2: Harness,
) -> None:
    owner = phase2.create_user(tier="advocate_pro")
    attacker = phase2.create_user(tier="advocate_pro")
    phase2.grant_consent(owner)
    phase2.grant_consent(attacker)
    case_id = phase2.create_case(owner)

    response = _checkout(phase2, attacker, "citizen_case_pack", case_id)
    assert response.status_code == 404
    assert phase2.razorpay.calls == []


def test_case_pack_checkout_requires_a_case(phase2: Harness) -> None:
    user = phase2.create_user(tier="advocate_pro")
    phase2.grant_consent(user)

    response = _checkout(phase2, user, "citizen_case_pack")
    assert response.status_code == 400
    assert "Select a case" in response.json()["detail"]
    assert phase2.razorpay.calls == []


def test_subscription_checkout_creates_a_razorpay_subscription(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="free")

    response = _checkout(phase2, user, "advocate_pro")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["order_id"] is None
    assert body["subscription_id"] == "sub_test_0001"
    assert body["amount"] == 69900
    assert body["currency"] == "INR"

    path, payload = phase2.razorpay.calls[0]
    assert path == "/subscriptions"
    assert payload["plan_id"] == "plan_test_advocate_pro"
    assert payload["notes"] == {
        "user_id": str(user.id),
        "plan_code": "advocate_pro",
    }


def test_unknown_plan_is_rejected(phase2: Harness) -> None:
    user = phase2.create_user(tier="free")
    response = phase2.client.post(
        "/api/v1/billing/checkout",
        headers=user.headers,
        json={"plan_code": "free_forever"},
    )
    assert response.status_code == 422


def test_signed_payment_webhook_unlocks_case_pack_once(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)
    case_id = phase2.create_case(user)
    event = _case_pack_event(user.id, case_id)

    first = _post_webhook(
        phase2,
        event,
        event_id="evt_case_pack_1",
    )
    assert first.status_code == 200, first.text
    assert first.json() == {"status": "processed"}

    case = _fetch(
        phase2,
        "SELECT is_case_pack_unlocked, case_pack_expires_at "
        "FROM public.cases WHERE id = %s",
        (case_id,),
    )
    assert case is not None and case["is_case_pack_unlocked"] is True
    assert case["case_pack_expires_at"] is not None

    invoice = _fetch(
        phase2,
        "SELECT plan_code, description, amount_paise, status "
        "FROM public.billing_invoices WHERE razorpay_payment_id = %s",
        ("pay_test_case_pack",),
    )
    assert invoice is not None
    assert invoice["plan_code"] == "citizen_case_pack"
    assert invoice["amount_paise"] == 19900
    assert invoice["status"] == "paid"

    audit = _fetch(
        phase2,
        "SELECT action, actor_user_id FROM public.audit_logs "
        "WHERE action = 'PAYWALL_UPGRADE'",
    )
    assert audit is not None
    assert audit["actor_user_id"] == user.id

    second = _post_webhook(
        phase2,
        event,
        event_id="evt_case_pack_1",
    )
    assert second.status_code == 200
    assert second.json() == {"status": "duplicate"}

    invoices = _fetch(
        phase2,
        "SELECT count(*) AS count FROM public.billing_invoices "
        "WHERE user_id = %s",
        (user.id,),
    )
    assert invoices is not None and invoices["count"] == 1


def test_webhook_ignores_a_plan_that_does_not_match_the_event(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)
    case_id = phase2.create_case(user)
    event = _case_pack_event(user.id, case_id)
    notes = event["payload"]["payment"]["entity"]["notes"]
    notes["plan_code"] = "citizen_plus"

    response = _post_webhook(
        phase2,
        event,
        event_id="evt_mismatched_plan",
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ignored"}

    case = _fetch(
        phase2,
        "SELECT is_case_pack_unlocked FROM public.cases WHERE id = %s",
        (case_id,),
    )
    assert case is not None and case["is_case_pack_unlocked"] is False
    invoices = _fetch(
        phase2,
        "SELECT count(*) AS count FROM public.billing_invoices "
        "WHERE user_id = %s",
        (user.id,),
    )
    assert invoices is not None and invoices["count"] == 0


def test_signed_subscription_webhook_activates_the_paid_tier(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="free")

    activated = _post_webhook(
        phase2,
        _subscription_event(user.id),
        event_id="evt_sub_activated",
    )
    assert activated.status_code == 200, activated.text
    assert activated.json() == {"status": "processed"}

    subscription = _fetch(
        phase2,
        "SELECT tier, status, razorpay_subscription_id, current_period_end "
        "FROM public.subscriptions WHERE user_id = %s "
        "ORDER BY created_at DESC LIMIT 1",
        (user.id,),
    )
    assert subscription is not None
    assert subscription["tier"] == "advocate_pro"
    assert subscription["status"] == "active"
    assert subscription["razorpay_subscription_id"] == "sub_test_advocate"
    assert subscription["current_period_end"] is not None

    charged = _post_webhook(
        phase2,
        _subscription_event(
            user.id,
            event="subscription.charged",
            payment_id="pay_test_subscription",
        ),
        event_id="evt_sub_charged",
    )
    assert charged.status_code == 200, charged.text

    invoice = _fetch(
        phase2,
        "SELECT plan_code, amount_paise, status FROM public.billing_invoices "
        "WHERE razorpay_payment_id = %s",
        ("pay_test_subscription",),
    )
    assert invoice is not None
    assert invoice["plan_code"] == "advocate_pro"
    assert invoice["amount_paise"] == 69900
    assert invoice["status"] == "paid"


def test_free_advocate_role_is_blocked_before_quota_or_llm(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)
    _onboard_advocate(phase2, user)

    blocked = phase2.client.post(
        "/api/v1/analysis/analyze",
        headers=user.headers,
        json={
            "query": "Bail application under BNSS",
            "domain": "CRIMINAL",
            "facts": {"jurisdiction_state": "Karnataka"},
        },
    )
    assert blocked.status_code == 403
    assert "Advocate Pro or Student" in blocked.json()["detail"]
    assert phase2.llm.calls == 0

    subscription = _fetch(
        phase2,
        "SELECT daily_query_count FROM public.subscriptions "
        "WHERE user_id = %s ORDER BY created_at DESC LIMIT 1",
        (user.id,),
    )
    assert subscription is not None and subscription["daily_query_count"] == 0

    activated = _post_webhook(
        phase2,
        _subscription_event(user.id),
        event_id="evt_advocate_upgrade",
    )
    assert activated.status_code == 200, activated.text

    phase2.llm.script(
        json.dumps(advocate_payload(citation("BNS_2023", "318")))
    )
    allowed = phase2.client.post(
        "/api/v1/analysis/analyze",
        headers=user.headers,
        json={
            "query": "Bail application under BNSS",
            "domain": "CRIMINAL",
            "facts": {"jurisdiction_state": "Karnataka"},
        },
    )
    assert allowed.status_code == 200, allowed.text


def test_malformed_webhook_json_is_rejected(phase2: Harness) -> None:
    body = b"not-json"
    secret = phase2.settings.razorpay_webhook_secret
    assert secret is not None
    signature = hmac.new(
        secret.get_secret_value().encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()

    response = phase2.client.post(
        "/api/v1/billing/razorpay-webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": signature,
            "X-Razorpay-Event-Id": "evt_bad_json",
        },
    )
    assert response.status_code == 400


def test_webhook_ignores_underpaid_or_uncaptured_case_pack_payment(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)
    case_id = phase2.create_case(user)

    underpaid = _case_pack_event(user.id, case_id, payment_id="pay_underpaid")
    underpaid["payload"]["payment"]["entity"]["amount"] = 100
    resp1 = _post_webhook(phase2, underpaid, event_id="evt_underpaid")
    assert resp1.status_code == 200
    assert resp1.json() == {"status": "ignored"}

    authorized_only = _case_pack_event(user.id, case_id, payment_id="pay_auth_only")
    authorized_only["payload"]["payment"]["entity"]["status"] = "authorized"
    resp2 = _post_webhook(phase2, authorized_only, event_id="evt_auth_only")
    assert resp2.status_code == 200
    assert resp2.json() == {"status": "ignored"}

    case = _fetch(
        phase2,
        "SELECT is_case_pack_unlocked FROM public.cases WHERE id = %s",
        (case_id,),
    )
    assert case is not None and case["is_case_pack_unlocked"] is False


def test_case_pack_allows_up_to_five_drafts_then_requires_upgrade(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)
    case_id = phase2.create_case(user)

    activated = _post_webhook(
        phase2,
        _case_pack_event(user.id, case_id),
        event_id="evt_case_pack_drafts",
    )
    assert activated.status_code == 200

    draft_payload = citizen_payload(citation("BNS_2023", "318"))
    draft_payload["draft"] = "To the SHO,\n\nComplaint draft."
    phase2.llm.script(*[json.dumps(draft_payload) for _ in range(5)])

    for _ in range(5):
        allowed = phase2.client.post(
            "/api/v1/drafts/generate",
            headers=user.headers,
            json={
                "query": "Draft a police complaint",
                "case_id": case_id,
                "facts": {
                    "jurisdiction_state": "Karnataka",
                    "fir_registered": False,
                    "arrest_status": False,
                },
            },
        )
        assert allowed.status_code == 200, allowed.text

    sixth = phase2.client.post(
        "/api/v1/drafts/generate",
        headers=user.headers,
        json={
            "query": "Draft a sixth police complaint",
            "case_id": case_id,
            "facts": {
                "jurisdiction_state": "Karnataka",
                "fir_registered": False,
                "arrest_status": False,
            },
        },
    )
    assert sixth.status_code == 403
    assert "Case Pack draft limit" in sixth.json()["detail"]


def test_advocate_cannot_use_citizen_plus_for_advocate_drafts_or_ocr(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="citizen_plus")
    phase2.grant_consent(user)
    _onboard_advocate(phase2, user)

    draft_blocked = phase2.client.post(
        "/api/v1/drafts/generate",
        headers=user.headers,
        json={
            "query": "Draft a bail application",
            "facts": {"jurisdiction_state": "Karnataka"},
        },
    )
    assert draft_blocked.status_code == 403
    assert "Advocate Pro or Student" in draft_blocked.json()["detail"]

    ocr_blocked = phase2.client.post(
        "/api/v1/ocr/analyze",
        headers=user.headers,
        files={"file": ("fir.pdf", pdf_bytes("FIR text"), "application/pdf")},
        data={
            "query": "Scan for procedural lapses",
            "facts": json.dumps(
                {
                    "jurisdiction_state": "Karnataka",
                    "fir_registered": True,
                    "arrest_status": False,
                }
            ),
        },
    )
    assert ocr_blocked.status_code == 403
    assert "Advocate Pro or Student" in ocr_blocked.json()["detail"]


def test_erasure_retains_anonymized_gst_invoice_without_user_id(
    phase2: Harness,
) -> None:
    user = phase2.create_user(tier="free")
    phase2.grant_consent(user)
    case_id = phase2.create_case(user)

    resp = _post_webhook(
        phase2,
        _case_pack_event(user.id, case_id, payment_id="pay_erasure_test"),
        event_id="evt_erasure_invoice",
    )
    assert resp.status_code == 200

    erased = phase2.client.delete("/api/v1/privacy/erase-account", headers=user.headers)
    assert erased.status_code == 200, erased.text

    invoice = _fetch(
        phase2,
        "SELECT user_id, plan_code, amount_paise, status "
        "FROM public.billing_invoices WHERE razorpay_payment_id = %s",
        ("pay_erasure_test",),
    )
    assert invoice is not None
    assert invoice["user_id"] is None
    assert invoice["plan_code"] == "citizen_case_pack"
    assert invoice["amount_paise"] == 19900
    assert invoice["status"] == "paid"
