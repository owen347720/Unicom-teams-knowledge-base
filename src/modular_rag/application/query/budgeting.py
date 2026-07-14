"""Deterministic context selection under an approximate token budget."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from modular_rag.domain.chunks import ScoredChunk


def _is_cjk(character: str) -> bool:
    codepoint = ord(character)
    return (
        0x3400 <= codepoint <= 0x4DBF
        or 0x4E00 <= codepoint <= 0x9FFF
        or 0xF900 <= codepoint <= 0xFAFF
    )


def estimate_tokens(text: str) -> int:
    """Estimate mixed-language tokens without requiring a model tokenizer."""

    cjk_count = sum(_is_cjk(character) for character in text)
    other_count = sum(not _is_cjk(character) for character in text)
    return cjk_count + math.ceil(other_count / 4)


@dataclass(frozen=True, slots=True)
class BudgetedContext:
    chunks: tuple[ScoredChunk, ...]
    used_tokens: int
    max_tokens: int


class ContextBudgeter:
    def __init__(self, *, max_tokens: int) -> None:
        if max_tokens < 1:
            raise ValueError("max_tokens must be at least 1")
        self._max_tokens = max_tokens

    def fit(self, chunks: Sequence[ScoredChunk]) -> BudgetedContext:
        selected: list[ScoredChunk] = []
        seen: set[str] = set()
        used_tokens = 0
        for item in chunks:
            if item.chunk.id in seen:
                continue
            seen.add(item.chunk.id)
            token_count = estimate_tokens(item.chunk.retrieval_text)
            if used_tokens + token_count > self._max_tokens:
                continue
            selected.append(item)
            used_tokens += token_count
        return BudgetedContext(tuple(selected), used_tokens, self._max_tokens)
