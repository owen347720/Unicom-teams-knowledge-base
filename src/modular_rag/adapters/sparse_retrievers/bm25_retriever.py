"""Persistent, dependency-free BM25 sparse retriever."""

import asyncio
import json
import math
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

from modular_rag.domain.chunks import Chunk, ScoredChunk
from modular_rag.domain.errors import DomainError

_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for match in _TOKEN_PATTERN.findall(text.lower()):
        if "\u4e00" <= match[0] <= "\u9fff":
            tokens.extend(
                match if len(match) == 1 else (match[i : i + 2] for i in range(len(match) - 1))
            )
        else:
            tokens.append(match)
    return tokens


class BM25Retriever:
    def __init__(self, snapshot_path: Path, *, k1: float = 1.5, b: float = 0.75) -> None:
        self._path = snapshot_path
        self._k1 = k1
        self._b = b
        self._chunks: list[Chunk] = []
        self._tokens: list[list[str]] = []
        if snapshot_path.exists():
            self._load()

    async def rebuild(self, chunks: list[Chunk]) -> None:
        await asyncio.to_thread(self._rebuild, chunks)

    def _rebuild(self, chunks: list[Chunk]) -> None:
        self._chunks = list(chunks)
        self._tokens = [tokenize(chunk.retrieval_text) for chunk in chunks]
        self._save()

    async def search(self, query: str, top_k: int) -> list[ScoredChunk]:
        return await asyncio.to_thread(self._search, query, top_k)

    def _search(self, query: str, top_k: int) -> list[ScoredChunk]:
        if not self._chunks:
            return []
        query_tokens = tokenize(query)
        document_frequency = Counter(token for tokens in self._tokens for token in set(tokens))
        average_length = sum(map(len, self._tokens)) / len(self._tokens)
        scored: list[tuple[Chunk, float]] = []
        for chunk, tokens in zip(self._chunks, self._tokens, strict=True):
            frequencies = Counter(tokens)
            score = 0.0
            for token in query_tokens:
                frequency = frequencies[token]
                if frequency == 0:
                    continue
                df = document_frequency[token]
                idf = math.log(1 + (len(self._chunks) - df + 0.5) / (df + 0.5))
                denominator = frequency + self._k1 * (
                    1 - self._b + self._b * len(tokens) / average_length
                )
                score += idf * frequency * (self._k1 + 1) / denominator
            if score > 0:
                scored.append((chunk, score))
        scored.sort(key=lambda item: (-item[1], item[0].id))
        return [
            ScoredChunk(chunk=chunk, score=score, ranks={"sparse": rank})
            for rank, (chunk, score) in enumerate(scored[:top_k], start=1)
        ]

    async def delete(self, document_version_id: str) -> None:
        remaining = [
            chunk for chunk in self._chunks if chunk.document_version_id != document_version_id
        ]
        await self.rebuild(remaining)

    def _save(self) -> None:
        payload = {
            "schema_version": 1,
            "chunks": [_serialize_chunk(chunk) for chunk in self._chunks],
        }
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        envelope = {"checksum": sha256(encoded.encode()).hexdigest(), "payload": payload}
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._path.with_suffix(self._path.suffix + ".tmp")
        temporary.write_text(json.dumps(envelope, ensure_ascii=False), encoding="utf-8")
        temporary.replace(self._path)

    def _load(self) -> None:
        try:
            envelope = cast(dict[str, Any], json.loads(self._path.read_text(encoding="utf-8")))
            payload = cast(dict[str, Any], envelope["payload"])
            encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
            if envelope["checksum"] != sha256(encoded.encode()).hexdigest():
                raise ValueError("checksum mismatch")
            if payload["schema_version"] != 1:
                raise ValueError("unsupported schema")
            self._chunks = [_deserialize_chunk(item) for item in payload["chunks"]]
            self._tokens = [tokenize(chunk.retrieval_text) for chunk in self._chunks]
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            raise DomainError(
                code="BM25_SNAPSHOT_CORRUPTED",
                safe_message="BM25 索引快照损坏，请执行重建",  # noqa: RUF001
                details={"snapshot": self._path.name},
            ) from error


def _serialize_chunk(chunk: Chunk) -> dict[str, object]:
    return {
        "id": chunk.id,
        "document_version_id": chunk.document_version_id,
        "text": chunk.text,
        "retrieval_text": chunk.retrieval_text,
        "ordinal": chunk.ordinal,
        "metadata": dict(chunk.metadata),
    }


def _deserialize_chunk(value: object) -> Chunk:
    item = cast(dict[str, Any], value)
    return Chunk(
        id=str(item["id"]),
        document_version_id=str(item["document_version_id"]),
        text=str(item["text"]),
        retrieval_text=str(item["retrieval_text"]),
        ordinal=int(item["ordinal"]),
        metadata=cast(dict[str, object], item["metadata"]),
    )
