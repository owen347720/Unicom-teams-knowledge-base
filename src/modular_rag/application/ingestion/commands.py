"""Input commands and outputs for ingestion use cases."""

from dataclasses import dataclass
from pathlib import Path

from modular_rag.domain.chunks import Chunk
from modular_rag.domain.documents import Document, DocumentVersion


@dataclass(frozen=True, slots=True)
class IngestCommand:
    source: Path
    title: str | None = None


@dataclass(frozen=True, slots=True)
class IngestionResult:
    document: Document
    version: DocumentVersion
    chunks: tuple[Chunk, ...]
    idempotent: bool = False
