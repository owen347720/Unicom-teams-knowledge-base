import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import pytest

from modular_rag.domain.traces import TraceEvent, TraceStatus
from modular_rag.infrastructure.logging.jsonl_trace import JsonlTraceWriter
from modular_rag.infrastructure.logging.setup import configure_logging


@pytest.mark.asyncio
async def test_jsonl_trace_writes_one_redacted_event_per_line(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    writer = JsonlTraceWriter(path)
    event = TraceEvent(
        timestamp=datetime(2026, 7, 13, tzinfo=UTC),
        trace_id="tr_1",
        span_id="sp_1",
        parent_span_id=None,
        pipeline="query",
        stage="generation",
        status=TraceStatus.OK,
        duration_ms=5.0,
        attributes={"api_key": "secret", "output_count": 1},
    )

    await writer.write(event)

    lines = path.read_text(encoding="utf-8").splitlines()
    payload = json.loads(lines[0])
    assert len(lines) == 1
    assert payload["trace_id"] == "tr_1"
    assert payload["attributes"]["api_key"] == "[REDACTED]"


def test_application_logging_uses_stderr_not_stdout(capsys) -> None:
    configure_logging(level=logging.INFO)

    logging.getLogger("modular_rag.test").info("hello")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "hello" in captured.err
