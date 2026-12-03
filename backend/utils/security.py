"""Centralized security utilities: PBKDF2 hashing, rate limiting, upload caps, and safe errors."""

import hashlib
import hmac
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import HTTPException, Request, UploadFile

PBKDF2_PREFIX = "pbkdf2_sha256$"
PBKDF2_ITERATIONS = 200_000
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)

_SENSITIVE_DETAIL_RE = re.compile(
    r"(AIza[0-9A-Za-z_-]{10,}|postgres(?:ql)?://[^\s]+|password\s*=|secret\s*=|DATABASE_URL|GEMINI_API_KEY|supabase\.co)",
    re.IGNORECASE,
)


def hash_password(plain_password: str) -> str:
    """Hashes a plaintext password with a CSPRNG salt using PBKDF2-HMAC-SHA256."""
    pw = str(plain_password or "").strip()
    if not pw:
        raise ValueError("Password cannot be empty")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        pw.encode("utf-8"),
        salt.encode("ascii"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"{PBKDF2_PREFIX}{salt}${digest}"


def verify_password(plain_password: str, stored_password: str) -> bool:
    """Verifies plaintext input against PBKDF2 hash or legacy plaintext row in constant time."""
    plain = str(plain_password or "").strip()
    stored = str(stored_password or "").strip()
    if not plain or not stored:
        return False

    if stored.startswith(PBKDF2_PREFIX):
        parts = stored.split("$", 2)
        if len(parts) != 3:
            return False
        _, salt, expected_hex = parts
        actual_hex = hashlib.pbkdf2_hmac(
            "sha256",
            plain.encode("utf-8"),
            salt.encode("ascii"),
            PBKDF2_ITERATIONS,
        ).hex()
        return hmac.compare_digest(actual_hex, expected_hex)

    return hmac.compare_digest(plain, stored)


def needs_password_rehash(stored_password: str) -> bool:
    """Returns True when stored credential is still unhashed legacy plaintext."""
    stored = str(stored_password or "").strip()
    return bool(stored) and not stored.startswith(PBKDF2_PREFIX)


def get_client_ip(request: Request) -> str:
    """Extracts client IP cleanly across Vercel/reverse proxies and local runs."""
    if request is None:
        return "unknown"
    xff = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if xff:
        return xff
    real_ip = (request.headers.get("x-real-ip") or "").strip()
    if real_ip:
        return real_ip
    if request.client and request.client.host:
        return str(request.client.host)
    return "unknown"


def enforce_rate_limit(bucket: str, key: str, limit: int, window_seconds: int = 60) -> None:
    """Sliding-window in-memory rate limiter raising HTTP 429 on abuse."""
    now = time.monotonic()
    cutoff = now - max(1, int(window_seconds))
    bucket_key = f"{bucket}:{key}"

    with _RATE_LOCK:
        dq = _RATE_BUCKETS[bucket_key]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Terlalu banyak permintaan dalam waktu singkat. Silakan tunggu sebentar dan coba lagi.",
            )
        dq.append(now)


async def read_limited_upload(upload: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Reads an uploaded file up to max_bytes, raising HTTP 413 if exceeded."""
    chunks = []
    total = 0
    while True:
        chunk = await upload.read(min(1024 * 1024, max_bytes - total + 1))
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Ukuran berkas melebihi batas maksimal ({max_bytes // (1024 * 1024)} MB).",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def safe_error_detail(exc: Exception, fallback: str = "Terjadi gangguan pemrosesan pada server.") -> str:
    """Prevents internal secrets, DSNs, or API keys from leaking in HTTP errors."""
    msg = str(exc or "").strip()
    if not msg or _SENSITIVE_DETAIL_RE.search(msg):
        return fallback
    return msg[:240]
