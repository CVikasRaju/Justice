import json

import httpx
import pytest

from app.config import Settings
from app.llm.provider import (
    AnthropicProvider,
    GeminiProvider,
    OpenAICompatibleProvider,
    build_llm_provider,
)


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "test",
        "supabase_url": "https://test.supabase.co",
        "supabase_service_role_key": "test-service-role-key",
        "_env_file": None,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_openai_compatible_adapter_request_and_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        assert request.headers["authorization"] == "Bearer test-key"
        payload = json.loads(request.content)
        assert payload["model"] == "test-model"
        assert payload["messages"][0]["role"] == "system"
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"ok": true}'}}]},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        provider = OpenAICompatibleProvider(
            api_key="test-key",
            model="test-model",
            client=client,
        )
        text = await provider.complete(
            [
                {"role": "system", "content": "Return JSON"},
                {"role": "user", "content": "Analyze"},
            ]
        )
    finally:
        await client.aclose()

    assert text == '{"ok": true}'


@pytest.mark.asyncio
async def test_gemini_adapter_request_and_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith(":generateContent")
        assert request.headers["x-goog-api-key"] == "test-key"
        payload = json.loads(request.content)
        assert payload["systemInstruction"]["parts"][0]["text"] == "Return JSON"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": '{"role_mode": "citizen"}'}]}}
                ]
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        provider = GeminiProvider(
            api_key="test-key",
            model="gemini-test",
            client=client,
        )
        text = await provider.complete(
            [
                {"role": "system", "content": "Return JSON"},
                {"role": "user", "content": "Analyze"},
            ]
        )
    finally:
        await client.aclose()

    assert '"citizen"' in text


@pytest.mark.asyncio
async def test_anthropic_adapter_request_and_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/messages")
        assert request.headers["x-api-key"] == "test-key"
        payload = json.loads(request.content)
        assert payload["system"] == "Return JSON"
        assert payload["messages"][0]["role"] == "user"
        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": '{"ok": true}'}]},
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    try:
        provider = AnthropicProvider(
            api_key="test-key",
            model="claude-test",
            client=client,
        )
        text = await provider.complete(
            [
                {"role": "system", "content": "Return JSON"},
                {"role": "user", "content": "Analyze"},
            ]
        )
    finally:
        await client.aclose()

    assert text == '{"ok": true}'


def test_hosted_provider_fails_closed_without_a_key() -> None:
    with pytest.raises(ValueError, match="requires an LLM API key"):
        build_llm_provider(
            _settings(llm_provider="gemini", llm_api_key=None),
        )


def test_vllm_requires_a_base_url() -> None:
    with pytest.raises(ValueError, match="vLLM requires LLM_BASE_URL"):
        build_llm_provider(
            _settings(llm_provider="vllm", llm_api_key=None, llm_base_url=None),
        )
