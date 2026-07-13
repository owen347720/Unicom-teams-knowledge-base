"""Deterministic fake model providers."""

from collections.abc import Sequence
from hashlib import sha256

from modular_rag.domain.errors import DomainError
from modular_rag.domain.models import (
    GenerationRequest,
    GenerationResult,
    ImageDescription,
    ImageInput,
)


class FakeEmbeddingProvider:
    def __init__(self, *, dimensions: int = 8) -> None:
        self.dimensions = dimensions

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def _embed(self, text: str) -> list[float]:
        digest = sha256(text.encode("utf-8")).digest()
        return [digest[index] / 255 for index in range(self.dimensions)]


class FakeLLMProvider:
    def __init__(self, *, responses: Sequence[str] = ()) -> None:
        self._responses = list(responses)
        self.fail_with: DomainError | None = None

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        if self.fail_with is not None:
            raise self.fail_with
        text = self._responses.pop(0) if self._responses else request.prompt
        return GenerationResult(text=text, model="fake-llm")


class FakeVisionProvider:
    def __init__(self, *, result: ImageDescription) -> None:
        self.result = result
        self.fail_with: DomainError | None = None
        self.calls: list[ImageInput] = []

    async def describe_image(self, image: ImageInput) -> ImageDescription:
        self.calls.append(image)
        if self.fail_with is not None:
            raise self.fail_with
        return self.result
