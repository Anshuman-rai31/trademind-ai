"""Firebase Admin SDK initialization and ID token verification (Phase 2)."""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, Optional

import firebase_admin
from firebase_admin import auth as fb_auth
from firebase_admin import credentials
from flask import current_app
from google.auth import exceptions as google_auth_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from ..config import PROJECT_ROOT

logger = logging.getLogger(__name__)

_firebase_lock = threading.Lock()
_firebase_app: Optional[firebase_admin.App] = None


class AuthVerificationError(Exception):
    """Structured authentication or configuration error."""

    def __init__(self, message: str, code: str = "UNAUTHORIZED", status_code: int = 401) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def _resolve_credentials_path(raw_path: Optional[str]) -> Optional[Path]:
    if not raw_path or not str(raw_path).strip():
        return None
    p = Path(str(raw_path).strip())
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    return p


def reset_firebase_app() -> None:
    """Reset cached Firebase app instance (primarily for isolated tests)."""
    global _firebase_app
    with _firebase_lock:
        if _firebase_app is not None:
            try:
                firebase_admin.delete_app(_firebase_app)
            except Exception:
                pass
            _firebase_app = None


def get_firebase_app() -> firebase_admin.App:
    """Lazily initialize and return the singleton Firebase Admin app."""
    global _firebase_app
    with _firebase_lock:
        if _firebase_app is not None:
            return _firebase_app

        # Reuse default app if already initialized externally
        if firebase_admin._apps:
            _firebase_app = firebase_admin.get_app()
            return _firebase_app

        cred_json = current_app.config.get("FIREBASE_CREDENTIALS_JSON")
        cred_path = _resolve_credentials_path(current_app.config.get("FIREBASE_CREDENTIALS_PATH"))
        project_id = current_app.config.get("FIREBASE_PROJECT_ID")

        if cred_json and str(cred_json).strip():
            try:
                cred_dict = json.loads(str(cred_json).strip())
                cred = credentials.Certificate(cred_dict)
                options = {"projectId": project_id} if project_id else None
                _firebase_app = firebase_admin.initialize_app(cred, options=options)
                return _firebase_app
            except Exception as exc:
                logger.error("Invalid FIREBASE_CREDENTIALS_JSON configuration: %s", exc)
                raise AuthVerificationError(
                    "Invalid Firebase Admin JSON credentials configuration.",
                    code="AUTH_NOT_CONFIGURED",
                    status_code=503,
                )

        if cred_path is not None:
            if not cred_path.is_file():
                raise AuthVerificationError(
                    "Firebase Admin credentials file could not be found.",
                    code="AUTH_NOT_CONFIGURED",
                    status_code=503,
                )
            cred = credentials.Certificate(str(cred_path))
            options = {"projectId": project_id} if project_id else None
            _firebase_app = firebase_admin.initialize_app(cred, options=options)
            return _firebase_app

        # Fallback to Application Default Credentials if configured in environment
        if project_id and current_app.config.get("GOOGLE_APPLICATION_CREDENTIALS"):
            cred = credentials.ApplicationDefault()
            _firebase_app = firebase_admin.initialize_app(cred, options={"projectId": project_id})
            return _firebase_app

        raise AuthVerificationError(
            "Firebase Admin SDK is not configured. Set FIREBASE_CREDENTIALS_PATH.",
            code="AUTH_NOT_CONFIGURED",
            status_code=503,
        )


def _extract_claims(decoded: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize verified Firebase decoded token claims."""
    uid = decoded.get("uid") or decoded.get("sub")
    if not uid or not isinstance(uid, str):
        raise AuthVerificationError(
            "Verified token is missing a valid user identifier.",
            code="INVALID_TOKEN",
            status_code=401,
        )

    firebase_meta = decoded.get("firebase") if isinstance(decoded.get("firebase"), dict) else {}
    return {
        "uid": uid,
        "email": decoded.get("email"),
        "name": decoded.get("name"),
        "photo_url": decoded.get("picture"),
        "email_verified": bool(decoded.get("email_verified", False)),
        "sign_in_provider": firebase_meta.get("sign_in_provider"),
        "auth_time": decoded.get("auth_time"),
        "exp": decoded.get("exp"),
        "iat": decoded.get("iat"),
    }


def verify_firebase_token(
    id_token: str,
    check_revoked: Optional[bool] = None,
) -> Dict[str, Any]:
    """Verify a Firebase ID token and return normalized verified user claims.

    Never accepts unverified JWT payloads or client-supplied user IDs.
    """
    if not id_token or not isinstance(id_token, str) or not id_token.strip():
        raise AuthVerificationError("Authentication token is required.", code="MISSING_TOKEN", status_code=401)

    token = id_token.strip()
    if check_revoked is None:
        check_revoked = bool(current_app.config.get("FIREBASE_CHECK_REVOKED", True))

    # In testing mode, allow patched firebase_admin.auth.verify_id_token without a disk keyfile
    is_testing = bool(current_app.config.get("TESTING", False))
    verify_fn_mocked = hasattr(fb_auth.verify_id_token, "assert_called")
    has_admin_creds = bool(
        current_app.config.get("FIREBASE_CREDENTIALS_JSON")
        or current_app.config.get("FIREBASE_CREDENTIALS_PATH")
        or current_app.config.get("GOOGLE_APPLICATION_CREDENTIALS")
    )
    project_id = current_app.config.get("FIREBASE_PROJECT_ID")

    # Fallback to Google's official public-key RS256 Firebase JWT verification when running
    # with FIREBASE_PROJECT_ID in non-testing mode without a service-account JSON file.
    if not is_testing and not has_admin_creds and not firebase_admin._apps and project_id:
        try:
            decoded = google_id_token.verify_firebase_token(
                token,
                google_requests.Request(),
                audience=str(project_id),
            )
        except (google_auth_exceptions.InvalidValue, google_auth_exceptions.GoogleAuthError, ValueError) as exc:
            msg = str(exc).lower()
            if "expired" in msg:
                raise AuthVerificationError("Authentication token has expired.", code="TOKEN_EXPIRED", status_code=401)
            raise AuthVerificationError("Authentication token is invalid.", code="INVALID_TOKEN", status_code=401)
        except Exception as exc:
            logger.warning("Unexpected public-key Firebase token verification failure: %s", exc)
            raise AuthVerificationError("Failed to verify authentication token.", code="INVALID_TOKEN", status_code=401)

        if not isinstance(decoded, dict):
            raise AuthVerificationError("Decoded token payload is invalid.", code="INVALID_TOKEN", status_code=401)
        return _extract_claims(decoded)

    fb_app: Optional[firebase_admin.App] = None
    if not (is_testing and verify_fn_mocked and not current_app.config.get("FIREBASE_CREDENTIALS_PATH")):
        fb_app = get_firebase_app()

    try:
        if fb_app is not None:
            decoded = fb_auth.verify_id_token(token, app=fb_app, check_revoked=check_revoked)
        else:
            decoded = fb_auth.verify_id_token(token, check_revoked=check_revoked)
    except fb_auth.ExpiredIdTokenError:
        raise AuthVerificationError("Authentication token has expired.", code="TOKEN_EXPIRED", status_code=401)
    except fb_auth.RevokedIdTokenError:
        raise AuthVerificationError("Authentication token has been revoked.", code="TOKEN_REVOKED", status_code=401)
    except fb_auth.UserDisabledError:
        raise AuthVerificationError("User account has been disabled.", code="USER_DISABLED", status_code=403)
    except (fb_auth.InvalidIdTokenError, ValueError):
        raise AuthVerificationError("Authentication token is invalid.", code="INVALID_TOKEN", status_code=401)
    except AuthVerificationError:
        raise
    except Exception as exc:
        logger.warning("Unexpected Firebase token verification failure: %s", exc)
        raise AuthVerificationError("Failed to verify authentication token.", code="INVALID_TOKEN", status_code=401)

    if not isinstance(decoded, dict):
        raise AuthVerificationError("Decoded token payload is invalid.", code="INVALID_TOKEN", status_code=401)

    return _extract_claims(decoded)
