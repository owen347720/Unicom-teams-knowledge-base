#!/usr/bin/env python3
"""Print a machine-readable local performance baseline."""

import argparse
import json
from dataclasses import asdict

from modular_rag.application.operations.benchmark import run_benchmark


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--candidates", type=int, default=100)
    arguments = parser.parse_args()
    result = run_benchmark(
        iterations=arguments.iterations,
        candidate_count=arguments.candidates,
    )
    print(json.dumps(asdict(result), ensure_ascii=False))


if __name__ == "__main__":
    main()
