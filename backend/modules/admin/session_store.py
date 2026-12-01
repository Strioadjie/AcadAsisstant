"""Thread-safe portal session registry and FastAPI RBAC guards."""

import threading
import time
from typing import Any, Dict, Optional

from fastapi import Header, HTTPException

from utils.logger import warning

_SESSION_LOCK = threading.Lock()
_PORTAL_SESSIONS: Dict[str, Dict[str, Any]] = {}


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
        _PORTAL_SESSIONS[clean_tok] = session
    return dict(session)


def get_portal_session(token: Optional[str]) -> Optional[Dict[str, Any]]:
    """Looks up an active portal session by token."""
    clean_tok = str(token or "").strip()
    if not clean_tok:
        return None
    with _SESSION_LOCK:
        sess = _PORTAL_SESSIONS.get(clean_tok)
        return dict(sess) if sess else None


def revoke_portal_session(token: Optional[str]) -> bool:
    """Revokes an active portal session token on logout."""
    clean_tok = str(token or "").strip()
    if not clean_tok:
        return False
    with _SESSION_LOCK:
        return _PORTAL_SESSIONS.pop(clean_tok, None) is not None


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
