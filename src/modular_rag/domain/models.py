"""Model-provider request and response values."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    prompt: str
    system_prompt: str | None = None
    temperature: float = 0.0
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.prompt.strip():
            raise ValueError("prompt must not be blank")
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True, slots=True)
class GenerationResult:
    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class ImageInput:
    content: bytes
    media_type: str
    context: str = ""


@dataclass(frozen=True, slots=True)
class ImageDescription:
    summary: str
    visible_text: str = ""
    entities: tuple[str, ...] = ()
    relations: tuple[str, ...] = ()
    chart_insights: tuple[str, ...] = ()
    confidence_notes: str = ""
