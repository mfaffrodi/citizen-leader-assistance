"""OCR processing for KK documents."""

from __future__ import annotations

import re
from pathlib import Path

import cv2
import numpy as np
import pytesseract
from PIL import Image

from app.import_.image_utils import load_oriented_image

HUBUNGAN_KEYWORDS = [
    "Kepala Keluarga",
    "Famili Lain",
    "Orang Tua",
    "Mertua",
    "Menantu",
    "Istri",
    "Suami",
    "Anak",
    "Cucu",
    "Pembantu",
    "Lainnya",
]

NIK_RE = re.compile(r"\b(\d{16})\b")
NIK_CANDIDATE_RE = re.compile(r"[0-9OQDLISBGZ?]{15,17}")
ROW_WITH_NIK_RE = re.compile(
    r"^\s*\d+\.?\s*(.+?)\s+(\d{16})\s*(.*)$",
    re.IGNORECASE,
)

_NIK_CHAR_MAP = str.maketrans({
    "O": "0",
    "Q": "0",
    "D": "0",
    "?": "0",
    "I": "1",
    "L": "1",
    "|": "1",
    "S": "5",
    "B": "8",
    "G": "6",
    "Z": "2",
})


def preprocess_image(path: Path) -> Image.Image:
    pil_img = load_oriented_image(path)
    img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=10)
    _, thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return Image.fromarray(thresh)


def normalize_nik(raw: str) -> str | None:
    cleaned = raw.upper().translate(_NIK_CHAR_MAP)
    digits = re.sub(r"\D", "", cleaned)
    if len(digits) == 16:
        return digits
    if len(digits) == 17:
        # OCR often adds one stray digit at start/end
        for start in (0, 1):
            candidate = digits[start : start + 16]
            if candidate.isdigit():
                return candidate
    if len(digits) == 15:
        return None
    return None


def find_nik_candidates(text: str) -> list[str]:
    compact = re.sub(r"\s+", "", text.upper())
    found: list[str] = []
    for match in NIK_CANDIDATE_RE.finditer(compact):
        nik = normalize_nik(match.group(0))
        if nik and nik not in found:
            found.append(nik)
    for match in NIK_RE.finditer(compact):
        if match.group(1) not in found:
            found.append(match.group(1))
    return found


def _ocr_text(image_path: Path) -> str:
    try:
        img = preprocess_image(image_path)
    except Exception:
        img = load_oriented_image(image_path)
    return pytesseract.image_to_string(img, lang="ind+eng", config="--psm 6")


def _clean_name(raw: str) -> str:
    name = re.sub(r"[^\w\s'.\-]", " ", raw.upper())
    name = re.sub(r"\b[LP]\b", " ", name)
    name = re.sub(r"\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b", " ", name)
    name = re.sub(r"\b\d+\b", " ", name)
    name = re.sub(r"\s+", " ", name).strip(" .-_")
    if len(name) < 3:
        return ""
    return name.title()


def _extract_hubungan(text: str) -> str:
    upper = text.upper()
    if "KEPALA" in upper and "KELUARGA" in upper:
        return "Kepala Keluarga"
    if re.search(r"\bKEPALA\b", upper):
        return "Kepala Keluarga"
    if re.search(r"\bISTE?RI\b", upper):
        return "Istri"
    if re.search(r"\bANAK\b", upper):
        return "Anak"
    for keyword in sorted(HUBUNGAN_KEYWORDS, key=len, reverse=True):
        if re.search(rf"\b{re.escape(keyword)}\b", text, re.IGNORECASE):
            return keyword
    return ""


def _strip_hubungan(text: str) -> str:
    cleaned = text
    for keyword in sorted(HUBUNGAN_KEYWORDS, key=len, reverse=True):
        cleaned = re.sub(rf"\b{re.escape(keyword)}\b", " ", cleaned, flags=re.IGNORECASE)
    return cleaned


def _parse_warga_from_line(line: str, nik: str) -> dict:
    hubungan = _extract_hubungan(line)
    working = _strip_hubungan(line)
    working = NIK_RE.sub(" ", working)
    working = re.sub(r"^\s*\d+\.?\s*", "", working)

    nama = ""
    row_match = ROW_WITH_NIK_RE.match(line)
    if row_match:
        nama = _clean_name(row_match.group(1))
        if not hubungan:
            hubungan = _extract_hubungan(row_match.group(3))

    if not nama:
        nama = _clean_name(working)

    return {"nik": nik, "nama": nama, "hubungan_keluarga": hubungan}


def _parse_warga_from_context(lines: list[str], index: int, nik: str) -> dict:
    current = _parse_warga_from_line(lines[index], nik)
    if current["nama"]:
        return current

    prev = lines[index - 1] if index > 0 else ""
    if prev and not NIK_RE.search(prev):
        merged = f"{prev} {lines[index]}"
        merged_result = _parse_warga_from_line(merged, nik)
        if merged_result["nama"]:
            return merged_result

    next_line = lines[index + 1] if index + 1 < len(lines) else ""
    if next_line and not NIK_RE.search(next_line):
        hubungan = _extract_hubungan(next_line)
        if hubungan and not current["hubungan_keluarga"]:
            current["hubungan_keluarga"] = hubungan
        elif not current["nama"]:
            current["nama"] = _clean_name(next_line)

    return current


def extract_kk_fields(image_path: Path) -> tuple[dict, dict, list]:
    """Extract KK fields with confidence scores."""
    text = _ocr_text(image_path)
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    fields: dict[str, str] = {}
    confidence: dict[str, float] = {}

    unique_niks = find_nik_candidates(text)
    if unique_niks:
        fields["no_kk"] = unique_niks[0]
        confidence["no_kk"] = 0.85

    warga_drafts: list[dict] = []
    seen_niks: set[str] = set()
    for index, line in enumerate(lines):
        line_niks = find_nik_candidates(line)
        for nik in line_niks:
            if nik == fields.get("no_kk") or nik in seen_niks:
                continue
            seen_niks.add(nik)
            parsed = _parse_warga_from_context(lines, index, nik)
            parsed["_confidence"] = 0.75 if parsed["nama"] else 0.45
            if parsed["hubungan_keluarga"]:
                parsed["_confidence"] = min(0.9, parsed["_confidence"] + 0.1)
            warga_drafts.append(parsed)

    kk_match = re.search(
        r"(?:No\.?\s*KK|Nomor\s*Kartu\s*Keluarga|No-)\s*[:\-]?\s*([0-9OQDLISBGZ?|\s]{15,20})",
        text,
        re.IGNORECASE,
    )
    if kk_match and "no_kk" not in fields:
        nik = normalize_nik(kk_match.group(1))
        if nik:
            fields["no_kk"] = nik
            confidence["no_kk"] = 0.8

    kepala_match = re.search(
        r"Nama\s+Kepala\s+Keluarga\s*[:\-]?\s*(.+?)(?:Desa|Kelurahan|Alamat|$)",
        text,
        re.IGNORECASE,
    )
    if kepala_match:
        nama = _clean_name(kepala_match.group(1))
        if nama:
            fields["nama_kepala_keluarga"] = nama
            confidence["nama_kepala_keluarga"] = 0.7

    alamat_match = re.search(r"(?:Alamat|ALAMAT)\s*[:\-]?\s*(.+)", text, re.IGNORECASE)
    if alamat_match:
        alamat = alamat_match.group(1).strip()
        alamat = re.split(r"\b(?:RT|RW|Kel|Kec|Kode Pos)\b", alamat, maxsplit=1)[0].strip()
        fields["alamat"] = alamat[:200]
        confidence["alamat"] = 0.55

    for key in ("no_kk", "alamat"):
        confidence.setdefault(key, 0.3 if key not in fields else confidence.get(key, 0.5))

    return fields, confidence, warga_drafts
