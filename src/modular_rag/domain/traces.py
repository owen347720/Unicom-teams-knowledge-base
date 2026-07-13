"""Structured trace event models."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from types import MappingProxyType


class TraceStatus(StrEnum):
    OK = "ok"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class TraceEvent:
    timestamp: datetime
    trace_id: str
    span_id: str
    parent_span_id: str | None
    pipeline: str
    stage: str
    status: TraceStatus
    duration_ms: float
    attributes: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))
