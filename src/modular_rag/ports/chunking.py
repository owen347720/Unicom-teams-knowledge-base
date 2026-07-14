"""Document chunking port."""

from typing import Protocol, runtime_checkable

from modular_rag.domain.chunks import Chunk
from modular_rag.domain.parsing import ParsedDocument


@runtime_checkable
class Chunker(Protocol):
    async def split(self, document: ParsedDocument) -> list[Chunk]: ...
