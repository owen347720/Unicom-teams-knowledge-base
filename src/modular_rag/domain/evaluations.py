"""Evaluation data and report models."""

from dataclasses import dataclass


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
