"""Configuración central. Todo secreto proviene de variables de entorno o de .env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    app_env: str = "development"
    db_host: str = "127.0.0.1"
    db_port: int = 5544
    db_name: str = "horizonte"
    db_owner_user: str = "horizonte_owner"
    db_owner_password: str
    db_app_user: str = "horizonte_app"
    db_app_password: str
    jwt_secret: str
    demo_password: str = ""
    cors_origins: str = "http://localhost:3100"
    cookie_secure: bool = False
    token_minutes: int = 480
    max_upload_mb: int = 20
    artifacts_dir: str = "machine_learning/artifacts"
    synthetic_seed: int = 20261220

    def url(self, owner: bool = False) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.db_owner_user if owner else self.db_app_user,
            password=self.db_owner_password if owner else self.db_app_password,
            host=self.db_host, port=self.db_port, database=self.db_name,
        )

    @property
    def artifacts_path(self) -> Path:
        p = Path(self.artifacts_dir)
        return p if p.is_absolute() else ROOT / p


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if len(s.jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET debe tener al menos 32 caracteres; ejecute scripts/horizonte.ps1 entorno")
    return s
