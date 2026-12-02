"""Firebase Authentication Sync API Routes (Phase 2)."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import g

from ...auth import require_auth
from . import api_bp, api_response


@api_bp.route("/auth/sync", methods=["POST"])
@require_auth
def sync_authenticated_user():
    """Verify the Firebase ID token and return normalized authenticated user claims.

    Note:
        User/Workspace SQLite persistence is added in Phase 3 without changing
        the `/api/v1/auth/sync` route or response contract. Identity is always
        derived exclusively from `g.firebase_claims` (never request payload).
    """
    claims = g.firebase_claims or {}
    payload = {
        "uid": g.firebase_uid,
        "email": claims.get("email"),
        "name": claims.get("name"),
        "photo_url": claims.get("photo_url"),
        "email_verified": bool(claims.get("email_verified", False)),
        "sign_in_provider": claims.get("sign_in_provider"),
        "synced": True,
        "persisted": False,
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
    return api_response(data=payload, status_code=200)
