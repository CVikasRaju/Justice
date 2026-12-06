from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from typing import Any

import fitz
import jwt
import psycopg
from fastapi.testclient import TestClient

from app.agents.state_machine import CaseStateMachine
from app.config import Settings
from app.db import Database
from app.llm.provider import LLMProvider
from app.orchestration.pipeline import AnalysisPipeline
from app.orchestration.store import PostgresAnalysisStore
from app.security.pii_redactor import PIIRedactor
from app.services import Services, build_services
from ingestion.embeddings import LocalHashEmbedder
from rag.repository import PostgresStatuteRepository
from rag.retriever import Retriever
from rag.verifier import CitationVerifier


class FakeStorage:
    def __init__(self) -> None:
        self.uploaded: dict[str, bytes] = {}
        self.deleted: list[str] = []
        self.signed_paths: list[str] = []

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        del content_type
        self.uploaded[path] = data

    async def delete(self, path: str) -> None:
        self.uploaded.pop(path, None)
        self.deleted.append(path)

    async def signed_url(self, path: str, expires_in: int = 60) -> str:
        del expires_in
        self.signed_paths.append(path)
        return f"https://storage.test/{path}?signed=1"


class FakeRazorpayTransport:
    """Hermetic stand-in for the Razorpay REST API."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def post(
        self,
        path: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        self.calls.append((path, payload))
        if path == "/orders":
            return {
                "id": "order_test_0001",
                "amount": payload["amount"],
                "currency": "INR",
            }
        if path == "/subscriptions":
            return {"id": "sub_test_0001"}
        raise AssertionError(f"Unexpected Razorpay path: {path}")


class ScriptedLLM:
    model_name = "scripted-test-model"

    def __init__(self) -> None:
        self.responses: list[str] = []
        self.calls = 0
        self.messages_seen: list[list[dict[str, str]]] = []

    def script(self, *responses: str | dict[str, Any]) -> None:
        self.responses = [
            response if isinstance(response, str) else json.dumps(response)
            for response in responses
        ]
        self.calls = 0
        self.messages_seen = []

    async def complete(self, messages: list[dict[str, str]]) -> str:  # type: ignore[override]
        self.calls += 1
        self.messages_seen.append([dict(message) for message in messages])
        if not self.responses:
            raise AssertionError("ScriptedLLM has no response left")
        return self.responses.pop(0)

    async def aclose(self) -> None:
        return None


@dataclass(frozen=True)
class TestUser:
    __test__ = False

    id: uuid.UUID
    token: str
    headers: dict[str, str]


@dataclass
class Harness:
    settings: Settings
    client: TestClient
    services: Services
    storage: FakeStorage
    llm: ScriptedLLM
    razorpay: FakeRazorpayTransport
    repository: PostgresStatuteRepository
    retriever: Retriever
    database_url: str

    def close(self) -> None:
        self.client.close()
        self.repository.close()

    def create_user(
        self,
        *,
        role: str = "citizen",
        tier: str = "free",
        adult: bool = True,
    ) -> TestUser:
        user_id = uuid.uuid4()
        with psycopg.connect(self.database_url) as connection:
            connection.execute(
                "INSERT INTO auth.users (id) VALUES (%s)",
                (user_id,),
            )
            connection.execute(
                "INSERT INTO public.profiles "
                "(id, role, full_name, is_adult_confirmed) "
                "VALUES (%s, %s::public.user_role, %s, %s)",
                (user_id, role, "Test User", adult),
            )
            connection.execute(
                "INSERT INTO public.subscriptions (user_id, tier, status) "
                "VALUES (%s, %s::public.subscription_tier, 'active')",
                (user_id, tier),
            )
        token = jwt.encode(
            {
                "sub": str(user_id),
                "aud": "authenticated",
                "role": "authenticated",
                "email": "test@example.com",
                "exp": int(time.time()) + 3600,
            },
            self.settings.supabase_jwt_secret.get_secret_value(),  # type: ignore[union-attr]
            algorithm="HS256",
        )
        return TestUser(
            id=user_id,
            token=token,
            headers={
                "Authorization": f"Bearer {token}",
                "X-Tier": "advocate_pro",
            },
        )

    def grant_consent(self, user: TestUser) -> None:
        response = self.client.post(
            "/api/v1/privacy/consent",
            headers=user.headers,
            json={
                "notice_version": self.settings.consent_notice_version,
                "purposes": [
                    {"purpose_code": "LEGAL_CASE_PROCESSING", "consented": True},
                    {"purpose_code": "DOCUMENT_OCR", "consented": True},
                ],
            },
        )
        assert response.status_code == 201, response.text

    def create_case(
        self,
        user: TestUser,
        *,
        title: str = "Test FIR",
        domain: str = "CRIMINAL",
    ) -> str:
        response = self.client.post(
            "/api/v1/cases",
            headers=user.headers,
            json={
                "title": title,
                "domain": domain,
                "jurisdiction_state": "Karnataka",
                "intake_facts": {"fir_registered": True, "arrest_status": False},
            },
        )
        assert response.status_code == 201, response.text
        return str(response.json()["id"])

    def upload_pdf(
        self,
        user: TestUser,
        case_id: str,
        text: str,
        *,
        filename: str = "fir.pdf",
        content_type: str = "application/pdf",
    ) -> dict[str, Any]:
        response = self.client.post(
            f"/api/v1/cases/{case_id}/documents",
            headers=user.headers,
            files={"file": (filename, pdf_bytes(text), content_type)},
        )
        assert response.status_code == 201, response.text
        return dict(response.json())


def pdf_bytes(text: str, pages: int = 1) -> bytes:
    document = fitz.open()
    for index in range(pages):
        page = document.new_page()
        page.insert_text((72, 72), f"{text}\npage {index + 1}")
    data = document.tobytes()
    document.close()
    return data


def citizen_payload(
    *citations: dict[str, str],
    summary: str = "Verified plain-language explanation.",
) -> dict[str, Any]:
    return {
        "role_mode": "citizen",
        "plain_language_summary": summary,
        "rights": ["Article 22 protection against arbitrary arrest"],
        "charge_breakdown": [],
        "immediate_steps": ["Keep a copy of the FIR"],
        "citations": list(citations),
    }


def advocate_payload(*citations: dict[str, str]) -> dict[str, Any]:
    return {
        "role_mode": "advocate",
        "issue_summary": "The applicable provision is identified below.",
        "applicable_law": ["Bharatiya Nyaya Sanhita, 2023"],
        "legal_ingredients": ["Dishonest inducement"],
        "supporting_arguments": ["The elements are met"],
        "opposing_arguments": ["Intent is disputed"],
        "procedural_lapses": [],
        "citations": list(citations),
    }


def citation(act_code: str, section_number: str) -> dict[str, str]:
    return {
        "act_code": act_code,
        "section_number": section_number,
        "quote_snippet": None,
    }


def build_harness(database_url: str) -> Harness:
    settings = Settings(
        environment="test",
        supabase_url="https://test.supabase.co",
        supabase_service_role_key="test-service-role-key",
        supabase_jwt_secret="test-jwt-secret-with-at-least-32-chars",
        supabase_jwt_audience="authenticated",
        database_url=database_url,
        embeddings_provider="local",
        embeddings_dimension=1536,
        rate_limit_free_queries_per_day=3,
        consent_notice_version="2026-12-01",
        razorpay_key_id="rzp_test_key",
        razorpay_key_secret="test-razorpay-key-secret",
        razorpay_webhook_secret="test-webhook-secret",
        razorpay_plan_citizen_plus="plan_test_citizen_plus",
        razorpay_plan_student="plan_test_student",
        razorpay_plan_advocate_pro="plan_test_advocate_pro",
        llm_provider="openai",
        llm_api_key="test-llm-key",
        llm_model="scripted-test-model",
        _env_file=None,
    )
    storage = FakeStorage()
    llm = ScriptedLLM()
    razorpay = FakeRazorpayTransport()
    database = Database(database_url)
    repository = PostgresStatuteRepository(database_url)
    retriever = Retriever(repository, LocalHashEmbedder())
    verifier = CitationVerifier(repository)
    store = PostgresAnalysisStore(database)
    pipeline = AnalysisPipeline(
        retriever=retriever,
        verifier=verifier,
        llm=llm,
        redactor=PIIRedactor(),
        state_machine=CaseStateMachine(),
        store=store,
    )
    services = build_services(
        settings,
        storage=storage,
        pipeline=pipeline,
        razorpay_transport=razorpay,
    )
    from app.main import create_app

    return Harness(
        settings=settings,
        client=TestClient(create_app(settings, services=services)),
        services=services,
        storage=storage,
        llm=llm,
        razorpay=razorpay,
        repository=repository,
        retriever=retriever,
        database_url=database_url,
    )


def make_provider(settings: Settings) -> LLMProvider:
    from app.llm.provider import build_llm_provider

    return build_llm_provider(settings)
