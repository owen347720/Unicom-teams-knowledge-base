"""Append-only JSON Lines trace sink."""

import asyncio
import json
from pathlib import Path

from modular_rag.domain.traces import TraceEvent
from modular_rag.infrastructure.logging.redaction import redact


class JsonlTraceWriter:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()

    async def write(self, event: TraceEvent) -> None:
        payload = {
            "timestamp": event.timestamp.isoformat(),
            "trace_id": event.trace_id,
            "span_id": event.span_id,
            "parent_span_id": event.parent_span_id,
            "pipeline": event.pipeline,
            "stage": event.stage,
            "status": event.status.value,
            "duration_ms": event.duration_ms,
            "attributes": redact(event.attributes),
        }
        line = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
        async with self._lock:
            await asyncio.to_thread(self._append, line)

    def _append(self, line: str) -> None:
        with self._path.open("a", encoding="utf-8") as stream:
            stream.write(line)
