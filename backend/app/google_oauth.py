"""Google OAuth credential resolution (env > DB > YAML defaults)."""

from __future__ import annotations

import os

from app.config import get_settings

DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
LOGIN_SCOPE = "openid email profile"


def resolve_oauth_config(db_oauth: dict | None = None) -> dict[str, str]:
    settings = get_settings()
    yaml_oauth = settings.google_oauth
    db = db_oauth or {}
    return {
        "client_id": os.getenv("GOOGLE_CLIENT_ID") or db.get("client_id") or yaml_oauth.client_id,
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET") or db.get("client_secret") or yaml_oauth.client_secret,
        "api_key": os.getenv("GOOGLE_API_KEY") or db.get("api_key") or yaml_oauth.api_key,
        "redirect_uri": os.getenv("GOOGLE_REDIRECT_URI") or db.get("redirect_uri") or yaml_oauth.redirect_uri,
        "drive_redirect_uri": (
            os.getenv("GOOGLE_DRIVE_REDIRECT_URI")
            or db.get("drive_redirect_uri")
            or yaml_oauth.drive_redirect_uri
        ),
    }


def is_oauth_configured(db_oauth: dict | None = None) -> bool:
    cfg = resolve_oauth_config(db_oauth)
    return bool(cfg["client_id"] and cfg["client_secret"])


def is_drive_configured(db_oauth: dict | None = None) -> bool:
    cfg = resolve_oauth_config(db_oauth)
    return bool(cfg["client_id"] and cfg["client_secret"])
