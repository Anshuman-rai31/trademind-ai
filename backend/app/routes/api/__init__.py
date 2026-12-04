"""TradeMind REST API Blueprint and Response Utilities (Phase 9).

Standardizes JSON envelopes, error formatting, UTC metadata, and blueprint route registration.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

from flask import Blueprint, Response, current_app, g, jsonify, request

from ...auth.decorators import extract_bearer_token
from ...auth.firebase_auth import AuthVerificationError, verify_firebase_token
from ...db import safe_serialize

api_bp = Blueprint("api_v1", __name__, url_prefix="/api/v1")


@api_bp.before_request
def enforce_api_authentication():
    """Verify Firebase Bearer ID tokens across API v1 routes when auth is required or supplied."""
    if request.method == "OPTIONS":
        return None

    # Liveness probe stays public; /auth/sync enforces @require_auth itself
    if request.path in ("/api/v1/health", "/api/v1/auth/sync"):
        return None

    auth_header = request.headers.get("Authorization")
    auth_required = bool(current_app.config.get("API_AUTH_REQUIRED", False))

    if auth_required or auth_header:
        try:
            token = extract_bearer_token()
            claims = verify_firebase_token(token)
        except AuthVerificationError as exc:
            return api_error(message=exc.message, code=exc.code, status_code=exc.status_code)

        g.firebase_uid = claims["uid"]
        g.firebase_claims = claims
        g.auth_token = token

    return None


def api_response(
    data: Any = None,
    status_code: int = 200,
    meta: Optional[Dict[str, Any]] = None,
) -> Tuple[Response, int]:
    """Build a standardized successful API response envelope."""
    payload = {
        "success": True,
        "data": safe_serialize(data),
        "meta": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **(meta or {}),
        },
    }
    return jsonify(payload), status_code


def api_error(
    message: str,
    code: str = "BAD_REQUEST",
    status_code: int = 400,
    details: Any = None,
) -> Tuple[Response, int]:
    """Build a standardized error response envelope."""
    error_dict: Dict[str, Any] = {
        "code": code,
        "message": message,
    }
    if details is not None:
        error_dict["details"] = safe_serialize(details)

    payload = {
        "success": False,
        "error": error_dict,
        "meta": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    }
    return jsonify(payload), status_code


# Import sub-modules to register endpoints onto api_bp
from . import agent, assets, auth, backtests, dashboard, health, models, realtime, regime, risk, signals, trading  # noqa: E402, F401


