"""Structured-output LLM reranker."""

import json
from collections.abc import Sequence
from typing import Literal, cast

from modular_rag.domain.chunks import ScoredChunk
from modular_rag.domain.errors import DomainError
from modular_rag.domain.models import GenerationRequest
from modular_rag.ports.models import LLMProvider

FailureMode = Literal["raise", "passthrough"]


class LLMReranker:
    def __init__(self, *, llm: LLMProvider, failure_mode: FailureMode = "raise") -> None:
        self._llm = llm
        self._failure_mode = failure_mode

    async def rerank(
        self,
        query: str,
        chunks: Sequence[ScoredChunk],
        top_k: int,
    ) -> list[ScoredChunk]:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        if not chunks:
            return []
        try:
            response = await self._llm.generate(
                GenerationRequest(
                    system_prompt=(
                        "You rerank evidence. Return JSON only as "
                        '{"ranking":[{"chunk_id":"...","score":0.0}]}.'
                    ),
                    prompt=self._build_prompt(query, chunks),
                    temperature=0.0,
                )
            )
            return self.parse_ranking(response.text, chunks, top_k)
        except Exception:
            if self._failure_mode == "passthrough":
                return list(chunks[:top_k])
            raise

    @staticmethod
    def _build_prompt(query: str, chunks: Sequence[ScoredChunk]) -> str:
        candidates = [
            {"chunk_id": item.chunk.id, "text": item.chunk.retrieval_text}
            for item in chunks
        ]
        return f"Query: {query}\nCandidates:\n{json.dumps(candidates, ensure_ascii=False)}"

    @staticmethod
    def parse_ranking(
        payload: str,
        chunks: Sequence[ScoredChunk],
        top_k: int,
    ) -> list[ScoredChunk]:
        try:
            body = json.loads(payload)
            rows = cast("list[object]", body["ranking"])
            by_id = {item.chunk.id: item for item in chunks}
            seen: set[str] = set()
            ranked: list[ScoredChunk] = []
            for raw_row in rows:
                if not isinstance(raw_row, dict):
                    raise TypeError
                chunk_id = str(raw_row["chunk_id"])
                if chunk_id not in by_id:
                    raise ValueError(f"unknown candidate: {chunk_id}")
                if chunk_id in seen:
                    raise ValueError(f"duplicate candidate: {chunk_id}")
                seen.add(chunk_id)
                original = by_id[chunk_id]
                ranked.append(
                    ScoredChunk(
                        chunk=original.chunk,
                        score=float(raw_row["score"]),
                        ranks=original.ranks,
                    )
                )
            return ranked[:top_k]
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            raise DomainError(
                code="RERANK_INVALID_RESPONSE",
                safe_message=f"invalid LLM ranking: {error}",
            ) from error
