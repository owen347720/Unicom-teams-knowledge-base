"""Structured MCP tool result models."""

from pydantic import BaseModel, ConfigDict


class ToolSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EvidenceSchema(ToolSchema):
    chunk_id: str
    document_id: str
    title: str
    page: int | None
    score: float


class QueryToolResult(ToolSchema):
    answer: str
    evidence: list[EvidenceSchema]
    trace_id: str
    degraded: bool


class SearchHitSchema(ToolSchema):
    chunk_id: str
    document_version_id: str
    text: str
    score: float
    metadata: dict[str, object]


class SearchToolResult(ToolSchema):
    hits: list[SearchHitSchema]
    degraded: bool


class IngestionToolResult(ToolSchema):
    document_id: str
    version_id: str
    status: str
    chunk_count: int
    idempotent: bool


class OperationToolResult(ToolSchema):
    ok: bool
