"""Validated application settings."""

from pydantic import BaseModel, ConfigDict, SecretStr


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


class AppSettings(BaseModel):
    """Root configuration object."""

    model_config = ConfigDict(frozen=True)

    models: ModelsSettings
