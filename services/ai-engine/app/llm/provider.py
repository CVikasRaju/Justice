"""Provider-agnostic LLM client.

Every adapter takes the same message list and returns raw model text. The
orchestrator parses and validates the response, then runs the deterministic
citation verifier; the provider never decides whether a citation is valid.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

import httpx

from app.config import Settings


class LLMError(Exception):
    pass


class LLMProvider(Protocol):
    model_name: str

    async def complete(self, messages: Sequence[Mapping[str, str]]) -> str: ...

    async def aclose(self) -> None: ...


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        client: httpx.AsyncClient | None = None,
        max_tokens: int = 4096,
    ) -> None:
        self.model_name = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._max_tokens = max_tokens
        self._client = client or httpx.AsyncClient(timeout=90.0)
        self._owns_client = client is None

    async def complete(self, messages: Sequence[Mapping[str, str]]) -> str:
        try:
            response = await self._client.post(
                f"{self._base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    "model": self.model_name,
                    "messages": list(messages),
                    "temperature": 0.0,
                    "max_tokens": self._max_tokens,
                },
            )
            response.raise_for_status()
            payload: Any = response.json()
            choices = payload.get("choices")
            if not isinstance(choices, list) or not choices:
                raise LLMError("The LLM returned no choices")
            message = choices[0].get("message")
            content = message.get("content") if isinstance(message, dict) else None
            if not isinstance(content, str) or not content.strip():
                raise LLMError("The LLM returned an empty answer")
            return content
        except httpx.HTTPError as exc:
            raise LLMError("The LLM provider request failed") from exc

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()


class AnthropicProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.anthropic.com/v1",
        client: httpx.AsyncClient | None = None,
        max_tokens: int = 4096,
    ) -> None:
        self.model_name = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._max_tokens = max_tokens
        self._client = client or httpx.AsyncClient(timeout=90.0)
        self._owns_client = client is None

    async def complete(self, messages: Sequence[Mapping[str, str]]) -> str:
        system_parts = [
            str(message["content"]) for message in messages if message.get("role") == "system"
        ]
        conversation = [
            {"role": str(message["role"]), "content": str(message["content"])}
            for message in messages
            if message.get("role") != "system"
        ]
        try:
            response = await self._client.post(
                f"{self._base_url}/messages",
                headers={
                    "x-api-key": self._api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json={
                    "model": self.model_name,
                    "max_tokens": self._max_tokens,
                    "temperature": 0.0,
                    "system": "\n".join(system_parts),
                    "messages": conversation,
                },
            )
            response.raise_for_status()
            payload: Any = response.json()
            content = payload.get("content")
            if not isinstance(content, list) or not content:
                raise LLMError("Anthropic returned an empty answer")
            blocks = [
                block.get("text")
                for block in content
                if isinstance(block, dict) and block.get("type") == "text"
            ]
            text = "\n".join(block for block in blocks if isinstance(block, str))
            if not text.strip():
                raise LLMError("Anthropic returned an empty text block")
            return text
        except httpx.HTTPError as exc:
            raise LLMError("The Anthropic request failed") from exc

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()


class GeminiProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        client: httpx.AsyncClient | None = None,
        max_tokens: int = 4096,
    ) -> None:
        self.model_name = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._max_tokens = max_tokens
        self._client = client or httpx.AsyncClient(timeout=90.0)
        self._owns_client = client is None

    async def complete(self, messages: Sequence[Mapping[str, str]]) -> str:
        system_text = "\n".join(
            str(message["content"]) for message in messages if message.get("role") == "system"
        )
        contents = [
            {
                "role": "user",
                "parts": [{"text": str(message["content"])}],
            }
            for message in messages
            if message.get("role") != "system"
        ]
        try:
            response = await self._client.post(
                f"{self._base_url}/models/{self.model_name}:generateContent",
                headers={"x-goog-api-key": self._api_key},
                json={
                    "systemInstruction": {"parts": [{"text": system_text}]},
                    "contents": contents,
                    "generationConfig": {
                        "temperature": 0.0,
                        "maxOutputTokens": self._max_tokens,
                    },
                },
            )
            response.raise_for_status()
            payload: Any = response.json()
            candidates = payload.get("candidates")
            if not isinstance(candidates, list) or not candidates:
                raise LLMError("Gemini returned no candidates")
            content = candidates[0].get("content")
            parts = content.get("parts") if isinstance(content, dict) else None
            if not isinstance(parts, list) or not parts:
                raise LLMError("Gemini returned no content parts")
            text = parts[0].get("text")
            if not isinstance(text, str) or not text.strip():
                raise LLMError("Gemini returned an empty answer")
            return text
        except httpx.HTTPError as exc:
            raise LLMError("The Gemini request failed") from exc

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()


def build_llm_provider(
    settings: Settings,
    *,
    client: httpx.AsyncClient | None = None,
) -> LLMProvider:
    provider = settings.llm_provider
    api_key = (
        settings.llm_api_key.get_secret_value()
        if settings.llm_api_key is not None
        else None
    )
    model = settings.llm_model
    base_url = str(settings.llm_base_url) if settings.llm_base_url is not None else None

    if provider == "vllm":
        if not base_url:
            raise ValueError("vLLM requires LLM_BASE_URL")
        return OpenAICompatibleProvider(
            api_key=api_key or "not-needed",
            model=model,
            base_url=base_url,
            client=client,
            max_tokens=settings.llm_max_tokens,
        )

    if not api_key:
        raise ValueError(f"{provider} requires an LLM API key")

    if provider == "gemini":
        return GeminiProvider(
            api_key=api_key,
            model=model,
            base_url=base_url or "https://generativelanguage.googleapis.com/v1beta",
            client=client,
            max_tokens=settings.llm_max_tokens,
        )
    if provider == "anthropic":
        return AnthropicProvider(
            api_key=api_key,
            model=model,
            base_url=base_url or "https://api.anthropic.com/v1",
            client=client,
            max_tokens=settings.llm_max_tokens,
        )
    if provider == "openai":
        return OpenAICompatibleProvider(
            api_key=api_key,
            model=model,
            base_url=base_url or "https://api.openai.com/v1",
            client=client,
            max_tokens=settings.llm_max_tokens,
        )
    raise ValueError(f"Unsupported LLM provider: {provider}")
