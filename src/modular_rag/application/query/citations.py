"""Stable citation labels and evidence mapping."""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from modular_rag.domain.chunks import ScoredChunk
from modular_rag.domain.queries import Evidence

_CITATION_PATTERN = re.compile(r"\[S(\d+)]")


@dataclass(frozen=True, slots=True)
class CitationBundle:
    context: str
    evidence: tuple[Evidence, ...]


class CitationBuilder:
    def build_prompt_context(self, chunks: Sequence[ScoredChunk]) -> CitationBundle:
        sections: list[str] = []
        evidence: list[Evidence] = []
        for index, item in enumerate(chunks, start=1):
            metadata = item.chunk.metadata
            document_id = str(metadata.get("document_id", item.chunk.document_version_id))
            title = str(metadata.get("title", document_id))
            raw_page = metadata.get("page")
            page = raw_page if isinstance(raw_page, int) else None
            sections.append(f"[S{index}] {item.chunk.text}")
            evidence.append(
                Evidence(
                    chunk_id=item.chunk.id,
                    document_id=document_id,
                    title=title,
                    page=page,
                    score=item.score,
                )
            )
        return CitationBundle(context="\n\n".join(sections), evidence=tuple(evidence))

    def validate_citations(self, answer: str, bundle: CitationBundle) -> bool:
        labels = [int(match) for match in _CITATION_PATTERN.findall(answer)]
        return all(1 <= label <= len(bundle.evidence) for label in labels)
