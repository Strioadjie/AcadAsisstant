"""Admin control module and RBAC session verification helpers for ACAD Assistant."""

from modules.admin.router import router as admin_router, bind_admin_runtime
from modules.admin.session_store import (
    issue_portal_token,
    register_portal_session,
    get_portal_session,
    revoke_portal_session,
    extract_portal_token,
    require_portal_session,
    require_admin_session,
)

__all__ = [
    "admin_router",
    "bind_admin_runtime",
    "issue_portal_token",
    "register_portal_session",
    "get_portal_session",
    "revoke_portal_session",
    "extract_portal_token",
    "require_portal_session",
    "require_admin_session",
]
