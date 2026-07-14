import json

import httpx
import pytest

from modular_rag.adapters.models.openai_compatible_embedding import (
    OpenAICompatibleEmbedding,
)
from modular_rag.adapters.models.openai_compatible_llm import OpenAICompatibleLLM
from modular_rag.domain.errors import DomainError
from modular_rag.domain.models import GenerationRequest


@pytest.mark.asyncio
async def test_llm_maps_openai_compatible_response() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert request.url.path == "/v1/chat/completions"
        assert payload["model"] == "answer-model"
        return httpx.Response(
            200,
            json={
                "model": "answer-model",
                "choices": [{"message": {"content": "answer"}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 2},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleLLM(
            base_url="https://models.example/v1",
            api_key="secret",
            model="answer-model",
            client=client,
        )
        result = await provider.generate(GenerationRequest(prompt="question"))

    assert result.text == "answer"
    assert result.input_tokens == 4
    assert result.output_tokens == 2


@pytest.mark.asyncio
async def test_embedding_batches_documents_and_rejects_dimension_mismatch() -> None:
    call_count = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        payload = json.loads(request.content)
        dimensions = 3 if call_count == 1 else 2
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": index, "embedding": [float(index)] * dimensions}
                    for index, _ in enumerate(payload["input"])
                ]
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleEmbedding(
            base_url="https://models.example/v1",
            api_key="secret",
            model="embed-model",
            batch_size=2,
            client=client,
        )
        with pytest.raises(DomainError) as error:
            await provider.embed_documents(["a", "b", "c"])

    assert call_count == 2
    assert error.value.code == "EMBEDDING_DIMENSION_MISMATCH"


@pytest.mark.asyncio
async def test_llm_retries_only_transient_statuses() -> None:
    attempts = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(429, json={"error": "limited"})
        return httpx.Response(
            200,
            json={"model": "m", "choices": [{"message": {"content": "ok"}}]},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatibleLLM(
            base_url="https://models.example/v1",
            api_key="secret",
            model="m",
            max_retries=1,
            retry_delay_seconds=0,
            client=client,
        )
        result = await provider.generate(GenerationRequest(prompt="question"))

    assert result.text == "ok"
    assert attempts == 2
