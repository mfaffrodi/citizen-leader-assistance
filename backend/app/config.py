"""Application configuration loaded from YAML + environment."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "admin.yaml"


class SuperAdminConfig(BaseModel):
    username: str = "admin"
    password: str = "GantiSaatSetup!"


class GoogleOAuthConfig(BaseModel):
    client_id: str = ""
    client_secret: str = ""
    api_key: str = ""
    redirect_uri: str = "https://wargakita.ndstudio.id/api/auth/google/callback"
    drive_redirect_uri: str = "https://wargakita.ndstudio.id/api/import/gdrive/callback"


class AppConfig(BaseModel):
    domain: str = "wargakita.ndstudio.id"
    secret_key: str = "change-me"
    api_port: int = 8788


class ComposioConfig(BaseModel):
    bin: str = "/home/ubuntu/.composio/composio"


class Settings(BaseModel):
    super_admin: SuperAdminConfig = SuperAdminConfig()
    google_oauth: GoogleOAuthConfig = GoogleOAuthConfig()
    app: AppConfig = AppConfig()
    composio: ComposioConfig = ComposioConfig()
    database_url: str = "postgresql+asyncpg://wargakita:wargakita@127.0.0.1:5432/wargakita"

    @classmethod
    def load(cls) -> "Settings":
        data: dict = {}
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH) as f:
                data = yaml.safe_load(f) or {}
        db_url = os.getenv("DATABASE_URL", data.get("database_url"))
        settings = cls(**{k: v for k, v in data.items() if k != "database_url"})
        if db_url:
            settings.database_url = db_url
        return settings


@lru_cache
def get_settings() -> Settings:
    return Settings.load()
