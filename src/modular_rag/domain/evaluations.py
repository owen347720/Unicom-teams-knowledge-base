"""Evaluation data and report models."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class EvaluationSample:
    question: str
    relevant_chunk_ids: frozenset[str]
    reference_answer: str | None = None


@dataclass(frozen=True, slots=True)
class EvaluationDataset:
    name: str
    samples: tuple[EvaluationSample, ...]


@dataclass(frozen=True, slots=True)
class MetricResult:
    name: str
    value: float


@dataclass(frozen=True, slots=True)
class EvaluationReport:
    run_id: str
    dataset_fingerprint: str
    settings_fingerprint: str
    metrics: tuple[MetricResult, ...]
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))
