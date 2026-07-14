"""Framework-independent domain models and errors."""

from modular_rag.domain.chunks import Chunk, EmbeddedChunk, ScoredChunk
from modular_rag.domain.documents import Document, DocumentVersion, IngestionStatus
from modular_rag.domain.errors import DomainError
from modular_rag.domain.queries import Evidence, QueryRequest, QueryResult

__all__ = [
    "Chunk",
    "Document",
    "DocumentVersion",
    "DomainError",
    "EmbeddedChunk",
    "Evidence",
    "IngestionStatus",
    "QueryRequest",
    "QueryResult",
    "ScoredChunk",
]
