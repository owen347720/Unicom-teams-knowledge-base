"""MarkItDown-based PDF parser with explicit image extraction."""

import asyncio
from pathlib import Path
from typing import Protocol

from modular_rag.domain.errors import DomainError
from modular_rag.domain.ids import stable_id
from modular_rag.domain.parsing import ParsedDocument, ParsedImage


class ConverterResult(Protocol):
    text_content: str


class Converter(Protocol):
    def convert(self, source: str) -> ConverterResult: ...


class ImageExtractor(Protocol):
    def extract(self, source: Path) -> tuple[ParsedImage, ...]: ...


class MarkItDownParser:
    def __init__(
        self,
        *,
        converter: Converter | None = None,
        image_extractor: ImageExtractor | None = None,
    ) -> None:
        self._converter = converter or _create_converter()
        self._image_extractor = image_extractor or PyMuPDFImageExtractor()

    async def parse(self, source: Path) -> ParsedDocument:
        try:
            result, images = await asyncio.gather(
                asyncio.to_thread(self._converter.convert, str(source)),
                asyncio.to_thread(self._image_extractor.extract, source),
            )
        except Exception as error:
            raise DomainError(
                code="DOCUMENT_PARSE_FAILED",
                safe_message="文档解析失败",
                details={"source_name": source.name},
            ) from error

        markdown = normalize_markdown(result.text_content)
        source_uri = source.resolve().as_uri()
        return ParsedDocument(
            id=stable_id("parsed", source_uri),
            title=_extract_title(markdown, fallback=source.stem),
            source_uri=source_uri,
            markdown=markdown,
            images=images,
        )


class PyMuPDFImageExtractor:
    def extract(self, source: Path) -> tuple[ParsedImage, ...]:
        import fitz  # type: ignore[import-untyped]

        images: list[ParsedImage] = []
        with fitz.open(source) as document:
            for page_index in range(document.page_count):
                for image_info in document.get_page_images(page_index, full=True):
                    xref = image_info[0]
                    extracted = document.extract_image(xref)
                    extension = str(extracted.get("ext", "png"))
                    images.append(
                        ParsedImage(
                            id=stable_id(
                                "img", source.resolve().as_uri(), str(page_index), str(xref)
                            ),
                            content=bytes(extracted["image"]),
                            media_type=f"image/{extension}",
                            page=page_index + 1,
                        )
                    )
        return tuple(images)


def normalize_markdown(markdown: str) -> str:
    lines = [line.rstrip() for line in markdown.replace("\r\n", "\n").split("\n")]
    return "\n".join(lines).strip() + "\n"


def _extract_title(markdown: str, *, fallback: str) -> str:
    return next(
        (
            line.removeprefix("# ").strip()
            for line in markdown.splitlines()
            if line.startswith("# ")
        ),
        fallback,
    )


def _create_converter() -> Converter:
    from markitdown import MarkItDown

    return MarkItDown(enable_plugins=False)
