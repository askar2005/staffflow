from functools import lru_cache
from urllib.parse import quote

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "StaffFlow API"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = Field(..., description="SQLAlchemy database connection URL")
    SECRET_KEY: str = Field(..., min_length=16, description="JWT signing secret")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    FRONTEND_URL: str = "http://localhost:5173"

    # Phase 5: Intelligent Notification & Reminder System
    COLLEGE_TIMEZONE: str = "Asia/Kolkata"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    ENABLE_EMBEDDED_SCHEDULER: bool = True
    SCHEDULER_POLL_INTERVAL_SECONDS: int = 20
    REMINDER_LEAD_MINUTES: int = 5
    REMINDER_LATE_GRACE_MINUTES: int = 2
    NOTIFICATION_RETENTION_DAYS: int = 90

    # Optional external delivery channels (explicitly configured only)
    VAPID_PUBLIC_KEY: str | None = None
    VAPID_PRIVATE_KEY: str | None = None
    VAPID_CLAIMS_EMAIL: str | None = None
    FCM_SERVER_KEY: str | None = None
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_USE_TLS: bool = True

    @property
    def normalized_database_url(self) -> str:
        """
        Normalize DATABASE_URL for SQLAlchemy + psycopg3 and escape unescaped '@' in passwords.
        Render PostgreSQL provides postgres:// or postgresql:// URLs; map them to postgresql+psycopg://.
        """
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://") :]

        if "://" not in url or "@" not in url:
            return url
        scheme, rest = url.split("://", 1)
        if "/" in rest:
            authority, path = rest.split("/", 1)
            path_part = f"/{path}"
        else:
            authority, path_part = rest, ""
        if authority.count("@") <= 1:
            return url
        creds, host = authority.rsplit("@", 1)
        if ":" in creds:
            user, password = creds.split(":", 1)
            safe_password = quote(password, safe="")
            return f"{scheme}://{user}:{safe_password}@{host}{path_part}"
        return url

    @property
    def cors_origins(self) -> list[str]:
        origins = [
            origin.strip().rstrip("/")
            for origin in self.FRONTEND_URL.split(",")
            if origin.strip()
        ]
        default_origins = (
            "https://staffflow-blond.vercel.app",
            "https://staffflow-git-main-askar2005s-projects.vercel.app",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        )
        for origin in default_origins:
            if origin not in origins:
                origins.append(origin)
        return origins


@lru_cache
def get_settings() -> Settings:
    return Settings()
