"""Ingestion job models."""

from dataclasses import dataclass

from modular_rag.domain.documents import IngestionStatus


@dataclass(frozen=True, slots=True)
class IngestionJob:
    id: str
    document_version_id: str
    status: IngestionStatus
    revision: int
    error_code: str | None = None
    error_message: str | None = None
