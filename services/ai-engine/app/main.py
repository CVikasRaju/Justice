from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.routes.health import router as health_router


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI application.

    Passing explicit settings keeps tests hermetic; production uses the
    validated process environment via get_settings().
    """

    resolved = settings or get_settings()
    is_production = resolved.is_production

    app = FastAPI(
        title="NyayaSetu AI Legal Engine",
        summary="Verified Indian legal retrieval, drafting and compliance APIs.",
        version="0.1.0",
        docs_url=None if is_production else f"{resolved.api_v1_prefix}/docs",
        redoc_url=None,
        openapi_url=None if is_production else f"{resolved.api_v1_prefix}/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved.cors_allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )

    app.include_router(
        health_router,
        prefix=resolved.api_v1_prefix,
        tags=["system"],
    )

    return app


app = create_app()
