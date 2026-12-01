"""
Shared Gemini Vision OCR & Runtime OCR Backend Selector.
Enables lightweight serverless OCR without loading PyTorch/EasyOCR on cloud runtimes
while preserving full local EasyOCR fallback when installed.
"""

import base64
import http.client
import importlib.util
import json
import os
import threading
import time
import urllib.parse
import urllib.request
from typing import List, Optional

import cv2
import numpy as np

from database.db_compat import load_project_env
from utils.logger import is_serverless_readonly, warning

VISION_MODELS_PRIORITY = [
    "models/gemini-3.5-flash-lite",
    "models/gemini-flash-lite-latest",
    "models/gemini-3.1-flash-lite",
    "models/gemini-2.5-flash-lite",
]


def is_easyocr_installed() -> bool:
    """Checks whether easyocr package is installed without importing torch."""
    return importlib.util.find_spec("easyocr") is not None


def resolve_ocr_backend() -> str:
    """
    Resolves OCR backend ('easyocr' or 'gemini'):
    - 'gemini' if ACAD_OCR_BACKEND=gemini, serverless/Vercel runtime, GEMINI_API_KEY is configured, or easyocr missing.
    - 'easyocr' locally only when explicitly requested via ACAD_OCR_BACKEND=easyocr or running offline without GEMINI_API_KEY.
    """
    pref = (os.environ.get("ACAD_OCR_BACKEND") or "auto").strip().lower()
    if pref == "gemini":
        return "gemini"
    if pref == "easyocr":
        if is_easyocr_installed():
            return "easyocr"
        warning("ocr", "EASYOCR_UNAVAILABLE", "ACAD_OCR_BACKEND=easyocr diminta tetapi modul tidak terpasang, beralih ke gemini")
        return "gemini"
    if is_serverless_readonly() or has_gemini_api_key():
        return "gemini"
    return "easyocr" if is_easyocr_installed() else "gemini"


_MODEL_BACKOFF_LOCK = threading.Lock()
_MODEL_BACKOFF_UNTIL: dict[str, float] = {}


def _is_model_backed_off(model_name: str) -> bool:
    with _MODEL_BACKOFF_LOCK:
        until = _MODEL_BACKOFF_UNTIL.get(model_name, 0.0)
        return time.time() < until


def _mark_model_backoff(model_name: str, seconds: float) -> None:
    with _MODEL_BACKOFF_LOCK:
        _MODEL_BACKOFF_UNTIL[model_name] = time.time() + seconds


def _post_gemini_json(path_and_query: str, encoded_payload: bytes, timeout: int, model_name: str) -> Optional[dict]:
    """Posts JSON over fresh HTTPS connection so stale keep-alive sockets never hang."""
    conn = http.client.HTTPSConnection("generativelanguage.googleapis.com", timeout=timeout)
    try:
        conn.request("POST", path_and_query, body=encoded_payload, headers={"Content-Type": "application/json", "Connection": "close"})
        resp = conn.getresponse()
        raw_body = resp.read().decode("utf-8", errors="replace")
        if 200 <= resp.status < 300:
            return json.loads(raw_body)
        if resp.status == 429:
            _mark_model_backoff(model_name, 45.0)
            warning("ocr", "GEMINI_RATE_LIMIT", f"Model {model_name} terkena batas kuota (HTTP 429), beralih ke fallback.")
        elif resp.status in (500, 502, 503, 504):
            _mark_model_backoff(model_name, 15.0)
            warning("ocr", "GEMINI_UNAVAILABLE", f"Model {model_name} sibuk sementara (HTTP {resp.status}), beralih ke fallback.")
        return None
    except Exception:
        return None
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _encode_image_jpeg_base64(image: np.ndarray, quality: int = 80, max_width: int = 640) -> str:
    """
    Encodes natural-color BGR image cleanly in-memory to JPEG base64.
    Normalizes width proportionally to [520..max_width] in natural RGB color for fast Gemini Vision upload
    without grayscale unsharp distortion.
    """
    if image is None or image.size == 0:
        return ""
    img_in = image
    if len(img_in.shape) == 2:
        img_in = cv2.cvtColor(img_in, cv2.COLOR_GRAY2BGR)
    h, w = img_in.shape[:2]
    if w > max_width:
        scale = float(max_width) / float(w)
        img_in = cv2.resize(img_in, (max_width, max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    elif 0 < w < 520:
        scale = float(max_width) / float(w)
        img_in = cv2.resize(img_in, (max_width, max(1, int(h * scale))), interpolation=cv2.INTER_CUBIC)
    ok, buf = cv2.imencode(".jpg", img_in, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        return ""
    return base64.b64encode(buf.tobytes()).decode("ascii")


def has_gemini_api_key() -> bool:
    """Checks safely whether GEMINI_API_KEY is configured without exposing credentials."""
    load_project_env()
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    return bool(key and key != "your_gemini_api_key_here")


def extract_lines_with_gemini_vision(
    image: np.ndarray,
    prompt_mode: str = "ktm",
    timeout: int = 12,
) -> List[str]:
    """
    Extracts text lines from an image via Gemini Vision multimodal REST API.
    Returns clean non-empty lines without logging or exposing API keys.
    """
    load_project_env()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        return []

    is_doc = (prompt_mode == "document")
    b64_data = _encode_image_jpeg_base64(
        image,
        quality=88 if is_doc else 80,
        max_width=880 if is_doc else 640,
    )
    if not b64_data:
        return []

    if prompt_mode == "document":
        prompt_text = (
            "Ekstrak seluruh teks yang tampak nyata pada gambar dokumen atau catatan ini secara akurat "
            "sesuai urutan paragraf aslinya. Jangan menebak atau mengarang teks yang tidak tertulis. "
            "Jika tidak ada teks sama sekali pada gambar, kembalikan tepat: KOSONG. "
            "Kembalikan hanya hasil teks yang diekstrak tanpa komentar tambahan atau markdown pembungkus."
        )
    else:
        prompt_text = (
            "Baca secara literal seluruh teks tercetak pada kartu KTM atau kertas ini baris demi baris "
            "(nama universitas, NIM angka, nama mahasiswa, program studi). "
            "Jika kosong atau buram total sehingga tidak terbaca, kembalikan tepat: KOSONG. "
            "Tulis HANYA teks terbaca tanpa kata pengantar, label tambahan, atau markdown."
        )

    eff_timeout = 9 if (prompt_mode == "ktm" and timeout == 12) else timeout
    ordered_models = [m for m in VISION_MODELS_PRIORITY if not _is_model_backed_off(m)]
    if not ordered_models:
        ordered_models = list(VISION_MODELS_PRIORITY)
    for model_name in ordered_models:
        gen_cfg = {
            "temperature": 0.0,
            "maxOutputTokens": 256 if prompt_mode == "ktm" else 2048,
        }
        if "2.5" in model_name:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt_text},
                        {
                            "inlineData": {
                                "mimeType": "image/jpeg",
                                "data": b64_data,
                            }
                        },
                    ]
                }
            ],
            "generationConfig": gen_cfg,
        }
        encoded_payload = json.dumps(payload).encode("utf-8")
        path_and_query = f"/v1beta/{model_name}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        try:
            res_json = _post_gemini_json(path_and_query, encoded_payload, timeout=eff_timeout, model_name=model_name)
            if not res_json:
                continue
            candidates = res_json.get("candidates", [])
            if not candidates:
                continue
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                continue
            raw_text = str(parts[0].get("text", "")).strip()
            if not raw_text or raw_text.upper() in ("KOSONG", "EMPTY", "NONE", "TIDAK ADA TEKS"):
                return []
            lines: List[str] = []
            for ln in raw_text.splitlines():
                cleaned = ln.strip().lstrip("-*").strip() if ln.strip().startswith(("- ", "* ")) else ln.strip()
                lower_c = cleaned.lower()
                if (
                    cleaned
                    and not cleaned.startswith("```")
                    and cleaned.upper() != "KOSONG"
                    and not lower_c.startswith(("berikut adalah", "teks yang terbaca", "hasil transkripsi"))
                ):
                    lines.append(cleaned)
            return lines
        except Exception:
            continue

    return []
