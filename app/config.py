from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", protected_namespaces=()
    )

    app_env: str = "development"
    log_level: str = "INFO"

    # LLM local optionnel (Ollama) : sans modèle configuré, repli déterministe.
    ollama_model: str | None = None
    ollama_base_url: str = "http://localhost:11434"
    ollama_timeout_seconds: float = 60.0

    database_url: str = "sqlite:///data/credisense.db"

    # Auth Supabase. Sans secret, les endpoints protégés répondent 503.
    supabase_jwt_secret: str | None = None
    supabase_url: str | None = None
    supabase_service_role_key: str | None = None  # script manage_users seulement

    identifier_secret: str | None = None  # clé HMAC des identifiants partagés

    public_app_url: str = "http://localhost:3000"  # liens des QR codes

    # E-mails : sans SMTP_HOST, ils sont enregistrés et marqués « simulés ».
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "CrediSense <no-reply@credisense.test>"
    notify_allowlist: str = ""  # vide = aucune restriction

    rate_limit_per_minute: int = 30  # écritures par utilisateur

    cors_allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"


@lru_cache
def get_settings() -> Settings:
    return Settings()
