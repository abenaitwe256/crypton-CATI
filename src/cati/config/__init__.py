"""Application configuration and feature flags."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_debug: bool = False
    log_level: str = "INFO"

    api_host: str = "127.0.0.1"
    api_port: int = 8000

    database_url: str = "postgresql+psycopg://cati:cati@localhost:5432/cati"
    redis_url: str = "redis://localhost:6379/0"

    secret_key: str = "change-me-in-production"  # noqa: S105 — placeholder default, replaced in production
    encryption_key: str = "change-me-in-production"

    live_trading_enabled: bool = False

    exchange_api_key_id: str = ""
    exchange_api_key_secret: str = ""

    ai_provider: str = "local-stub"
    ai_model_endpoint: str = ""
    ai_api_key: str = ""

    notification_provider: str = "log"
    email_smtp_host: str = ""
    email_smtp_port: int = 587

    persistence_backend: str = "inmemory"


settings = Settings()
