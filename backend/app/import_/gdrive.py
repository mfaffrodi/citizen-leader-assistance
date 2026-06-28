"""Google Drive API integration using user OAuth tokens."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.google_oauth import resolve_oauth_config
from app.models import User

IMAGE_MIMES = {
    "image/jpeg",
    "image/png",
    "image/jpg",
    "image/webp",
    "application/pdf",
}
FOLDER_MIME = "application/vnd.google-apps.folder"


def extract_folder_id(url: str) -> str:
    """Extract Google Drive folder ID from URL or raw ID."""
    url = url.strip()
    if re.match(r"^[a-zA-Z0-9_-]{20,}$", url):
        return url
    parsed = urlparse(url)
    if "folders" in parsed.path:
        return parsed.path.split("/folders/")[-1].split("/")[0]
    qs = parse_qs(parsed.query)
    if "id" in qs:
        return qs["id"][0]
    raise ValueError("Tidak dapat mengekstrak folder ID dari URL")


async def get_drive_access_token(user: User, db: AsyncSession, db_oauth: dict | None = None) -> str:
    if not user.google_drive_refresh_token:
        raise HTTPException(status_code=400, detail="Google Drive belum dihubungkan")

    now = datetime.now(timezone.utc)
    if (
        user.google_drive_access_token
        and user.google_drive_token_expiry
        and user.google_drive_token_expiry > now + timedelta(minutes=2)
    ):
        return user.google_drive_access_token

    cfg = resolve_oauth_config(db_oauth)
    if not cfg["client_id"] or not cfg["client_secret"]:
        raise HTTPException(status_code=400, detail="Google OAuth belum dikonfigurasi di server")

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
                "refresh_token": user.google_drive_refresh_token,
                "grant_type": "refresh_token",
            },
        )
        if resp.status_code != 200:
            raise HTTPException(status_code=400, detail="Token Google Drive kedaluwarsa. Hubungkan ulang.")
        tokens = resp.json()

    user.google_drive_access_token = tokens["access_token"]
    user.google_drive_token_expiry = now + timedelta(seconds=tokens.get("expires_in", 3600))
    await db.commit()
    return user.google_drive_access_token


async def get_file_metadata(file_id: str, access_token: str) -> dict:
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(
            f"https://www.googleapis.com/drive/v3/files/{file_id}",
            params={"fields": "id, name, mimeType"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        return resp.json()


async def list_folders(parent_id: str, access_token: str) -> list[dict]:
    folders: list[dict] = []
    page_token: str | None = None
    parent = parent_id or "root"

    async with httpx.AsyncClient(timeout=60) as client:
        while True:
            params: dict = {
                "q": (
                    f"'{parent}' in parents and mimeType = '{FOLDER_MIME}' "
                    "and trashed = false"
                ),
                "fields": "nextPageToken, files(id, name)",
                "pageSize": 100,
                "orderBy": "name",
            }
            if page_token:
                params["pageToken"] = page_token
            resp = await client.get(
                "https://www.googleapis.com/drive/v3/files",
                params=params,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            data = resp.json()
            for item in data.get("files", []):
                folders.append({"id": item["id"], "name": item.get("name", item["id"])})
            page_token = data.get("nextPageToken")
            if not page_token:
                break
    return folders


async def list_folder_images(folder_id: str, access_token: str) -> list[dict]:
    images: list[dict] = []
    page_token: str | None = None

    async with httpx.AsyncClient(timeout=60) as client:
        while True:
            params: dict = {
                "q": f"'{folder_id}' in parents and trashed = false",
                "fields": "nextPageToken, files(id, name, mimeType)",
                "pageSize": 100,
            }
            if page_token:
                params["pageToken"] = page_token
            resp = await client.get(
                "https://www.googleapis.com/drive/v3/files",
                params=params,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            resp.raise_for_status()
            data = resp.json()
            for item in data.get("files", []):
                mime = item.get("mimeType", "")
                if mime in IMAGE_MIMES or mime.startswith("image/"):
                    images.append({"id": item["id"], "name": item.get("name", item["id"]), "mimeType": mime})
            page_token = data.get("nextPageToken")
            if not page_token:
                break
    return images


async def download_file(file_id: str, dest: Path, access_token: str) -> Path:
    async with httpx.AsyncClient(timeout=120, follow_redirects=True) as client:
        resp = await client.get(
            f"https://www.googleapis.com/drive/v3/files/{file_id}",
            params={"alt": "media"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    return dest
