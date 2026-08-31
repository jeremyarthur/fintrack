"""Configuracion de FinTrack (variables de entorno)."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FinTrack API"
    database_url: str = "sqlite:///./fintrack.db"
    secret_key: str = "dev-secret-change-me"
    token_expire_minutes: int = 60 * 24
    admin_user: str = "admin"
    admin_password: str = "admin123"
    cors_origins: str = "http://localhost:5173,http://localhost:5174,http://localhost:5175"
    db_schema: str = "fintrack"

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_db_url(cls, value: str) -> str:
        if value.startswith(("postgres://", "postgresql://")):
            prefix = "postgresql+psycopg://"
            return value.replace("postgres://", prefix, 1).replace("postgresql://", prefix, 1)
        return value

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()