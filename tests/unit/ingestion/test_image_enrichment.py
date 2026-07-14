from pathlib import Path

import pytest

from fakes.models import FakeVisionProvider
from modular_rag.application.ingestion.image_enrichment import (
    FileImageDescriptionCache,
    ImageEnricher,
)
from modular_rag.domain.errors import DomainError
from modular_rag.domain.models import ImageDescription
from modular_rag.domain.parsing import ParsedImage


@pytest.mark.asyncio
async def test_image_description_is_cached_by_content_and_prompt_version(tmp_path: Path) -> None:
    provider = FakeVisionProvider(result=ImageDescription(summary="A chart"))
    cache = FileImageDescriptionCache(tmp_path / "image-descriptions.json")
    enricher = ImageEnricher(provider, cache, prompt_version="v1", max_concurrency=2)
    image = ParsedImage(id="img_1", content=b"same", media_type="image/png", page=1)

    first = await enricher.enrich([image])
    second = await enricher.enrich([image])

    assert first[0].description.summary == "A chart"
    assert first[0].cached is False
    assert second[0].cached is True
    assert len(provider.calls) == 1


@pytest.mark.asyncio
async def test_vision_failure_degrades_without_aborting_batch(tmp_path: Path) -> None:
    provider = FakeVisionProvider(result=ImageDescription(summary="unused"))
    provider.fail_with = DomainError(code="MODEL_TIMEOUT", safe_message="timeout")
    enricher = ImageEnricher(
        provider,
        FileImageDescriptionCache(tmp_path / "cache.json"),
        prompt_version="v1",
        max_concurrency=1,
    )
    image = ParsedImage(id="img_1", content=b"image", media_type="image/png")

    results = await enricher.enrich([image])

    assert results[0].description is None
    assert results[0].error_code == "MODEL_TIMEOUT"
