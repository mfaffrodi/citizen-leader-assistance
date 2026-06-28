"""Image loading helpers shared by OCR pipelines."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps


def load_oriented_image(path: Path) -> Image.Image:
    with Image.open(path) as img:
        return ImageOps.exif_transpose(img).convert("RGB")


def load_oriented_image_from_bytes(content: bytes) -> Image.Image:
    with Image.open(BytesIO(content)) as img:
        return ImageOps.exif_transpose(img).convert("RGB")


def normalize_image_bytes(content: bytes, ext: str) -> bytes:
    ext = (ext or ".jpg").lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        return content
    with Image.open(BytesIO(content)) as img:
        img = ImageOps.exif_transpose(img)
        buf = BytesIO()
        if ext in {".jpg", ".jpeg", ".webp"}:
            if img.mode in {"RGBA", "P"}:
                img = img.convert("RGB")
            img.save(buf, format="JPEG", quality=92)
        else:
            img.save(buf, format="PNG")
        return buf.getvalue()
