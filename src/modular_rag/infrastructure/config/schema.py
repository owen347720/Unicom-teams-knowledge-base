"""Validated application settings."""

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
    evaluation: EvaluationSettings = Field(default_factory=EvaluationSettings)
