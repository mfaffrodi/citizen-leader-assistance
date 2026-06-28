"""OCR extraction using admin-defined template regions."""

from __future__ import annotations

import re
from copy import deepcopy
from datetime import date
from pathlib import Path

import pytesseract
from PIL import Image

from app.import_.ocr import HUBUNGAN_KEYWORDS, _clean_name, _extract_hubungan, find_nik_candidates, normalize_nik, preprocess_image
from app.import_.image_utils import load_oriented_image

NIK_RE = re.compile(r"\b(\d{16})\b")
DATE_RE = re.compile(r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b")
JK_RE = re.compile(r"\b([LP]|LAKI[- ]?LAKI|PEREMPUAN)\b", re.IGNORECASE)

HEADER_FIELDS = (
    "no_kk",
    "nama_kepala_keluarga",
    "alamat",
    "rt_rw",
    "kelurahan",
    "kecamatan",
    "kabupaten",
    "provinsi",
    "kode_pos",
)

MEMBER_COLUMNS = (
    "no",
    "nama",
    "nik",
    "jenis_kelamin",
    "tempat_lahir",
    "tanggal_lahir",
    "agama",
    "pendidikan",
    "pekerjaan",
    "status_perkawinan",
    "hubungan",
)

# Per geser ~3 baris (row_height ≈ 0.34/12)

# Panduan visual (seluruh blok tabel, bukan hanya area berisi teks)
# 3 kotak panduan selaraskan (identitas + 2 tabel), tidak saling tumpang tindih
ALIGN_GUIDE_REGIONS = {
    "header_block": {"x": 0.02, "y": 0.05, "w": 0.96, "h": 0.135},
    "members_table": {"x": 0.015, "y": 0.19, "w": 0.97, "h": 0.255},
    "hubungan_table": {"x": 0.015, "y": 0.445, "w": 0.97, "h": 0.525},
    "members": {"max_rows": 12, "start_y": 0.22, "row_height": 0.028},
}

DEFAULT_REGIONS = {
    "aspect_ratio": 1.3753,
    "no_kk": {"x": 0.28, "y": 0.058, "w": 0.48, "h": 0.042},
    "nama_kepala_keluarga": {"x": 0.268, "y": 0.105, "w": 0.38, "h": 0.025},
    "alamat": {"x": 0.12, "y": 0.117, "w": 0.50, "h": 0.025},
    "kelurahan": {"x": 0.70, "y": 0.110, "w": 0.25, "h": 0.025},
    "rt_rw": {"x": 0.24, "y": 0.135, "w": 0.18, "h": 0.025},
    "kecamatan": {"x": 0.50, "y": 0.122, "w": 0.22, "h": 0.025},
    "kabupaten": {"x": 0.72, "y": 0.140, "w": 0.22, "h": 0.025},
    "kode_pos": {"x": 0.24, "y": 0.150, "w": 0.14, "h": 0.025},
    "provinsi": {"x": 0.70, "y": 0.155, "w": 0.25, "h": 0.025},
    "members_table": {"x": 0.015, "y": 0.19, "w": 0.97, "h": 0.255},
    "hubungan_table": {"x": 0.015, "y": 0.445, "w": 0.97, "h": 0.525},
    "members": {
        "max_rows": 12,
        "start_y": 0.234,
        "row_height": 0.018,
        "hubungan_start_y": 0.498,
        "no": {"x": 0.04, "w": 0.03},
        "nama": {"x": 0.04, "w": 0.16},
        "nik": {"x": 0.22, "w": 0.095},
        "jenis_kelamin": {"x": 0.318, "w": 0.05},
        "tempat_lahir": {"x": 0.365, "w": 0.10},
        "tanggal_lahir": {"x": 0.508, "w": 0.08},
        "agama": {"x": 0.553, "w": 0.06},
        "pendidikan": {"x": 0.638, "w": 0.10},
        "pekerjaan": {"x": 0.775, "w": 0.14},
        "hubungan": {"x": 0.15, "w": 0.14},
    },
}

NO_KK_FALLBACK_RECTS = (
    {"x": 0.30, "y": 0.062, "w": 0.52, "h": 0.045},
    {"x": 0.35, "y": 0.068, "w": 0.45, "h": 0.038},
)


def default_regions() -> dict:
    return deepcopy(DEFAULT_REGIONS)


def normalize_regions(regions: dict | None) -> dict:
    cfg = deepcopy(regions or default_regions())
    members = cfg.setdefault("members", deepcopy(DEFAULT_REGIONS["members"]))
    table = cfg.get("members_table")
    max_rows = int(members.get("max_rows", 12) or 12)

    if table:
        members["row_height"] = table["h"] / max_rows
        if members.get("start_y") is None:
            members["start_y"] = table["y"]
    elif "start_y" in members and "row_height" in members and "members_table" not in cfg:
        cfg["members_table"] = {
            "x": 0.02,
            "y": members["start_y"],
            "w": 0.96,
            "h": members["row_height"] * max_rows,
        }

    hubungan_table = cfg.get("hubungan_table")
    if hubungan_table:
        if members.get("hubungan_start_y") is None:
            members["hubungan_start_y"] = hubungan_table["y"] + 0.053

    for key in HEADER_FIELDS:
        cfg.setdefault(key, deepcopy(DEFAULT_REGIONS.get(key, {"x": 0, "y": 0, "w": 0.01, "h": 0.01})))

    for col in MEMBER_COLUMNS:
        members.setdefault(col, deepcopy(DEFAULT_REGIONS["members"].get(col, {"x": 0.05, "w": 0.1})))

    cfg.setdefault("aspect_ratio", 1.414)
    cfg.setdefault("members_table", deepcopy(DEFAULT_REGIONS["members_table"]))
    return cfg


def _load_image(image_path: Path) -> Image.Image:
    try:
        return preprocess_image(image_path)
    except Exception:
        return load_oriented_image(image_path)


def _crop_rect(img: Image.Image, rect: dict) -> Image.Image:
    width, height = img.size
    left = max(0, int(rect["x"] * width))
    top = max(0, int(rect["y"] * height))
    right = min(width, int((rect["x"] + rect["w"]) * width))
    bottom = min(height, int((rect["y"] + rect["h"]) * height))
    if right <= left or bottom <= top:
        return Image.new("RGB", (1, 1), "white")
    return img.crop((left, top, right, bottom))


def _ocr_region(img: Image.Image, rect: dict, *, digits_only: bool = False) -> str:
    crop = _crop_rect(img, rect)
    config = "--psm 7"
    if digits_only:
        config += " -c tessedit_char_whitelist=0123456789 "
        lang = "eng"
    else:
        lang = "ind+eng"
    return pytesseract.image_to_string(crop, lang=lang, config=config).strip()


def _score_kk_candidate(nik: str) -> tuple[int, int]:
    score = 0
    if nik.startswith("32"):
        score += 20
    if nik.startswith("327"):
        score += 10
    if nik.startswith("3276"):
        score += 5
    return (score, -len(nik))


def _extract_no_kk(img: Image.Image, cfg: dict) -> tuple[str | None, float]:
    rects: list[dict] = []
    primary = cfg.get("no_kk")
    if primary and primary.get("w", 0) >= 0.005:
        rects.append(primary)
    rects.extend(NO_KK_FALLBACK_RECTS)
    rects.append({"x": 0.05, "y": 0.05, "w": 0.90, "h": 0.11})

    ranked: list[tuple[tuple[int, int], str, float]] = []
    seen: set[str] = set()

    for idx, rect in enumerate(rects):
        for digits_only in (True, False):
            try:
                raw = _ocr_region(img, rect, digits_only=digits_only)
            except Exception:
                continue
            if not raw:
                continue
            for candidate in find_nik_candidates(raw):
                if candidate in seen:
                    continue
                seen.add(candidate)
                conf = 0.88 if idx == 0 else 0.75
                ranked.append((_score_kk_candidate(candidate), candidate, conf))

    if not ranked:
        return None, 0.0

    ranked.sort(key=lambda item: item[0], reverse=True)
    _, best, conf = ranked[0]
    return best, conf


def _ocr_nik(img: Image.Image, rect: dict) -> str:
    raw = _ocr_region(img, rect, digits_only=True)
    if raw:
        return raw
    return _ocr_region(img, rect)


def _member_row_rect(members: dict, col: str, row_index: int) -> dict:
    col_def = members[col]
    if col == "hubungan" and members.get("hubungan_start_y") is not None:
        y = members["hubungan_start_y"] + row_index * members["row_height"]
    else:
        y = members["start_y"] + row_index * members["row_height"]
    return {"x": col_def["x"], "y": y, "w": col_def["w"], "h": members["row_height"]}


def _parse_jenis_kelamin(raw: str) -> str:
    match = JK_RE.search(raw)
    if not match:
        return ""
    token = match.group(1).upper()
    if token.startswith("L"):
        return "Laki-laki"
    return "Perempuan"


def _parse_tanggal_lahir(raw: str) -> date | None:
    match = DATE_RE.search(raw)
    if not match:
        return None
    token = match.group(1).replace("/", "-")
    parts = token.split("-")
    if len(parts) != 3:
        return None
    d, m, y = parts
    if len(y) == 2:
        y = f"19{y}" if int(y) > 30 else f"20{y}"
    try:
        return date(int(y), int(m), int(d))
    except ValueError:
        return None


def _compose_alamat(parts: dict[str, str]) -> str:
    segments: list[str] = []
    if parts.get("alamat"):
        segments.append(parts["alamat"])
    if parts.get("rt_rw"):
        segments.append(f"RT/RW {parts['rt_rw']}")
    for key, prefix in (
        ("kelurahan", "Kel. "),
        ("kecamatan", "Kec. "),
        ("kabupaten", ""),
        ("provinsi", ""),
        ("kode_pos", "Kode Pos "),
    ):
        value = parts.get(key)
        if value:
            segments.append(f"{prefix}{value}".strip())
    return ", ".join(segments)


def extract_kk_fields_templated(image_path: Path, regions: dict | None) -> tuple[dict, dict, list]:
    cfg = normalize_regions(regions)
    img = _load_image(image_path)
    fields: dict[str, str] = {}
    confidence: dict[str, float] = {}
    alamat_parts: dict[str, str] = {}

    for key in HEADER_FIELDS:
        if key == "no_kk":
            continue
        rect = cfg.get(key)
        if not rect or rect.get("w", 0) < 0.005:
            continue
        raw = _ocr_region(img, rect)
        if not raw:
            continue
        cleaned = re.sub(r"\s+", " ", raw).strip()
        if key in ("alamat", "rt_rw", "kelurahan", "kecamatan", "kabupaten", "provinsi", "kode_pos"):
            alamat_parts[key] = cleaned[:120]
            confidence[key] = 0.65
        elif key == "nama_kepala_keluarga":
            nama = _clean_name(cleaned)
            if nama:
                fields["nama_kepala_keluarga"] = nama
                confidence["nama_kepala_keluarga"] = 0.7

    kk, kk_conf = _extract_no_kk(img, cfg)
    if kk:
        fields["no_kk"] = kk
        confidence["no_kk"] = kk_conf

    if alamat_parts:
        fields["alamat"] = _compose_alamat(alamat_parts)[:300]
        confidence["alamat"] = 0.7

    members = cfg["members"]
    warga_drafts: list[dict] = []
    seen_niks: set[str] = set()

    for row_index in range(int(members.get("max_rows", 12))):
        nik_raw = _ocr_nik(img, _member_row_rect(members, "nik", row_index))
        nik = normalize_nik(nik_raw) or normalize_nik(nik_raw.replace(" ", ""))
        if not nik:
            if row_index > 0 and len(warga_drafts) > 0:
                break
            continue
        if nik == fields.get("no_kk") or nik in seen_niks:
            continue
        seen_niks.add(nik)

        row: dict = {"nik": nik, "_confidence": 0.85}
        col_parsers = {
            "nama": lambda raw: _clean_name(raw),
            "hubungan": lambda raw: _extract_hubungan(raw) or "",
            "jenis_kelamin": _parse_jenis_kelamin,
            "tempat_lahir": lambda raw: re.sub(r"\s+", " ", raw).strip().title()[:100],
            "tanggal_lahir": _parse_tanggal_lahir,
            "agama": lambda raw: re.sub(r"\s+", " ", raw).strip().title()[:50],
            "pendidikan": lambda raw: re.sub(r"\s+", " ", raw).strip().title()[:80],
            "pekerjaan": lambda raw: re.sub(r"\s+", " ", raw).strip().title()[:100],
            "status_perkawinan": lambda raw: re.sub(r"\s+", " ", raw).strip().title()[:50],
        }
        field_map = {
            "nama": "nama",
            "hubungan": "hubungan_keluarga",
            "jenis_kelamin": "jenis_kelamin",
            "tempat_lahir": "tempat_lahir",
            "tanggal_lahir": "tanggal_lahir",
            "agama": "agama",
            "pekerjaan": "pekerjaan",
            "status_perkawinan": "status_perkawinan",
        }

        for col, parser in col_parsers.items():
            if col not in members or col == "status_perkawinan":
                continue
            raw = _ocr_region(img, _member_row_rect(members, col, row_index))
            if not raw:
                continue
            value = parser(raw)
            if not value:
                continue
            out_key = field_map.get(col, col)
            if col == "tanggal_lahir" and isinstance(value, date):
                row[out_key] = value.isoformat()
            else:
                row[out_key] = value

        if not row.get("nama"):
            row_conf = 0.5
        elif not row.get("hubungan_keluarga"):
            row_conf = 0.55
        else:
            row_conf = 0.85
        row["_confidence"] = row_conf
        warga_drafts.append(row)

    for key in ("no_kk", "alamat"):
        confidence.setdefault(key, 0.3 if key not in fields else confidence.get(key, 0.5))

    return fields, confidence, warga_drafts
