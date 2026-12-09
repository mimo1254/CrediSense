from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", protected_namespaces=()
    )

    app_env: str = "development"
    log_level: str = "INFO"

    # LLM optionnel : sans clé, les agents basculeront sur un repli déterministe.
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"

    # Auth Supabase (rempli en Phase 6).
    supabase_jwt_secret: str | None = None
    supabase_url: str | None = None

    cors_allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
