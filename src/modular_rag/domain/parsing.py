"""Normalized parser output models."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class ParsedImage:
    id: str
    content: bytes
    media_type: str
    page: int | None = None
    anchor: str = ""


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    id: str
    title: str
    source_uri: str
    markdown: str
    images: tuple[ParsedImage, ...] = ()
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))
