"""Private Supabase Storage adapter.

Documents live in a private bucket under random UUID paths. The service-role
key stays on the backend. Previews use 60-second signed URLs only after the
caller's ownership has already been checked.
"""

from __future__ import annotations

import uuid
from typing import Protocol

import httpx

from app.config import Settings


class StorageError(Exception):
    pass


class StorageBackend(Protocol):
    async def upload(self, path: str, data: bytes, content_type: str) -> None: ...

    async def delete(self, path: str) -> None: ...

    async def signed_url(self, path: str, expires_in: int = 60) -> str: ...


class SupabaseStorage:
    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._client = client or httpx.AsyncClient(timeout=30.0)
        self._owns_client = client is None

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": (
                f"Bearer {self._settings.supabase_service_role_key.get_secret_value()}"
            ),
            "apikey": self._settings.supabase_service_role_key.get_secret_value(),
        }

    def _url(self, path: str) -> str:
        base = str(self._settings.supabase_url).rstrip("/")
        bucket = self._settings.supabase_storage_bucket
        return f"{base}/storage/v1/object/{bucket}/{path}"

    def _sign_url(self, path: str) -> str:
        base = str(self._settings.supabase_url).rstrip("/")
        bucket = self._settings.supabase_storage_bucket
        return f"{base}/storage/v1/object/sign/{bucket}/{path}"

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        try:
            response = await self._client.post(
                self._url(path),
                headers={**self._headers, "Content-Type": content_type},
                content=data,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise StorageError("Unable to store the uploaded document") from exc

    async def delete(self, path: str) -> None:
        try:
            response = await self._client.request(
                "DELETE",
                self._url(path),
                headers=self._headers,
                json={"prefixes": [path]},
            )
            if response.status_code not in {200, 204, 404}:
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise StorageError("Unable to delete the stored document") from exc

    async def signed_url(self, path: str, expires_in: int = 60) -> str:
        try:
            response = await self._client.post(
                self._sign_url(path),
                headers=self._headers,
                json={"expiresIn": expires_in},
            )
            response.raise_for_status()
            payload = response.json()
            signed_path = payload.get("signedURL")
            if not isinstance(signed_path, str):
                raise StorageError("Storage did not return a signed URL")
            base = str(self._settings.supabase_url).rstrip("/")
            return f"{base}/storage/v1{signed_path}"
        except httpx.HTTPError as exc:
            raise StorageError("Unable to sign the document URL") from exc


def random_document_path(extension: str) -> str:
    return f"{uuid.uuid4()}.{extension}"
