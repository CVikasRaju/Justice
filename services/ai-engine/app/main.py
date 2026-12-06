from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.routes.analysis import router as analysis_router
from app.routes.billing import router as billing_router
from app.routes.cases import router as cases_router
from app.routes.drafts import router as drafts_router
from app.routes.health import router as health_router
from app.routes.ocr import router as ocr_router
from app.routes.privacy import router as privacy_router
from app.routes.profile import router as profile_router
from app.security.auth import AuthMiddleware
from app.security.rate_limiter import RateLimitError
from app.services import Services, build_services, default_llm


def create_app(
    settings: Settings | None = None,
    services: Services | None = None,
) -> FastAPI:
    """Build the FastAPI application.

    Explicit settings and services keep tests hermetic; production uses the
    validated process environment and the default service container.
    """

    resolved = settings or get_settings()
    is_production = resolved.is_production
    app_services = services or build_services(resolved, llm=default_llm(resolved))

    app = FastAPI(
        title="NyayaSetu AI Legal Engine",
        summary="Verified Indian legal retrieval, drafting and compliance APIs.",
        version="0.1.0",
        docs_url=None if is_production else f"{resolved.api_v1_prefix}/docs",
        redoc_url=None,
        openapi_url=None if is_production else f"{resolved.api_v1_prefix}/openapi.json",
    )
    app.state.services = app_services

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved.cors_allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )
    app.add_middleware(AuthMiddleware, verifier=app_services.auth)

    @app.exception_handler(RateLimitError)
    async def rate_limit_handler(
        request: Request,
        exc: RateLimitError,
    ) -> JSONResponse:
        del request
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers={"Retry-After": str(exc.retry_after_seconds)},
        )

    app.include_router(
        health_router,
        prefix=resolved.api_v1_prefix,
        tags=["system"],
    )
    app.include_router(cases_router, prefix=resolved.api_v1_prefix)
    app.include_router(analysis_router, prefix=resolved.api_v1_prefix)
    app.include_router(drafts_router, prefix=resolved.api_v1_prefix)
    app.include_router(ocr_router, prefix=resolved.api_v1_prefix)
    app.include_router(privacy_router, prefix=resolved.api_v1_prefix)
    app.include_router(profile_router, prefix=resolved.api_v1_prefix)
    app.include_router(billing_router, prefix=resolved.api_v1_prefix)

    return app


app = create_app()
