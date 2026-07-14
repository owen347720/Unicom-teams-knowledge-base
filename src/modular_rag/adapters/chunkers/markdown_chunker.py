"""Markdown heading-aware chunking with recursive fallback splitting."""

import re
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from modular_rag.adapters.chunkers.semantic_refiner import SemanticRefiner
from modular_rag.domain.chunks import Chunk
from modular_rag.domain.ids import stable_id
from modular_rag.domain.parsing import ParsedDocument

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


@dataclass(frozen=True, slots=True)
class _Section:
    path: tuple[str, ...]
    text: str


class MarkdownChunker:
    def __init__(self, *, chunk_size: int, chunk_overlap: int, min_chunk_size: int) -> None:
        self._chunk_size = chunk_size
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", "。", ". ", " ", ""],
            length_function=len,
        )
        self._refiner = SemanticRefiner(
            min_chunk_size=min_chunk_size,
            max_chunk_size=chunk_size,
        )

    async def split(self, document: ParsedDocument) -> list[Chunk]:
        chunks: list[Chunk] = []
        ordinal = 0
        for section in _parse_sections(document.markdown, document.title):
            section_path = " > ".join(section.path)
            parts = self._splitter.split_text(section.text) if section.text else []
            for local_index, text in enumerate(self._refiner.refine(parts)):
                chunks.append(
                    Chunk(
                        id=stable_id("chk", document.id, section_path, str(local_index)),
                        document_version_id=document.id,
                        text=text,
                        retrieval_text=f"{section_path}\n{text}",
                        ordinal=ordinal,
                        metadata={
                            "section_path": section_path,
                            "source_uri": document.source_uri,
                        },
                    )
                )
                ordinal += 1
        return chunks


def _parse_sections(markdown: str, fallback_title: str) -> list[_Section]:
    headings: list[str] = [fallback_title]
    body: list[str] = []
    sections: list[_Section] = []

    def flush() -> None:
        text = "\n".join(body).strip()
        if text:
            sections.append(_Section(path=tuple(headings), text=text))
        body.clear()

    for line in markdown.splitlines():
        match = _HEADING.match(line)
        if match is None:
            body.append(line)
            continue
        flush()
        level = len(match.group(1))
        title = match.group(2).strip()
        if level == 1:
            headings = [title]
        else:
            headings = headings[: level - 1]
            while len(headings) < level - 1:
                headings.append("Untitled")
            headings.append(title)
    flush()
    return sections
