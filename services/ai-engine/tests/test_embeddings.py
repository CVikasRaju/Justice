import json
import math

import httpx
import pytest

from ingestion.embeddings import (
    GeminiEmbedder,
    LocalHashEmbedder,
    OpenAIEmbedder,
    build_embedder,
)


def test_local_embedder_is_deterministic_and_normalized():
    embedder = LocalHashEmbedder(dimension=64)
    first = embedder.embed_query("cheating and dishonest inducement")
    second = embedder.embed_query("cheating and dishonest inducement")
    different = embedder.embed_query("recording of search and seizure")

    assert len(first) == 64
    assert first == second
    assert first != different
    assert math.isclose(sum(value * value for value in first), 1.0, rel_tol=1e-9)


def test_local_embedder_handles_empty_text():
    vector = LocalHashEmbedder(dimension=16).embed_query("")
    assert len(vector) == 16
    assert all(value == 0.0 for value in vector)


def test_gemini_adapter_request_and_response_shape():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith(":batchEmbedContents")
        assert request.headers["x-goog-api-key"] == "test-key"
        payload = json.loads(request.content)
        assert payload["requests"][0]["outputDimensionality"] == 8
        assert payload["requests"][0]["content"]["parts"][0]["text"] == "cheating"
        return httpx.Response(
            200,
            json={"embeddings": [{"values": [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        embedder = GeminiEmbedder(api_key="test-key", dimension=8, client=client)
        vector = embedder.embed_query("cheating")
    finally:
        client.close()

    assert len(vector) == 8
    assert vector[0] == pytest.approx(1.0)


def test_openai_adapter_request_and_response_shape():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/embeddings")
        assert request.headers["authorization"] == "Bearer test-key"
        payload = json.loads(request.content)
        assert payload["dimensions"] == 8
        assert payload["input"] == ["search"]
        return httpx.Response(
            200,
            json={"data": [{"index": 0, "embedding": [1.0] + [0.0] * 7}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        embedder = OpenAIEmbedder(api_key="test-key", dimension=8, client=client)
        vector = embedder.embed_query("search")
    finally:
        client.close()

    assert len(vector) == 8
    assert vector[0] == pytest.approx(1.0)


def test_hosted_provider_fails_closed_without_key():
    with pytest.raises(ValueError, match="require an API key"):
        build_embedder("gemini", api_key=None)
    with pytest.raises(ValueError, match="require an API key"):
        build_embedder("openai", api_key=None)


def test_local_provider_needs_no_key():
    embedder = build_embedder("local", dimension=32)
    assert isinstance(embedder, LocalHashEmbedder)
    assert len(embedder.embed_query("bail")) == 32
