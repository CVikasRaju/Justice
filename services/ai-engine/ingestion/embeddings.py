"""Embedding providers for statute ingestion and query embedding.

Production uses a hosted 1536-dimension model. `LocalHashEmbedder` is a real,
deterministic lexical embedder for offline development, CI and tests; it is
not presented as a semantic replacement for a hosted model.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from typing import Any, Protocol

import httpx

TOKEN_RE = re.compile(r"[a-z0-9]+")
DEFAULT_DIMENSION = 1536


class EmbeddingProvider(Protocol):
    """Minimal interface shared by hosted and local embedding providers."""

    @property
    def dimension(self) -> int: ...

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...

    def close(self) -> None: ...


def _l2_normalize(values: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        return list(values)
    return [value / norm for value in values]


class LocalHashEmbedder:
    """Deterministic signed feature hashing over word unigrams and bigrams."""

    def __init__(self, dimension: int = DEFAULT_DIMENSION) -> None:
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    def _bucket(self, token: str) -> tuple[int, float]:
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % self._dimension
        sign = 1.0 if digest[4] & 1 else -1.0
        return index, sign

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dimension
        tokens = TOKEN_RE.findall(text.lower())
        for token in tokens:
            index, sign = self._bucket(token)
            vector[index] += sign
        for left, right in zip(tokens, tokens[1:], strict=False):
            index, sign = self._bucket(f"{left}_{right}")
            vector[index] += 0.5 * sign
        return _l2_normalize(vector)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def close(self) -> None:
        """Local provider owns no resources."""


class GeminiEmbedder:
    """Google Gemini embeddings via `batchEmbedContents`."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-embedding-001",
        dimension: int = DEFAULT_DIMENSION,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        client: httpx.Client | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("Gemini embeddings require an API key")
        self._api_key = api_key
        self._model = model
        self._dimension = dimension
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=60.0)
        self._owns_client = client is None

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        requests = [
            {
                "model": f"models/{self._model}",
                "content": {"parts": [{"text": text}]},
                "outputDimensionality": self._dimension,
            }
            for text in texts
        ]
        response = self._client.post(
            f"{self._base_url}/models/{self._model}:batchEmbedContents",
            headers={"x-goog-api-key": self._api_key},
            json={"requests": requests},
        )
        response.raise_for_status()
        payload: Any = response.json()
        embeddings = payload.get("embeddings")
        if not isinstance(embeddings, list) or len(embeddings) != len(texts):
            raise ValueError("Gemini returned an unexpected embedding count")
        vectors: list[list[float]] = []
        for item in embeddings:
            values = item.get("values") if isinstance(item, dict) else None
            if not isinstance(values, list) or len(values) != self._dimension:
                raise ValueError("Gemini returned an embedding with the wrong dimension")
            vectors.append(_l2_normalize([float(value) for value in values]))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    def close(self) -> None:
        if self._owns_client:
            self._client.close()


class OpenAIEmbedder:
    """OpenAI-compatible embeddings (also works with vLLM/TEI gateways)."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "text-embedding-3-small",
        dimension: int = DEFAULT_DIMENSION,
        base_url: str = "https://api.openai.com/v1",
        client: httpx.Client | None = None,
    ) -> None:
        if not api_key:
            raise ValueError("OpenAI embeddings require an API key")
        self._api_key = api_key
        self._model = model
        self._dimension = dimension
        self._base_url = base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=60.0)
        self._owns_client = client is None

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self._client.post(
            f"{self._base_url}/embeddings",
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={
                "model": self._model,
                "input": list(texts),
                "dimensions": self._dimension,
            },
        )
        response.raise_for_status()
        payload: Any = response.json()
        data = payload.get("data")
        if not isinstance(data, list) or len(data) != len(texts):
            raise ValueError("Embedding provider returned an unexpected result count")
        ordered = sorted(data, key=lambda item: item.get("index", 0))
        vectors: list[list[float]] = []
        for item in ordered:
            values = item.get("embedding") if isinstance(item, dict) else None
            if not isinstance(values, list) or len(values) != self._dimension:
                raise ValueError("Embedding provider returned the wrong dimension")
            vectors.append(_l2_normalize([float(value) for value in values]))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    def close(self) -> None:
        if self._owns_client:
            self._client.close()


def build_embedder(
    provider: str,
    *,
    api_key: str | None = None,
    model: str | None = None,
    dimension: int = DEFAULT_DIMENSION,
    base_url: str | None = None,
    client: httpx.Client | None = None,
) -> EmbeddingProvider:
    """Create a provider, failing closed when a hosted provider lacks a key."""

    if provider == "local":
        return LocalHashEmbedder(dimension=dimension)
    if not api_key:
        raise ValueError(f"{provider} embeddings require an API key")
    if provider == "gemini":
        return GeminiEmbedder(
            api_key=api_key,
            model=model or "gemini-embedding-001",
            dimension=dimension,
            base_url=base_url or "https://generativelanguage.googleapis.com/v1beta",
            client=client,
        )
    if provider == "openai":
        return OpenAIEmbedder(
            api_key=api_key,
            model=model or "text-embedding-3-small",
            dimension=dimension,
            base_url=base_url or "https://api.openai.com/v1",
            client=client,
        )
    raise ValueError(f"Unsupported embedding provider: {provider}")
