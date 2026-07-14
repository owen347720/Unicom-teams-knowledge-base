"""OpenAI-compatible embeddings adapter."""

from collections.abc import Sequence
from typing import Any, cast

import httpx

from modular_rag.adapters.models.request import post_with_retry
from modular_rag.domain.errors import DomainError


class OpenAICompatibleEmbedding:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        batch_size: int = 32,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
        retry_delay_seconds: float = 0.25,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/embeddings"
        self._model = model
        self._batch_size = batch_size
        self._max_retries = max_retries
        self._retry_delay_seconds = retry_delay_seconds
        self._dimensions: int | None = None
        self._client = client or httpx.AsyncClient(
            timeout=timeout_seconds,
            headers={"Authorization": f"Bearer {api_key}"},
            trust_env=False,
        )

    async def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        embeddings: list[list[float]] = []
        for start in range(0, len(texts), self._batch_size):
            embeddings.extend(await self._embed_batch(texts[start : start + self._batch_size]))
        return embeddings

    async def embed_query(self, text: str) -> list[float]:
        return (await self._embed_batch([text]))[0]

    async def _embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        try:
            response = await post_with_retry(
                self._client,
                self._url,
                payload={"model": self._model, "input": list(texts)},
                max_retries=self._max_retries,
                retry_delay_seconds=self._retry_delay_seconds,
            )
            payload = cast(dict[str, Any], response.json())
            items = sorted(
                cast(list[dict[str, Any]], payload["data"]),
                key=lambda item: int(item["index"]),
            )
            embeddings = [list(map(float, item["embedding"])) for item in items]
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
            raise DomainError(
                code="EMBEDDING_REQUEST_FAILED",
                safe_message="向量模型调用失败",
                details={"model": self._model},
            ) from error

        for embedding in embeddings:
            if self._dimensions is None:
                self._dimensions = len(embedding)
            elif len(embedding) != self._dimensions:
                raise DomainError(
                    code="EMBEDDING_DIMENSION_MISMATCH",
                    safe_message="向量维度与当前索引不一致",
                    details={"expected": self._dimensions, "actual": len(embedding)},
                )
        return embeddings

    async def aclose(self) -> None:
        await self._client.aclose()
