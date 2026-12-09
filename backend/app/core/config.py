"""Application settings, read once from environment variables (and `.env` in local dev).

Every setting has a matching line in `.env.example`. Add new settings here AND there.
Never read `os.environ` anywhere else in the codebase - import `settings` instead.
Numbers that come from the SRS name the requirement they implement.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- app
    app_name: str = "Real Estate Growth OS"
    environment: Literal["local", "test", "staging", "production"] = "local"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    # --- infrastructure
    # The app connects as a NON-owner role so PostgreSQL row-level security applies to it.
    database_url: str = "postgresql+psycopg://growth_app:growth_app@localhost:5432/growth_os"
    # Migrations connect as the table owner. Empty = use database_url.
    migration_database_url: str | None = None
    # Role that migrations grant table access to (the role inside database_url).
    app_db_role: str | None = "growth_app"
    redis_url: str = "redis://localhost:6379/0"

    # --- auth (SRS API-SEC-003, SEC-AUTH-004, SEC-AUTH-006, FR-001)
    jwt_secret_key: SecretStr
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30  # "remember me" sessions
    session_max_hours: int = 12  # sessions without "remember me"
    session_idle_timeout_minutes: int = 30
    login_max_failed_attempts: int = 5
    login_lockout_minutes: int = 30
    refresh_cookie_name: str = "refresh_token"
    csrf_cookie_name: str = "csrf_token"

    # --- API protection (SRS API-SEC-006)
    rate_limit_per_minute: int = 100

    # --- seed data (local/staging only)
    seed_superadmin_email: str = "superadmin@example.com"
    seed_password: SecretStr = SecretStr("Growth@12345")

    @property
    def is_local(self) -> bool:
        return self.environment in ("local", "test")

    @property
    def migrations_url(self) -> str:
        return self.migration_database_url or self.database_url

    @model_validator(mode="after")
    def _check_production_safety(self) -> "Settings":
        if not self.is_local:
            if len(self.jwt_secret_key.get_secret_value()) < 32:
                raise ValueError("JWT_SECRET_KEY must be at least 32 characters outside local/test")
            if self.debug:
                raise ValueError("DEBUG must be false outside local/test")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment


settings = get_settings()
