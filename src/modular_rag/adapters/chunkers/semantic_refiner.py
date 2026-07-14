"""Deterministic boundary refinement for small split fragments."""


class SemanticRefiner:
    def __init__(self, *, min_chunk_size: int, max_chunk_size: int) -> None:
        self._min_chunk_size = min_chunk_size
        self._max_chunk_size = max_chunk_size

    def refine(self, parts: list[str]) -> list[str]:
        if len(parts) < 2:
            return parts
        refined: list[str] = []
        for part in parts:
            if (
                refined
                and len(part) < self._min_chunk_size
                and len(refined[-1]) + 1 + len(part) <= self._max_chunk_size
            ):
                refined[-1] = f"{refined[-1]}\n{part}"
            else:
                refined.append(part)
        return refined
