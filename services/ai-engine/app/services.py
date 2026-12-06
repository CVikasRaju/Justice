from __future__ import annotations

from dataclasses import dataclass

from app.agents.state_machine import CaseStateMachine
from app.billing.razorpay_service import RazorpayService, RazorpayTransport
from app.cases.service import CaseService
from app.config import Settings
from app.db import Database
from app.llm.provider import LLMProvider, build_llm_provider
from app.ocr.extractor import PDFOCRExtractor
from app.orchestration.pipeline import AnalysisPipeline, AnalysisStore
from app.orchestration.store import PostgresAnalysisStore
from app.privacy.audit import AuditLogger
from app.privacy.consent import ConsentService
from app.privacy.service import PrivacyService
from app.profile.service import ProfileService
from app.security.auth import SupabaseJWTVerifier
from app.security.entitlements import EntitlementService
from app.security.file_validator import FileValidator
from app.security.pii_redactor import PIIRedactor
from app.security.rate_limiter import SlidingWindowRateLimiter
from app.storage.supabase_storage import StorageBackend, SupabaseStorage
from ingestion.embeddings import build_embedder
from rag.repository import PostgresStatuteRepository
from rag.retriever import Retriever
from rag.verifier import CitationVerifier


@dataclass(frozen=True)
class Services:
    settings: Settings
    auth: SupabaseJWTVerifier
    pii: PIIRedactor
    validator: FileValidator
    ocr: PDFOCRExtractor
    database: Database | None
    storage: StorageBackend
    entitlements: EntitlementService | None
    audit: AuditLogger | None
    cases: CaseService | None
    privacy: PrivacyService | None
    profile: ProfileService | None
    billing: RazorpayService | None
    pipeline: AnalysisPipeline | None
    analysis_store: AnalysisStore | None
    consent: ConsentService | None = None
    rate_limiter: SlidingWindowRateLimiter | None = None


def build_services(
    settings: Settings,
    *,
    storage: StorageBackend | None = None,
    llm: LLMProvider | None = None,
    pipeline: AnalysisPipeline | None = None,
    razorpay_transport: RazorpayTransport | None = None,
) -> Services:
    database = (
        Database(settings.database_url.get_secret_value())
        if settings.database_url is not None
        else None
    )
    auth = SupabaseJWTVerifier(settings)
    pii = PIIRedactor()
    validator = FileValidator(
        max_upload_bytes=settings.max_upload_bytes,
        max_pdf_pages=settings.max_pdf_pages,
    )
    ocr = PDFOCRExtractor()
    resolved_storage = storage or SupabaseStorage(settings)

    entitlements = EntitlementService(database, settings) if database else None
    audit = AuditLogger(database) if database else None
    consent = ConsentService(database, settings) if database else None
    analysis_store = PostgresAnalysisStore(database) if database else None

    cases: CaseService | None = None
    privacy: PrivacyService | None = None
    profile: ProfileService | None = None
    billing: RazorpayService | None = None
    if database and audit:
        profile = ProfileService(database, audit)
        billing = RazorpayService(
            database=database,
            settings=settings,
            audit=audit,
            transport=razorpay_transport,
        )
    if database and entitlements and audit and consent:
        cases = CaseService(
            database=database,
            settings=settings,
            consent=consent,
            entitlements=entitlements,
            validator=validator,
            ocr=ocr,
            redactor=pii,
            storage=resolved_storage,
            audit=audit,
        )
        privacy = PrivacyService(database, resolved_storage, audit)

    resolved_pipeline = pipeline
    if resolved_pipeline is None and database is not None and llm is not None:
        try:
            embedding_key = settings.embeddings_api_key
            embedder = build_embedder(
                settings.embeddings_provider,
                api_key=(
                    embedding_key.get_secret_value()
                    if embedding_key is not None
                    else None
                ),
                model=settings.embeddings_model,
                dimension=settings.embeddings_dimension,
                base_url=(
                    str(settings.embeddings_base_url)
                    if settings.embeddings_base_url is not None
                    else None
                ),
            )
            repository = PostgresStatuteRepository(database.dsn)
            resolved_pipeline = AnalysisPipeline(
                retriever=Retriever(repository, embedder),
                verifier=CitationVerifier(repository),
                llm=llm,
                redactor=pii,
                state_machine=CaseStateMachine(),
                store=analysis_store,
            )
        except ValueError:
            resolved_pipeline = None

    return Services(
        settings=settings,
        auth=auth,
        pii=pii,
        validator=validator,
        ocr=ocr,
        database=database,
        storage=resolved_storage,
        entitlements=entitlements,
        audit=audit,
        cases=cases,
        privacy=privacy,
        profile=profile,
        billing=billing,
        pipeline=resolved_pipeline,
        analysis_store=analysis_store,
        consent=consent,
        rate_limiter=SlidingWindowRateLimiter(),
    )


def default_llm(settings: Settings) -> LLMProvider | None:
    try:
        return build_llm_provider(settings)
    except ValueError:
        return None
