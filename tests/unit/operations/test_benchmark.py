from modular_rag.application.operations.benchmark import run_benchmark


def test_rrf_benchmark_returns_machine_readable_baseline() -> None:
    result = run_benchmark(iterations=3, candidate_count=10)

    assert result.name == "rrf_fusion"
    assert result.iterations == 3
    assert result.candidate_count == 10
    assert result.elapsed_seconds > 0
    assert result.operations_per_second > 0
