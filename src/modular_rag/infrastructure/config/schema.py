"""Validated application settings."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator


class LLMSettings(BaseModel):
    """Configuration for the answer generation model."""

    model_config = ConfigDict(frozen=True)

    provider: str
    base_url: str
    api_key: SecretStr
    model: str
    timeout_seconds: float = 60.0
    max_retries: int = 2


class ModelsSettings(BaseModel):
    """Model provider settings."""

    model_config = ConfigDict(frozen=True)

    llm: LLMSettings
    embedding: LLMSettings | None = None


class StorageSettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    data_dir: Path = Path("data")


class ChunkingSettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    chunk_size: int = 1000
    chunk_overlap: int = 150
    min_chunk_size: int = 120


class RetrievalSettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    top_k: int = 8
    rrf_k: int = 60
    context_max_tokens: int = 6000


class ObservabilitySettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    trace_path: Path = Path("data/traces/events.jsonl")


class McpSettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    allow_write_tools: bool = False


class EvaluationSettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    provider: str = "custom"
    thresholds: dict[str, float] = Field(default_factory=dict)

    @field_validator("thresholds")
    @classmethod
    def validate_thresholds(cls, value: dict[str, float]) -> dict[str, float]:
        if any(score < 0 or score > 1 for score in value.values()):
            raise ValueError("evaluation thresholds must be between 0 and 1")
        return value


class AppSettings(BaseModel):
    """Root configuration object."""

    model_config = ConfigDict(frozen=True)

    models: ModelsSettings
    storage: StorageSettings = Field(default_factory=StorageSettings)
    chunking: ChunkingSettings = Field(default_factory=ChunkingSettings)
    retrieval: RetrievalSettings = Field(default_factory=RetrievalSettings)
    observability: ObservabilitySettings = Field(default_factory=ObservabilitySettings)
    mcp: McpSettings = Field(default_factory=McpSettings)
    evaluation: EvaluationSettings = Field(default_factory=EvaluationSettings)
