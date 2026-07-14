"""Image-to-text enrichment with persistent content-hash caching."""

import asyncio
import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from typing import cast

from modular_rag.domain.errors import DomainError
from modular_rag.domain.models import ImageDescription, ImageInput
from modular_rag.domain.parsing import ParsedImage
from modular_rag.ports.models import VisionProvider


@dataclass(frozen=True, slots=True)
class EnrichedImage:
    image_id: str
    description: ImageDescription | None
    cached: bool
    error_code: str | None = None


class FileImageDescriptionCache:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> ImageDescription | None:
        async with self._lock:
            payload = await asyncio.to_thread(self._read_all)
        item = payload.get(key)
        if item is None:
            return None
        return ImageDescription(
            summary=str(item["summary"]),
            visible_text=str(item.get("visible_text", "")),
            entities=_string_tuple(item.get("entities", ())),
            relations=_string_tuple(item.get("relations", ())),
            chart_insights=_string_tuple(item.get("chart_insights", ())),
            confidence_notes=str(item.get("confidence_notes", "")),
        )

    async def put(self, key: str, description: ImageDescription) -> None:
        async with self._lock:
            payload = await asyncio.to_thread(self._read_all)
            payload[key] = asdict(description)
            await asyncio.to_thread(self._write_all, payload)

    def _read_all(self) -> dict[str, dict[str, object]]:
        if not self._path.exists():
            return {}
        return cast(
            dict[str, dict[str, object]],
            json.loads(self._path.read_text(encoding="utf-8")),
        )

    def _write_all(self, payload: dict[str, dict[str, object]]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(self._path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        temporary.replace(self._path)


class ImageEnricher:
    def __init__(
        self,
        provider: VisionProvider,
        cache: FileImageDescriptionCache,
        *,
        prompt_version: str,
        max_concurrency: int,
    ) -> None:
        self._provider = provider
        self._cache = cache
        self._prompt_version = prompt_version
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def enrich(self, images: list[ParsedImage]) -> list[EnrichedImage]:
        return list(await asyncio.gather(*(self._enrich_one(image) for image in images)))

    async def _enrich_one(self, image: ParsedImage) -> EnrichedImage:
        key = sha256(image.content + b"\x00" + self._prompt_version.encode()).hexdigest()
        if cached := await self._cache.get(key):
            return EnrichedImage(image_id=image.id, description=cached, cached=True)
        try:
            async with self._semaphore:
                description = await self._provider.describe_image(
                    ImageInput(
                        content=image.content,
                        media_type=image.media_type,
                        context=image.anchor,
                    )
                )
            await self._cache.put(key, description)
            return EnrichedImage(image_id=image.id, description=description, cached=False)
        except DomainError as error:
            return EnrichedImage(
                image_id=image.id,
                description=None,
                cached=False,
                error_code=error.code,
            )


def _string_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(str(item) for item in value)
