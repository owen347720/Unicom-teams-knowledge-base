"""Shared bounded retry behavior for model HTTP requests."""

import asyncio
from collections.abc import Mapping

import httpx


async def post_with_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    payload: Mapping[str, object],
    max_retries: int,
    retry_delay_seconds: float,
) -> httpx.Response:
    for attempt in range(max_retries + 1):
        try:
            response = await client.post(url, json=payload)
            if response.status_code != 429 and response.status_code < 500:
                response.raise_for_status()
                return response
            if attempt == max_retries:
                response.raise_for_status()
        except httpx.RequestError:
            if attempt == max_retries:
                raise
        await asyncio.sleep(retry_delay_seconds * (2**attempt))
    raise AssertionError("retry loop exited without response")
