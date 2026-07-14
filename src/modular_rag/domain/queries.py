"""Query request and result models."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class QueryRequest:
    question: str
    top_k: int = 8
    include_evidence: bool = True

    def __post_init__(self) -> None:
        if not self.question.strip():
            raise ValueError("question must not be blank")
        if self.top_k < 1:
            raise ValueError("top_k must be at least 1")


@dataclass(frozen=True, slots=True)
class Evidence:
    chunk_id: str
    document_id: str
    title: str
    page: int | None
    score: float


@dataclass(frozen=True, slots=True)
class QueryResult:
    answer: str
    evidence: tuple[Evidence, ...]
    trace_id: str
    degraded: bool = False
