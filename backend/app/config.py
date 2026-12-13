from functools import lru_cache
from pathlib import Path
import secrets
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent.parent
_EPHEMERAL_FALLBACK_JWT_SECRET = secrets.token_urlsafe(48)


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
    enable_demo_mutations: bool = False
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7
    cookie_secure: bool = False
    demo_account_password: str = ""
    gateflow_stale_telemetry_mins: int = 15
    gateflow_allocation_ttl_mins: int = 5
    gateflow_sim_interval_seconds: int = 60
    enable_background_telemetry_sim: bool = True
    upstash_redis_rest_url: str | None = None
    upstash_redis_rest_token: str | None = None
    mongodb_uri: str | None = None
    mongodb_database: str = "arena360_events"
    redis_timeout_seconds: float = 3.0
    redis_venue_cache_ttl_seconds: int = 60
    redis_gateflow_cache_ttl_seconds: int = 20
    mongo_timeout_ms: int = 3000
    mongo_telemetry_retention_seconds: int = 86400
    ws_ticket_ttl_seconds: int = 30
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 20.0
    gemini_max_retries: int = 2
    buddy_max_history_messages: int = 16
    buddy_max_tool_rounds: int = 6
    buddy_rate_limit_requests: int = 20
    buddy_rate_limit_window_seconds: int = 60
    buddy_action_ttl_seconds: int = 300
    mongo_conversations_retention_seconds: int = 604800
    redis_concession_cache_ttl_seconds: int = 20
    ticket_issuance_rate_limit_requests: int = 10
    ticket_issuance_rate_limit_window_seconds: int = 300
    outbox_max_attempts: int = 3

    @property
    def effective_jwt_secret(self) -> str:
        if self.jwt_secret_key and len(self.jwt_secret_key.strip()) >= 16:
            return self.jwt_secret_key.strip()
        if self.environment.lower() == "production":
            raise ValueError("JWT_SECRET_KEY (>= 16 chars) must be set in production.")
        return _EPHEMERAL_FALLBACK_JWT_SECRET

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
