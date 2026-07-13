import pytest

from modular_rag.adapters.chunkers.markdown_chunker import MarkdownChunker
from modular_rag.domain.parsing import ParsedDocument


@pytest.mark.asyncio
async def test_chunker_preserves_heading_boundaries_and_stable_ids() -> None:
    document = ParsedDocument(
        id="parsed_1",
        title="Guide",
        source_uri="file:///guide.md",
        markdown="# Guide\n\nIntro text.\n\n## Install\n\nRun uv.\n\n## Usage\n\nAsk questions.\n",
    )
    chunker = MarkdownChunker(chunk_size=80, chunk_overlap=10, min_chunk_size=5)

    first = await chunker.split(document)
    second = await chunker.split(document)

    assert [chunk.id for chunk in first] == [chunk.id for chunk in second]
    assert any(chunk.metadata["section_path"] == "Guide > Install" for chunk in first)
    assert any(chunk.metadata["section_path"] == "Guide > Usage" for chunk in first)
    assert all("Install" not in chunk.text or "Usage" not in chunk.text for chunk in first)


@pytest.mark.asyncio
async def test_chunker_splits_oversized_section_and_adds_context_prefix() -> None:
    document = ParsedDocument(
        id="parsed_1",
        title="Guide",
        source_uri="file:///guide.md",
        markdown="# Guide\n\n## Details\n\n" + ("sentence " * 40),
    )
    chunker = MarkdownChunker(chunk_size=100, chunk_overlap=20, min_chunk_size=10)

    chunks = await chunker.split(document)

    assert len(chunks) > 1
    assert all(chunk.retrieval_text.startswith("Guide > Details\n") for chunk in chunks)
    assert all(len(chunk.text) <= 100 for chunk in chunks)
