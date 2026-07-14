"""Golden JSONL dataset loading and deterministic fingerprints."""

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

from modular_rag.domain.evaluations import EvaluationDataset, EvaluationSample


@dataclass(frozen=True, slots=True)
class GoldenDataset:
    name: str
    samples: tuple[EvaluationSample, ...]

    @classmethod
    def from_jsonl(cls, path: Path, *, name: str | None = None) -> "GoldenDataset":
        samples: list[EvaluationSample] = []
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                row = cast(dict[str, Any], json.loads(line))
                relevant = frozenset(str(item) for item in row["relevant_chunk_ids"])
                question = str(row["question"]).strip()
                if not question or not relevant:
                    raise ValueError("question and relevant_chunk_ids are required")
                reference = row.get("reference_answer")
                samples.append(
                    EvaluationSample(
                        question=question,
                        relevant_chunk_ids=relevant,
                        reference_answer=str(reference) if reference is not None else None,
                    )
                )
            except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
                raise ValueError(f"invalid golden dataset line {line_number}: {error}") from error
        if not samples:
            raise ValueError("golden dataset must contain at least one sample")
        return cls(name=name or path.stem, samples=tuple(samples))

    def to_domain(self) -> EvaluationDataset:
        return EvaluationDataset(name=self.name, samples=self.samples)


def dataset_fingerprint(dataset: EvaluationDataset) -> str:
    payload = [
        {
            "question": sample.question,
            "relevant_chunk_ids": sorted(sample.relevant_chunk_ids),
            "reference_answer": sample.reference_answer,
        }
        for sample in dataset.samples
    ]
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return sha256(encoded.encode("utf-8")).hexdigest()
