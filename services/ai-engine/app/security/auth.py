"""Supabase access-token verification.

The backend never trusts `user_id`, `tier`, or `role` from a JSON body. It
derives identity only from a verified JWT, and supports both current
asymmetric signing keys (JWKS) and legacy HS256 projects.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

import jwt
from fastapi import Request
from jwt import PyJWKClient
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, Response

from app.config import Settings


class AuthError(Exception):
    """A token is missing, malformed, expired, or not a user access token."""


@dataclass(frozen=True)
class SupabaseUser:
    id: uuid.UUID
    email: str | None
    role: str
    claims: dict[str, Any]


class SupabaseJWTVerifier:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._jwks_client: PyJWKClient | None = None

    def _jwks(self) -> PyJWKClient:
        if self._jwks_client is None:
            url = self._settings.supabase_jwks_url
            resolved = (
                str(url)
                if url is not None
                else f"{str(self._settings.supabase_url).rstrip('/')}/auth/v1/.well-known/jwks.json"
            )
            self._jwks_client = PyJWKClient(resolved, cache_keys=True)
        return self._jwks_client

    def verify(self, token: str) -> SupabaseUser:
        if not token or len(token) > 4096:
            raise AuthError("Invalid access token")

        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise AuthError("Invalid access token") from exc

        algorithm = header.get("alg")
        if not isinstance(algorithm, str):
            raise AuthError("Invalid access token")

        if algorithm == "HS256":
            secret = self._settings.supabase_jwt_secret
            if secret is None:
                raise AuthError("HS256 JWT verification is not configured")
            key: Any = secret.get_secret_value()
        elif algorithm in {"RS256", "ES256"}:
            try:
                key = self._jwks().get_signing_key_from_jwt(token).key
            except jwt.PyJWTError as exc:
                raise AuthError("Unable to resolve the token signing key") from exc
        else:
            raise AuthError("Unsupported token algorithm")

        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=[algorithm],
                audience=self._settings.supabase_jwt_audience,
                options={"require": ["exp", "sub", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise AuthError("Invalid or expired access token") from exc

        if claims.get("role") != "authenticated":
            raise AuthError("Not a user access token")

        try:
            user_id = uuid.UUID(str(claims["sub"]))
        except (KeyError, ValueError) as exc:
            raise AuthError("Invalid subject claim") from exc

        email = claims.get("email")
        return SupabaseUser(
            id=user_id,
            email=str(email) if email is not None else None,
            role="authenticated",
            claims=dict(claims),
        )


class AuthMiddleware(BaseHTTPMiddleware):
    """Require a verified Supabase user token on every non-public route."""

    # The Razorpay webhook authenticates with an HMAC signature instead of a
    # Supabase token, so it must bypass the JWT middleware.
    PUBLIC_PATHS = frozenset(
        {
            "/api/v1/health",
            "/health",
            "/api/v1/billing/razorpay-webhook",
        }
    )

    def __init__(self, app: Any, verifier: SupabaseJWTVerifier) -> None:  # noqa: ANN401
        super().__init__(app)
        self._verifier = verifier

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        path = request.url.path
        is_docs = path.startswith("/api/v1/docs") or path == "/api/v1/openapi.json"
        if request.method == "OPTIONS" or path in self.PUBLIC_PATHS or is_docs:
            return await call_next(request)

        authorization = request.headers.get("Authorization", "")
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token:
            return JSONResponse({"detail": "Not authenticated"}, status_code=401)

        try:
            user = self._verifier.verify(token)
        except AuthError as exc:
            return JSONResponse({"detail": str(exc)}, status_code=401)

        request.state.user = user
        return await call_next(request)


def get_current_user(request: Request) -> SupabaseUser:
    user = getattr(request.state, "user", None)
    if not isinstance(user, SupabaseUser):
        raise AuthError("Not authenticated")
    return user
