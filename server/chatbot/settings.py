from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openrouter_api_key_personal: SecretStr
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/docs"
    chat_model: str = "anthropic/claude-haiku-5.5"
    embedding_model: str = "openai/text-embedding-3-small"
    rerank_model: str = "cohere/rerank-5-fast"
    max_tokens: int = 2000
    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
