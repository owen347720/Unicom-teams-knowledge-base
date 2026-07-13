"""Document aggregate models."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class IngestionStatus(StrEnum):
    """Lifecycle states for a document version ingestion."""

    PENDING = "pending"
    PARSING = "parsing"
    ENRICHING = "enriching"
    CHUNKING = "chunking"
    INDEXING = "indexing"
    COMPLETED = "completed"
    FAILED = "failed"
    TOMBSTONED = "tombstoned"


@dataclass(frozen=True, slots=True)
class Document:
    id: str
    title: str
    source_uri: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DocumentVersion:
    id: str
    document_id: str
    content_hash: str
    pipeline_version: str
    status: IngestionStatus
    created_at: datetime
