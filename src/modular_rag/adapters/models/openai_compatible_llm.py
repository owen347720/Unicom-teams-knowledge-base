"""OpenAI-compatible chat-completions adapter."""

from typing import Any, cast

import httpx

from modular_rag.adapters.models.request import post_with_retry
from modular_rag.domain.errors import DomainError
from modular_rag.domain.models import GenerationRequest, GenerationResult


class OpenAICompatibleLLM:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
        retry_delay_seconds: float = 0.25,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._model = model
        self._max_retries = max_retries
        self._retry_delay_seconds = retry_delay_seconds
        self._client = client or httpx.AsyncClient(
            timeout=timeout_seconds,
            headers={"Authorization": f"Bearer {api_key}"},
            trust_env=False,
        )

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})
        try:
            response = await post_with_retry(
                self._client,
                self._url,
                payload={
                    "model": self._model,
                    "messages": messages,
                    "temperature": request.temperature,
                },
                max_retries=self._max_retries,
                retry_delay_seconds=self._retry_delay_seconds,
            )
            payload = cast(dict[str, Any], response.json())
            choice = cast(dict[str, Any], payload["choices"][0])
            message = cast(dict[str, Any], choice["message"])
            usage = cast(dict[str, Any], payload.get("usage", {}))
            return GenerationResult(
                text=str(message["content"]),
                model=str(payload.get("model", self._model)),
                input_tokens=_optional_int(usage.get("prompt_tokens")),
                output_tokens=_optional_int(usage.get("completion_tokens")),
            )
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as error:
            raise DomainError(
                code="MODEL_REQUEST_FAILED",
                safe_message="生成模型调用失败",
                details={"model": self._model},
            ) from error

    async def aclose(self) -> None:
        await self._client.aclose()


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, float, str)):
        return int(value)
    raise TypeError("token usage must be numeric")
