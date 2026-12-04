"""Flask route decorators for Firebase authentication enforcement (Phase 2)."""
from __future__ import annotations

from functools import wraps
from typing import Callable, TypeVar

from flask import g, request

from .firebase_auth import AuthVerificationError, verify_firebase_token

F = TypeVar("F", bound=Callable)


def _auth_error(exc: AuthVerificationError):
    from ..routes.api import api_error

    return api_error(message=exc.message, code=exc.code, status_code=exc.status_code)


def extract_bearer_token() -> str:
    """Extract Bearer ID token from the Authorization header."""
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        raise AuthVerificationError(
            "Missing Authorization header. Expected 'Bearer <token>'.",
            code="MISSING_TOKEN",
            status_code=401,
        )

    parts = auth_header.strip().split()
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1]:
        raise AuthVerificationError(
            "Malformed Authorization header. Expected 'Bearer <token>'.",
            code="INVALID_AUTH_HEADER",
            status_code=401,
        )

    return parts[1]


def require_auth(fn: F) -> F:
    """Require a valid Firebase ID token and populate request context (`g`)."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            token = extract_bearer_token()
            claims = verify_firebase_token(token)
        except AuthVerificationError as exc:
            return _auth_error(exc)

        g.firebase_uid = claims["uid"]
        g.firebase_claims = claims
        g.auth_token = token
        return fn(*args, **kwargs)

    return wrapper  # type: ignore[return-value]


def optional_auth(fn: F) -> F:
    """Attach verified Firebase claims when Authorization header is provided; allow anonymous otherwise."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        if auth_header:
            try:
                token = extract_bearer_token()
                claims = verify_firebase_token(token)
            except AuthVerificationError as exc:
                return _auth_error(exc)

            g.firebase_uid = claims["uid"]
            g.firebase_claims = claims
            g.auth_token = token
        else:
            g.firebase_uid = None
            g.firebase_claims = None
            g.auth_token = None

        return fn(*args, **kwargs)

    return wrapper  # type: ignore[return-value]


def get_effective_user_id() -> str:
    """Return the verified Firebase UID from request context or fallback 'default_user'."""
    uid = getattr(g, "firebase_uid", None)
    if uid is not None and str(uid).strip():
        return str(uid).strip()
    return "default_user"
