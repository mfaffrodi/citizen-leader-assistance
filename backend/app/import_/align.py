"""Auto-align KK photos to template aspect ratio using document detection."""

from __future__ import annotations

from io import BytesIO

import cv2
import numpy as np
from PIL import Image

from app.import_.image_utils import load_oriented_image_from_bytes


def _order_points(pts: np.ndarray) -> np.ndarray:
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def _content_bbox(img: np.ndarray) -> tuple[int, int, int, int]:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, thresh = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    coords = cv2.findNonZero(thresh)
    if coords is None:
        h, w = img.shape[:2]
        return 0, 0, w, h
    x, y, bw, bh = cv2.boundingRect(coords)
    return x, y, bw, bh


def _find_document_quad(img: np.ndarray) -> np.ndarray | None:
    h, w = img.shape[:2]
    min_area = 0.15 * w * h
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edged = cv2.Canny(blur, 50, 180)
    edged = cv2.dilate(edged, np.ones((3, 3), np.uint8), iterations=1)

    contours, _ = cv2.findContours(edged, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=cv2.contourArea, reverse=True)

    for cnt in contours[:12]:
        area = cv2.contourArea(cnt)
        if area < min_area:
            break
        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            return _order_points(approx.reshape(4, 2).astype("float32"))

    return None


def _warp_to_size(img: np.ndarray, out_w: int, out_h: int) -> np.ndarray:
    quad = _find_document_quad(img)
    if quad is not None:
        dst = np.array(
            [[0, 0], [out_w - 1, 0], [out_w - 1, out_h - 1], [0, out_h - 1]],
            dtype="float32",
        )
        matrix = cv2.getPerspectiveTransform(quad, dst)
        warped = cv2.warpPerspective(img, matrix, (out_w, out_h), flags=cv2.INTER_LINEAR)
        if warped is not None and warped.size > 0:
            return warped

    h, w = img.shape[:2]
    x, y, bw, bh = _content_bbox(img)
    if bw < w * 0.5 or bh < h * 0.5:
        # Jangan crop terlalu agresif — pakai seluruh gambar
        return cv2.resize(img, (out_w, out_h), interpolation=cv2.INTER_AREA)

    crop = img[y : y + bh, x : x + bw]
    if crop.size == 0:
        return cv2.resize(img, (out_w, out_h), interpolation=cv2.INTER_AREA)
    return cv2.resize(crop, (out_w, out_h), interpolation=cv2.INTER_AREA)


def auto_align_kk(content: bytes, aspect_ratio: float = 1.3753) -> bytes:
    pil_img = load_oriented_image_from_bytes(content)
    img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    out_w = 2338
    out_h = max(1, int(round(out_w / max(aspect_ratio, 0.5))))
    aligned = _warp_to_size(img, out_w, out_h)

    rgb = cv2.cvtColor(aligned, cv2.COLOR_BGR2RGB)
    buf = BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG", quality=92)
    return buf.getvalue()
