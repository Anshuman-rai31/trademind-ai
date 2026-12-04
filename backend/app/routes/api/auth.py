"""Firebase Authentication Sync API Routes (Phase 2 & 3 Multi-User Persistence)."""
from __future__ import annotations

from datetime import datetime, timezone

from flask import g

from ...auth import require_auth
from ...db import db
from ...models.user_workspace import UserWorkspace
from . import api_bp, api_response


def get_or_create_user_workspace(uid: str, claims: dict | None = None) -> UserWorkspace:
    """Retrieve or initialize an isolated UserWorkspace row for the verified UID."""
    workspace = db.session.get(UserWorkspace, uid)
    if workspace is None:
        workspace = UserWorkspace(
            uid=uid,
            email=(claims or {}).get("email"),
            name=(claims or {}).get("name"),
            photo_url=(claims or {}).get("photo_url"),
            email_verified=bool((claims or {}).get("email_verified", False)),
            sign_in_provider=(claims or {}).get("sign_in_provider"),
            wallet_balance=100000.0,
        )
        db.session.add(workspace)
    elif claims:
        if claims.get("email") is not None:
            workspace.email = claims.get("email")
        if claims.get("name") is not None:
            workspace.name = claims.get("name")
        if claims.get("photo_url") is not None:
            workspace.photo_url = claims.get("photo_url")
        workspace.email_verified = bool(claims.get("email_verified", workspace.email_verified))
        if claims.get("sign_in_provider") is not None:
            workspace.sign_in_provider = claims.get("sign_in_provider")

    db.session.commit()
    return workspace


@api_bp.route("/auth/sync", methods=["POST"])
@require_auth
def sync_authenticated_user():
    """Verify the Firebase ID token, persist isolated user workspace, and return normalized claims."""
    claims = g.firebase_claims or {}
    persisted = False
    try:
        get_or_create_user_workspace(g.firebase_uid, claims)
        persisted = True
    except Exception:
        db.session.rollback()

    payload = {
        "uid": g.firebase_uid,
        "email": claims.get("email"),
        "name": claims.get("name"),
        "photo_url": claims.get("photo_url"),
        "email_verified": bool(claims.get("email_verified", False)),
        "sign_in_provider": claims.get("sign_in_provider"),
        "synced": True,
        "persisted": persisted,
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
    return api_response(data=payload, status_code=200)
