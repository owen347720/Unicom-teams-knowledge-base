"""Document parser port."""

from pathlib import Path
from typing import Protocol, runtime_checkable

from modular_rag.domain.parsing import ParsedDocument


@runtime_checkable
class DocumentParser(Protocol):
    async def parse(self, source: Path) -> ParsedDocument: ...
