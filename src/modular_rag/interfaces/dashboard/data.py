"""View data contract that keeps Streamlit independent of persistence details."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class OverviewSnapshot:
    document_count: int = 0
    chunk_count: int = 0
    active_jobs: int = 0
    failed_jobs: int = 0
    p95_latency_ms: float = 0.0
    daily_queries: tuple[int, ...] = ()


class DashboardData(Protocol):
    def overview(self) -> OverviewSnapshot: ...

    def documents(self) -> Sequence[Mapping[str, object]]: ...

    def chunks(self, query: str) -> Sequence[Mapping[str, object]]: ...

    def ingestion_jobs(self) -> Sequence[Mapping[str, object]]: ...

    def traces(self, trace_id: str, stage: str) -> Sequence[Mapping[str, object]]: ...

    def evaluation_runs(self) -> Sequence[Mapping[str, object]]: ...

    def ingest(self, path: str, title: str | None) -> Mapping[str, object]: ...

    def rebuild_indexes(self) -> None: ...

    def run_evaluation(self, dataset_path: str) -> Mapping[str, object]: ...


class EmptyDashboardData:
    """Safe empty state used before the runtime composition root is connected."""

    def overview(self) -> OverviewSnapshot:
        return OverviewSnapshot()

    def documents(self) -> Sequence[Mapping[str, object]]:
        return ()

    def chunks(self, query: str) -> Sequence[Mapping[str, object]]:
        del query
        return ()

    def ingestion_jobs(self) -> Sequence[Mapping[str, object]]:
        return ()

    def traces(self, trace_id: str, stage: str) -> Sequence[Mapping[str, object]]:
        del trace_id, stage
        return ()

    def evaluation_runs(self) -> Sequence[Mapping[str, object]]:
        return ()

    def ingest(self, path: str, title: str | None) -> Mapping[str, object]:
        del path, title
        raise RuntimeError("dashboard services are not configured")

    def rebuild_indexes(self) -> None:
        raise RuntimeError("dashboard services are not configured")

    def run_evaluation(self, dataset_path: str) -> Mapping[str, object]:
        del dataset_path
        raise RuntimeError("dashboard services are not configured")
