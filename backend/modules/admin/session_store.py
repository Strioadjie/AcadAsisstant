"""Thread-safe portal session registry and FastAPI RBAC guards (with stateless HMAC for Serverless)."""

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from typing import Any, Dict, Optional

from fastapi import Header, HTTPException

from utils.logger import warning

_SESSION_LOCK = threading.Lock()
_PORTAL_SESSIONS: Dict[str, Dict[str, Any]] = {}
_REVOKED_TOKENS: set = set()
_SESSION_TTL_SECONDS = 7 * 24 * 3600
_EPHEMERAL_FALLBACK_SECRET = secrets.token_hex(32)


def _get_signing_secret() -> bytes:
    raw = (
        os.environ.get("PORTAL_SESSION_SECRET")
        or os.environ.get("DATABASE_URL")
        or os.environ.get("GEMINI_API_KEY")
        or _EPHEMERAL_FALLBACK_SECRET
    )
    return hashlib.sha256(b"ACAD_SESSION_HMAC_V2|" + raw.encode("utf-8")).digest()


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * ((4 - len(text) % 4) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def issue_portal_token(account: Dict[str, Any]) -> str:
    """Issues a stateless HMAC-SHA256 signed portal token and registers it locally."""
    role = str(account.get("role") or "lecturer").strip().lower()
    if role not in ("admin", "lecturer"):
        role = "lecturer"
    prefix = "ADMIN" if role == "admin" else "LECT"
    payload = {
        "nidn": str(account.get("nidn") or "").strip(),
        "name": str(account.get("name") or "").strip(),
        "email": str(account.get("email") or "").strip(),
        "role": role,
        "iat": int(time.time()),
        "jti": secrets.token_hex(8),
    }
    payload_b64 = _b64u_encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
    sig = hmac.new(_get_signing_secret(), payload_b64.encode("ascii"), hashlib.sha256).digest()
    token = f"{prefix}-{payload_b64}.{_b64u_encode(sig)}"
    register_portal_session(token, account)
    return token


def _verify_signed_token(clean_tok: str) -> Optional[Dict[str, Any]]:
    try:
        if "." not in clean_tok or "-" not in clean_tok:
            return None
        _, rest = clean_tok.split("-", 1)
        payload_b64, sig_b64 = rest.split(".", 1)
        expected_sig = _b64u_encode(
            hmac.new(_get_signing_secret(), payload_b64.encode("ascii"), hashlib.sha256).digest()
        )
        if not hmac.compare_digest(sig_b64, expected_sig):
            return None
        data = json.loads(_b64u_decode(payload_b64).decode("utf-8"))
        iat = int(data.get("iat") or 0)
        if iat <= 0 or (time.time() - iat) > _SESSION_TTL_SECONDS:
            return None
        role = str(data.get("role") or "lecturer").strip().lower()
        if role not in ("admin", "lecturer"):
            role = "lecturer"
        return {
            "token": clean_tok,
            "nidn": str(data.get("nidn") or "").strip(),
            "name": str(data.get("name") or "").strip(),
            "email": str(data.get("email") or "").strip(),
            "role": role,
            "issued_at": float(iat),
        }
    except Exception:
        return None


def register_portal_session(token: str, account: Dict[str, Any]) -> Dict[str, Any]:
    """Stores active portal session metadata keyed by issued token."""
    clean_tok = str(token or "").strip()
    if not clean_tok:
        raise ValueError("Portal session token cannot be empty")
    role = str(account.get("role") or "lecturer").strip().lower()
    if role not in ("admin", "lecturer"):
        role = "lecturer"
    session = {
        "token": clean_tok,
        "nidn": str(account.get("nidn") or "").strip(),
        "name": str(account.get("name") or "").strip(),
        "email": str(account.get("email") or "").strip(),
        "role": role,
        "issued_at": time.time(),
    }
    with _SESSION_LOCK:
        _REVOKED_TOKENS.discard(clean_tok)
        _PORTAL_SESSIONS[clean_tok] = session
    return dict(session)


def get_portal_session(token: Optional[str]) -> Optional[Dict[str, Any]]:
    """Looks up an active portal session in memory or verifies stateless HMAC signature."""
    clean_tok = str(token or "").strip()
    if not clean_tok:
        return None
    with _SESSION_LOCK:
        if clean_tok in _REVOKED_TOKENS:
            return None
        sess = _PORTAL_SESSIONS.get(clean_tok)
        if sess:
            return dict(sess)
    verified = _verify_signed_token(clean_tok)
    if verified:
        with _SESSION_LOCK:
            if clean_tok in _REVOKED_TOKENS:
                return None
            _PORTAL_SESSIONS[clean_tok] = verified
        return dict(verified)
    return None


def revoke_portal_session(token: Optional[str]) -> bool:
    """Revokes an active portal session token on logout."""
    clean_tok = str(token or "").strip()
    if not clean_tok:
        return False
    with _SESSION_LOCK:
        _REVOKED_TOKENS.add(clean_tok)
        existed = _PORTAL_SESSIONS.pop(clean_tok, None) is not None
    return existed or (_verify_signed_token(clean_tok) is not None)


def extract_portal_token(
    authorization: Optional[str] = Header(default=None),
    x_portal_token: Optional[str] = Header(default=None, alias="X-Portal-Token"),
) -> str:
    """Extracts portal token cleanly from Bearer Authorization header or X-Portal-Token."""
    if authorization:
        auth_val = authorization.strip()
        if auth_val.lower().startswith("bearer "):
            return auth_val[7:].strip()
        return auth_val
    if x_portal_token:
        return x_portal_token.strip()
    return ""


def require_portal_session(
    authorization: Optional[str] = Header(default=None),
    x_portal_token: Optional[str] = Header(default=None, alias="X-Portal-Token"),
) -> Dict[str, Any]:
    """FastAPI dependency enforcing an active authenticated lecturer or admin session (401)."""
    token = extract_portal_token(authorization=authorization, x_portal_token=x_portal_token)
    if not token:
        warning("rbac", "PORTAL_UNAUTHORIZED", "Permintaan endpoint portal tanpa token sesi.")
        raise HTTPException(
            status_code=401,
            detail="Autentikasi diperlukan. Silakan masuk terlebih dahulu.",
        )

    session = get_portal_session(token)
    if not session:
        warning("rbac", "PORTAL_INVALID_SESSION", "Token sesi portal tidak valid atau telah berakhir.")
        raise HTTPException(
            status_code=401,
            detail="Sesi portal tidak valid atau telah berakhir. Silakan masuk kembali.",
        )
    return session


def require_admin_session(
    authorization: Optional[str] = Header(default=None),
    x_portal_token: Optional[str] = Header(default=None, alias="X-Portal-Token"),
) -> Dict[str, Any]:
    """FastAPI dependency enforcing strict admin-role access control (401/403)."""
    token = extract_portal_token(authorization=authorization, x_portal_token=x_portal_token)
    if not token:
        warning("rbac", "ADMIN_UNAUTHORIZED", "Permintaan endpoint admin tanpa token sesi.")
        raise HTTPException(
            status_code=401,
            detail="Autentikasi administrator diperlukan. Silakan masuk sebagai admin.",
        )

    session = get_portal_session(token)
    if not session:
        warning("rbac", "ADMIN_INVALID_SESSION", "Token sesi admin tidak dikenali atau sudah kedaluwarsa.")
        raise HTTPException(
            status_code=401,
            detail="Sesi portal tidak valid atau telah berakhir. Silakan masuk kembali.",
        )

    if session.get("role") != "admin":
        warning(
            "rbac",
            "ADMIN_FORBIDDEN",
            f"Akses admin ditolak untuk akun '{session.get('nidn')}' (role={session.get('role')}).",
        )
        raise HTTPException(
            status_code=403,
            detail="Akses ditolak: Hak akses Administrator diperlukan untuk operasi ini.",
        )

    return session
