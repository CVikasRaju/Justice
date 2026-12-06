"""Razorpay checkout and server-side entitlement unlocking.

Nothing here trusts a client. A browser can ask for a checkout session, but an
entitlement changes only after the backend verifies the Razorpay webhook
`X-Razorpay-Signature` with a constant-time HMAC-SHA256 comparison. Each event
is written once to `billing_events`, so a retried delivery is a no-op.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, cast

import httpx
from psycopg.types.json import Jsonb

from app.config import Settings
from app.db import Database
from app.privacy.audit import AuditLogger
from app.schemas import CheckoutSessionView

PlanCode = Literal["citizen_case_pack", "citizen_plus", "student", "advocate_pro"]
PlanKind = Literal["order", "subscription"]
WebhookStatus = Literal["processed", "duplicate", "ignored"]

RAZORPAY_API_BASE = "https://api.razorpay.com/v1"

SUBSCRIPTION_TIERS = frozenset({"citizen_plus", "student", "advocate_pro"})

_SUBSCRIPTION_STATUS = {
    "subscription.activated": "active",
    "subscription.authenticated": "active",
    "subscription.charged": "active",
    "subscription.resumed": "active",
    "subscription.updated": "active",
    "subscription.pending": "past_due",
    "subscription.halted": "past_due",
    "subscription.paused": "past_due",
    "subscription.cancelled": "cancelled",
    "subscription.expired": "expired",
}


@dataclass(frozen=True)
class Plan:
    code: PlanCode
    name: str
    kind: PlanKind
    amount_paise: int
    description: str
    tier: str | None


PLANS: dict[str, Plan] = {
    "citizen_case_pack": Plan(
        code="citizen_case_pack",
        name="Citizen Case Pack",
        kind="order",
        amount_paise=19900,
        description="Unlock OCR analysis and complaint drafting for one case.",
        tier=None,
    ),
    "citizen_plus": Plan(
        code="citizen_plus",
        name="Citizen Plus",
        kind="subscription",
        amount_paise=19900,
        description="Unlimited basic queries, OCR and complaint drafting.",
        tier="citizen_plus",
    ),
    "student": Plan(
        code="student",
        name="Student",
        kind="subscription",
        amount_paise=19900,
        description="Verified law students: advocate workspace and tools.",
        tier="student",
    ),
    "advocate_pro": Plan(
        code="advocate_pro",
        name="Advocate Pro",
        kind="subscription",
        amount_paise=69900,
        description="Advocate workspace, drafting and compliance checklists.",
        tier="advocate_pro",
    ),
}


class BillingError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class WebhookResult:
    status: WebhookStatus


@dataclass(frozen=True)
class _Outcome:
    processed: bool
    audit: dict[str, Any] | None = None


class RazorpayTransport(Protocol):
    """Minimal Razorpay REST surface, injectable for hermetic tests."""

    async def post(
        self,
        path: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]: ...


class HttpRazorpayTransport:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def post(
        self,
        path: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        key_id = self._settings.razorpay_key_id
        secret = self._settings.razorpay_key_secret
        if not key_id or secret is None:
            raise BillingError(503, "Payments are not configured")

        try:
            async with httpx.AsyncClient(
                base_url=RAZORPAY_API_BASE,
                auth=(key_id, secret.get_secret_value()),
                timeout=10.0,
            ) as client:
                response = await client.post(path, json=payload)
        except httpx.HTTPError as exc:
            raise BillingError(502, "Razorpay is unreachable") from exc

        if response.status_code >= 400:
            raise BillingError(502, "Razorpay rejected the request")
        try:
            data = response.json()
        except ValueError as exc:
            raise BillingError(502, "Razorpay returned an invalid response") from exc
        if not isinstance(data, dict):
            raise BillingError(502, "Razorpay returned an invalid response")
        return cast(dict[str, Any], data)


def _uuid(value: object) -> uuid.UUID | None:
    if not isinstance(value, str):
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


def _timestamp(value: object) -> datetime | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        return datetime.fromtimestamp(float(value), UTC)
    except (OverflowError, OSError, ValueError):
        return None


def _entity(payload: dict[str, Any], key: str) -> dict[str, Any] | None:
    section = payload.get(key)
    if not isinstance(section, dict):
        return None
    entity = section.get("entity")
    if not isinstance(entity, dict):
        return None
    return cast(dict[str, Any], entity)


def _notes(entity: dict[str, Any]) -> dict[str, Any]:
    notes = entity.get("notes")
    if not isinstance(notes, dict):
        return {}
    return cast(dict[str, Any], notes)


class RazorpayService:
    def __init__(
        self,
        *,
        database: Database,
        settings: Settings,
        audit: AuditLogger,
        transport: RazorpayTransport | None = None,
    ) -> None:
        self._database = database
        self._settings = settings
        self._audit = audit
        self._transport = transport or HttpRazorpayTransport(settings)

    def _require_credentials(self) -> str:
        key_id = self._settings.razorpay_key_id
        if not key_id or self._settings.razorpay_key_secret is None:
            raise BillingError(503, "Payments are not configured")
        return key_id

    def _plan_id(self, code: str) -> str | None:
        if code == "citizen_plus":
            return self._settings.razorpay_plan_citizen_plus
        if code == "student":
            return self._settings.razorpay_plan_student
        if code == "advocate_pro":
            return self._settings.razorpay_plan_advocate_pro
        return None

    def _require_case_owner(
        self,
        user_id: uuid.UUID,
        case_id: uuid.UUID,
    ) -> None:
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT id FROM public.cases WHERE id = %s AND user_id = %s",
                (case_id, user_id),
            ).fetchone()
        if row is None:
            raise BillingError(404, "Case not found")

    async def create_checkout(
        self,
        user_id: uuid.UUID,
        plan_code: str,
        case_id: uuid.UUID | None = None,
    ) -> CheckoutSessionView:
        plan = PLANS.get(plan_code)
        if plan is None:
            raise BillingError(400, "Unknown plan")
        key_id = self._require_credentials()

        if plan.kind == "order":
            if case_id is None:
                raise BillingError(400, "Select a case for the Case Pack")
            self._require_case_owner(user_id, case_id)
            data = await self._transport.post(
                "/orders",
                {
                    "amount": plan.amount_paise,
                    "currency": "INR",
                    "receipt": f"cp_{case_id.hex}",
                    "payment_capture": 1,
                    "notes": {
                        "user_id": str(user_id),
                        "plan_code": plan.code,
                        "case_id": str(case_id),
                    },
                },
            )
            order_id = data.get("id")
            if not isinstance(order_id, str):
                raise BillingError(502, "Razorpay did not return an order")
            return CheckoutSessionView(
                key_id=key_id,
                order_id=order_id,
                subscription_id=None,
                amount=plan.amount_paise,
                currency="INR",
                plan_code=plan.code,
                name=plan.name,
                description=plan.description,
            )

        plan_id = self._plan_id(plan.code)
        if plan_id is None:
            raise BillingError(503, "Subscriptions are not configured")
        data = await self._transport.post(
            "/subscriptions",
            {
                "plan_id": plan_id,
                "total_count": 12,
                "quantity": 1,
                "customer_notify": 1,
                "notes": {
                    "user_id": str(user_id),
                    "plan_code": plan.code,
                },
            },
        )
        subscription_id = data.get("id")
        if not isinstance(subscription_id, str):
            raise BillingError(502, "Razorpay did not return a subscription")
        return CheckoutSessionView(
            key_id=key_id,
            order_id=None,
            subscription_id=subscription_id,
            amount=plan.amount_paise,
            currency="INR",
            plan_code=plan.code,
            name=plan.name,
            description=plan.description,
        )

    def verify_signature(self, body: bytes, signature: str | None) -> None:
        secret = self._settings.razorpay_webhook_secret
        if secret is None:
            raise BillingError(503, "Webhook verification is not configured")
        if not signature:
            raise BillingError(401, "Invalid webhook signature")

        expected = hmac.new(
            secret.get_secret_value().encode("utf-8"),
            body,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise BillingError(401, "Invalid webhook signature")

    async def handle_webhook(
        self,
        body: bytes,
        signature: str | None,
        *,
        event_id: str | None = None,
    ) -> WebhookResult:
        self.verify_signature(body, signature)

        try:
            event = json.loads(body)
        except json.JSONDecodeError as exc:
            raise BillingError(400, "Malformed webhook payload") from exc
        if not isinstance(event, dict):
            raise BillingError(400, "Malformed webhook payload")

        event_type = event.get("event")
        if not isinstance(event_type, str) or not event_type:
            raise BillingError(400, "Malformed webhook payload")

        identifier = event_id or hashlib.sha256(body).hexdigest()

        outcome = _Outcome(processed=False)
        with self._database.connection() as connection:
            inserted = connection.execute(
                "INSERT INTO public.billing_events "
                "(razorpay_event_id, event_type, payload) "
                "VALUES (%s, %s, %s) "
                "ON CONFLICT (razorpay_event_id) DO NOTHING "
                "RETURNING id",
                (identifier, event_type, Jsonb(cast(dict[str, Any], event))),
            ).fetchone()
            if inserted is None:
                return WebhookResult(status="duplicate")

            outcome = self._apply(connection, event_type, event)
            connection.execute(
                "UPDATE public.billing_events SET processed = %s WHERE id = %s",
                (outcome.processed, inserted["id"]),
            )

        if outcome.audit is not None:
            self._audit.record(**outcome.audit)

        return WebhookResult(status="processed" if outcome.processed else "ignored")

    def _apply(
        self,
        connection: Any,
        event_type: str,
        event: dict[str, Any],
    ) -> _Outcome:
        payload = event.get("payload")
        if not isinstance(payload, dict):
            return _Outcome(processed=False)
        typed_payload = cast(dict[str, Any], payload)

        if event_type == "payment.captured":
            return self._apply_case_pack(connection, typed_payload)
        if event_type in _SUBSCRIPTION_STATUS:
            return self._apply_subscription(
                connection,
                event_type,
                typed_payload,
            )
        return _Outcome(processed=False)

    def _apply_case_pack(
        self,
        connection: Any,
        payload: dict[str, Any],
    ) -> _Outcome:
        entity = _entity(payload, "payment")
        if entity is None:
            return _Outcome(processed=False)

        notes = _notes(entity)
        user_id = _uuid(notes.get("user_id"))
        case_id = _uuid(notes.get("case_id"))
        plan_code = notes.get("plan_code")
        plan = PLANS.get(plan_code) if isinstance(plan_code, str) else None
        if (
            user_id is None
            or case_id is None
            or plan is None
            or plan.kind != "order"
        ):
            return _Outcome(processed=False)

        amount = entity.get("amount")
        if amount is not None and (isinstance(amount, bool) or amount != plan.amount_paise):
            return _Outcome(processed=False)

        currency = entity.get("currency")
        if currency is not None and currency != "INR":
            return _Outcome(processed=False)

        payment_status = entity.get("status")
        if payment_status is not None and payment_status != "captured":
            return _Outcome(processed=False)

        unlocked = connection.execute(
            "UPDATE public.cases "
            "SET is_case_pack_unlocked = TRUE, "
            "case_pack_expires_at = NOW() + INTERVAL '30 days', "
            "updated_at = NOW() "
            "WHERE id = %s AND user_id = %s "
            "RETURNING id",
            (case_id, user_id),
        ).fetchone()
        if unlocked is None:
            return _Outcome(processed=False)

        payment_id = entity.get("id")
        self._record_invoice(
            connection,
            user_id=user_id,
            payment_id=payment_id if isinstance(payment_id, str) else None,
            plan=plan,
            paid_at=_timestamp(entity.get("created_at")),
        )
        return _Outcome(
            processed=True,
            audit={
                "actor_user_id": user_id,
                "action": "PAYWALL_UPGRADE",
                "resource_type": "CASE",
                "resource_id": str(case_id),
                "metadata": {
                    "plan_code": plan.code,
                    "razorpay_payment_id": (
                        payment_id if isinstance(payment_id, str) else None
                    ),
                },
            },
        )

    def _apply_subscription(
        self,
        connection: Any,
        event_type: str,
        payload: dict[str, Any],
    ) -> _Outcome:
        entity = _entity(payload, "subscription")
        if entity is None:
            return _Outcome(processed=False)

        notes = _notes(entity)
        user_id = _uuid(notes.get("user_id"))
        plan_code = notes.get("plan_code")
        plan = PLANS.get(plan_code) if isinstance(plan_code, str) else None
        if user_id is None or plan is None or plan.tier not in SUBSCRIPTION_TIERS:
            return _Outcome(processed=False)

        status = _SUBSCRIPTION_STATUS[event_type]
        subscription_id = entity.get("id")
        if not isinstance(subscription_id, str):
            return _Outcome(processed=False)
        current_end = _timestamp(entity.get("current_end"))

        payment = _entity(payload, "payment")
        payment_id = payment.get("id") if payment is not None else None
        payment_id = payment_id if isinstance(payment_id, str) else None

        row = connection.execute(
            "SELECT id FROM public.subscriptions WHERE user_id = %s "
            "ORDER BY created_at DESC LIMIT 1 FOR UPDATE",
            (user_id,),
        ).fetchone()
        if row is None:
            connection.execute(
                "INSERT INTO public.subscriptions "
                "(user_id, tier, status, razorpay_subscription_id, "
                "razorpay_payment_id, current_period_end) "
                "VALUES (%s, %s::public.subscription_tier, %s, %s, %s, %s)",
                (
                    user_id,
                    plan.tier,
                    status,
                    subscription_id,
                    payment_id,
                    current_end,
                ),
            )
        else:
            connection.execute(
                "UPDATE public.subscriptions "
                "SET tier = %s::public.subscription_tier, status = %s, "
                "razorpay_subscription_id = %s, razorpay_payment_id = %s, "
                "current_period_end = %s, daily_query_count = 0, "
                "updated_at = NOW() "
                "WHERE id = %s",
                (
                    plan.tier,
                    status,
                    subscription_id,
                    payment_id,
                    current_end,
                    row["id"],
                ),
            )

        if event_type == "subscription.charged" and payment is not None:
            self._record_invoice(
                connection,
                user_id=user_id,
                payment_id=payment_id,
                plan=plan,
                paid_at=_timestamp(payment.get("created_at")),
            )

        return _Outcome(
            processed=True,
            audit={
                "actor_user_id": user_id,
                "action": "PAYWALL_UPGRADE",
                "resource_type": "SUBSCRIPTION",
                "resource_id": subscription_id,
                "metadata": {
                    "plan_code": plan.code,
                    "tier": plan.tier,
                    "status": status,
                },
            },
        )

    @staticmethod
    def _record_invoice(
        connection: Any,
        *,
        user_id: uuid.UUID,
        payment_id: str | None,
        plan: Plan,
        paid_at: datetime | None,
    ) -> None:
        connection.execute(
            "INSERT INTO public.billing_invoices "
            "(user_id, razorpay_payment_id, plan_code, description, "
            "amount_paise, currency, status, paid_at) "
            "VALUES (%s, %s, %s, %s, %s, 'INR', 'paid', %s) "
            "ON CONFLICT (razorpay_payment_id) DO NOTHING",
            (
                user_id,
                payment_id,
                plan.code,
                plan.name,
                plan.amount_paise,
                paid_at or datetime.now(UTC),
            ),
        )
