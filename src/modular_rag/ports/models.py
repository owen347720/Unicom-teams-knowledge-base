"""Model provider ports."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from modular_rag.domain.models import (
    GenerationRequest,
    GenerationResult,
    ImageDescription,
    ImageInput,
)


@runtime_checkable
class LLMProvider(Protocol):
    async def generate(self, request: GenerationRequest) -> GenerationResult: ...


@runtime_checkable
class EmbeddingProvider(Protocol):
    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


@runtime_checkable
class VisionProvider(Protocol):
    async def describe_image(self, image: ImageInput) -> ImageDescription: ...
