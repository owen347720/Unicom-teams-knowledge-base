from pathlib import Path
from types import SimpleNamespace

import pytest

from modular_rag.adapters.parsers.markitdown_parser import MarkItDownParser
from modular_rag.domain.errors import DomainError
from modular_rag.domain.parsing import ParsedImage


class StubConverter:
    def convert(self, source: str) -> SimpleNamespace:
        assert source.endswith("guide.pdf")
        return SimpleNamespace(text_content="# Guide\r\n\r\nBody   \r\n")


class StubImageExtractor:
    def extract(self, source: Path) -> tuple[ParsedImage, ...]:
        return (ParsedImage(id="img_1", content=b"png", media_type="image/png", page=1),)


@pytest.mark.asyncio
async def test_parser_normalizes_markdown_and_returns_images(tmp_path: Path) -> None:
    source = tmp_path / "guide.pdf"
    source.write_bytes(b"pdf")
    parser = MarkItDownParser(converter=StubConverter(), image_extractor=StubImageExtractor())

    result = await parser.parse(source)

    assert result.title == "Guide"
    assert result.markdown == "# Guide\n\nBody\n"
    assert result.images[0].page == 1


@pytest.mark.asyncio
async def test_parser_maps_converter_failure_to_domain_error(tmp_path: Path) -> None:
    class FailingConverter:
        def convert(self, source: str) -> SimpleNamespace:
            raise RuntimeError(source)

    source = tmp_path / "broken.pdf"
    source.write_bytes(b"broken")
    parser = MarkItDownParser(converter=FailingConverter(), image_extractor=StubImageExtractor())

    with pytest.raises(DomainError) as error:
        await parser.parse(source)

    assert error.value.code == "DOCUMENT_PARSE_FAILED"
