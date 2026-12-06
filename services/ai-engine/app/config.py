from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

LLMProvider = Literal["gemini", "anthropic", "openai", "vllm"]
EmbeddingsProvider = Literal["gemini", "openai", "local"]


class Settings(BaseSettings):
    """Runtime configuration for the legal AI engine.

    Values come from the process environment (and a local .env during
    development). Secrets are wrapped in SecretStr so they never appear in
    logs or tracebacks.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "NyayaSetu AI Legal Engine"
    environment: Literal["development", "staging", "production", "test"] = "development"
    api_v1_prefix: str = "/api/v1"

    supabase_url: AnyHttpUrl
    supabase_service_role_key: SecretStr
    supabase_anon_key: SecretStr | None = None
    database_url: SecretStr | None = None
    supabase_jwt_secret: SecretStr | None = None
    supabase_jwt_audience: str = "authenticated"
    supabase_jwks_url: AnyHttpUrl | None = None
    supabase_storage_bucket: str = "case-documents"
    consent_notice_version: str = "2026-12-01"

    llm_provider: LLMProvider = "gemini"
    llm_api_key: SecretStr | None = None
    llm_model: str = "gemini-2.5-flash"
    llm_base_url: AnyHttpUrl | None = None
    llm_max_tokens: int = Field(default=4096, ge=256, le=16384)

    embeddings_provider: EmbeddingsProvider = "gemini"
    embeddings_api_key: SecretStr | None = None
    # gemini-embedding-001 supports outputDimensionality; the schema expects 1536.
    embeddings_model: str = "gemini-embedding-001"
    embeddings_dimension: int = Field(default=1536, ge=1)
    embeddings_base_url: AnyHttpUrl | None = None

    razorpay_key_id: str | None = None
    razorpay_key_secret: SecretStr | None = None
    razorpay_webhook_secret: SecretStr | None = None
    razorpay_plan_citizen_plus: str | None = None
    razorpay_plan_student: str | None = None
    razorpay_plan_advocate_pro: str | None = None

    cors_allowed_origins: tuple[str, ...] = ("http://localhost:3000",)

    max_upload_bytes: int = 10 * 1024 * 1024
    max_pdf_pages: int = 30
    rate_limit_free_queries_per_day: int = 3
    rate_limit_ai_per_minute: int = 20
    rate_limit_ocr_per_ten_minutes: int = 5
    rate_limit_auth_per_minute: int = 5

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance."""

    return Settings()
