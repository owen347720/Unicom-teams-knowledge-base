"""Create and finish structured application spans."""

from collections.abc import Mapping
from datetime import UTC, datetime
from time import monotonic

from modular_rag.domain.ids import new_id
from modular_rag.domain.traces import TraceEvent, TraceStatus
from modular_rag.ports.tracing import TraceWriter


class TraceService:
    def __init__(self, writer: TraceWriter) -> None:
        self._writer = writer

    async def record(
        self,
        *,
        trace_id: str,
        pipeline: str,
        stage: str,
        started_at: float,
        parent_span_id: str | None = None,
        status: TraceStatus = TraceStatus.OK,
        attributes: Mapping[str, object] | None = None,
    ) -> TraceEvent:
        event = TraceEvent(
            timestamp=datetime.now(UTC),
            trace_id=trace_id,
            span_id=new_id("sp"),
            parent_span_id=parent_span_id,
            pipeline=pipeline,
            stage=stage,
            status=status,
            duration_ms=(monotonic() - started_at) * 1000,
            attributes=attributes or {},
        )
        await self._writer.write(event)
        return event
