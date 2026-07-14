import pytest

from fakes.models import FakeEmbeddingProvider, FakeLLMProvider, FakeVisionProvider
from modular_rag.domain.errors import DomainError
from modular_rag.domain.models import GenerationRequest, ImageDescription, ImageInput
from modular_rag.ports.models import EmbeddingProvider, LLMProvider, VisionProvider


@pytest.mark.asyncio
async def test_fake_embedding_is_deterministic_and_matches_port() -> None:
    provider = FakeEmbeddingProvider(dimensions=4)

    first = await provider.embed_query("same")
    second = await provider.embed_query("same")

    assert isinstance(provider, EmbeddingProvider)
    assert first == second
    assert len(first) == 4


@pytest.mark.asyncio
async def test_fake_llm_can_return_output_or_stable_failure() -> None:
    provider = FakeLLMProvider(responses=["first"])

    result = await provider.generate(GenerationRequest(prompt="question"))

    assert isinstance(provider, LLMProvider)
    assert result.text == "first"

    provider.fail_with = DomainError(code="MODEL_TIMEOUT", safe_message="timeout")
    with pytest.raises(DomainError, match="timeout"):
        await provider.generate(GenerationRequest(prompt="again"))


@pytest.mark.asyncio
async def test_fake_vision_matches_port() -> None:
    expected = ImageDescription(summary="A chart")
    provider = FakeVisionProvider(result=expected)

    result = await provider.describe_image(ImageInput(content=b"image", media_type="image/png"))

    assert isinstance(provider, VisionProvider)
    assert result == expected
