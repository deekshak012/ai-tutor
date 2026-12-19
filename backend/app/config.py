from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://ai_tutor:ai_tutor@localhost:5432/ai_tutor"
    environment: str = "local"
    # Read from ANTHROPIC_API_KEY. If unset, the Anthropic SDK looks for credentials itself.
    anthropic_api_key: str | None = None
    # Langfuse tracing. Tracing is off unless both keys are set.
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_base_url: str | None = None  # unset means Langfuse Cloud


@lru_cache
def get_settings() -> Settings:
    return Settings()
