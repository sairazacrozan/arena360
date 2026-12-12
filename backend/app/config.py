from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent.parent


def normalize_psycopg_url(url: str) -> str:
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:///./arena360_local.db"
    database_url_unpooled: str | None = None
    dev_database_url: str | None = None
    dev_database_url_unpooled: str | None = None
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    environment: str = "development"
    enable_demo_mutations: bool = True
    gateflow_stale_telemetry_mins: int = 15
    gateflow_allocation_ttl_mins: int = 5

    @property
    def effective_database_url(self) -> str:
        if self.environment.lower() == "development" and self.dev_database_url:
            return normalize_psycopg_url(self.dev_database_url)
        return normalize_psycopg_url(self.database_url)

    @property
    def effective_migration_url(self) -> str:
        if self.environment.lower() == "development" and self.dev_database_url_unpooled:
            return normalize_psycopg_url(self.dev_database_url_unpooled)
        raw = self.database_url_unpooled or self.database_url
        return normalize_psycopg_url(raw)

    def get_target_urls(self, target: str) -> tuple[str, str]:
        if target == "development":
            if not self.dev_database_url or not self.dev_database_url_unpooled:
                raise ValueError("DEV_DATABASE_URL and DEV_DATABASE_URL_UNPOOLED must be configured.")
            if self.dev_database_url == self.database_url or self.dev_database_url_unpooled == self.database_url_unpooled:
                raise ValueError("Development URLs must be distinct from production URLs.")
            return (
                normalize_psycopg_url(self.dev_database_url),
                normalize_psycopg_url(self.dev_database_url_unpooled),
            )
        if target == "production":
            return (
                normalize_psycopg_url(self.database_url),
                normalize_psycopg_url(self.database_url_unpooled or self.database_url),
            )
        raise ValueError(f"Unsupported database target: {target}")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
