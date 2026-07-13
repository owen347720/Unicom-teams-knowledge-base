"""Structured trace sink port."""

from typing import Protocol, runtime_checkable

from modular_rag.domain.traces import TraceEvent


@runtime_checkable
class TraceWriter(Protocol):
    async def write(self, event: TraceEvent) -> None: ...
