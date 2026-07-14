"""Persistent Chroma vector store adapter."""

import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

import chromadb
from chromadb.api.types import Embeddings, IncludeEnum
from chromadb.config import Settings

from modular_rag.domain.chunks import Chunk, EmbeddedChunk, ScoredChunk, UpsertResult
from modular_rag.domain.errors import DomainError


class ChromaVectorStore:
    def __init__(
        self,
        *,
        path: Path,
        collection_name: str,
        embedding_fingerprint: str,
    ) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(path),
            settings=Settings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            metadata={"embedding_fingerprint": embedding_fingerprint},
            embedding_function=None,
        )
        actual = (self._collection.metadata or {}).get("embedding_fingerprint")
        if actual != embedding_fingerprint:
            raise DomainError(
                code="VECTORSTORE_FINGERPRINT_MISMATCH",
                safe_message="向量索引与当前 Embedding 配置不兼容",
                details={"expected": embedding_fingerprint, "actual": actual},
            )

    async def upsert(self, chunks: Sequence[EmbeddedChunk]) -> UpsertResult:
        return await asyncio.to_thread(self._upsert, chunks)

    def _upsert(self, chunks: Sequence[EmbeddedChunk]) -> UpsertResult:
        ids = [item.chunk.id for item in chunks]
        existing = self._collection.get(ids=ids, include=[])
        existing_ids = set(existing["ids"])
        embeddings = cast(Embeddings, [list(item.embedding) for item in chunks])
        self._collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=[item.chunk.retrieval_text for item in chunks],
            metadatas=[_metadata(item.chunk) for item in chunks],
        )
        created = sum(chunk_id not in existing_ids for chunk_id in ids)
        return UpsertResult(created=created, updated=len(ids) - created)

    async def search(self, embedding: Sequence[float], top_k: int) -> list[ScoredChunk]:
        return await asyncio.to_thread(self._search, embedding, top_k)

    def _search(self, embedding: Sequence[float], top_k: int) -> list[ScoredChunk]:
        query_embeddings = cast(Embeddings, [list(embedding)])
        result = cast(
            dict[str, Any],
            self._collection.query(
                query_embeddings=query_embeddings,
                n_results=top_k,
                include=[IncludeEnum.metadatas, IncludeEnum.distances],
            ),
        )
        ids = cast(list[list[str]], result["ids"])[0]
        metadatas = cast(list[list[dict[str, Any]]], result["metadatas"])[0]
        distances = cast(list[list[float]], result["distances"])[0]
        return [
            ScoredChunk(
                chunk=_chunk_from_metadata(chunk_id, metadata),
                score=1.0 / (1.0 + distance),
                ranks={"dense": rank},
            )
            for rank, (chunk_id, metadata, distance) in enumerate(
                zip(ids, metadatas, distances, strict=True),
                start=1,
            )
        ]

    async def delete(self, document_version_id: str) -> None:
        await asyncio.to_thread(
            self._collection.delete,
            where={"document_version_id": document_version_id},
        )


def _metadata(chunk: Chunk) -> dict[str, str | int | float | bool]:
    metadata: dict[str, str | int | float | bool] = {
        "document_version_id": chunk.document_version_id,
        "text": chunk.text,
        "ordinal": chunk.ordinal,
    }
    for key, value in chunk.metadata.items():
        if isinstance(value, (str, int, float, bool)):
            metadata[key] = value
    return metadata


def _chunk_from_metadata(chunk_id: str, metadata: dict[str, Any]) -> Chunk:
    reserved = {"document_version_id", "text", "ordinal"}
    return Chunk(
        id=chunk_id,
        document_version_id=str(metadata["document_version_id"]),
        text=str(metadata["text"]),
        retrieval_text=str(metadata["text"]),
        ordinal=int(metadata["ordinal"]),
        metadata={key: value for key, value in metadata.items() if key not in reserved},
    )
