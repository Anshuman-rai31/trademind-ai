"""Offline unit and integration tests for Phase 2 Firebase Auth & Token Verification."""
from __future__ import annotations

from unittest.mock import patch

from firebase_admin import auth as fb_auth
from flask import g

from backend.app.auth import optional_auth, require_auth, reset_firebase_app
from backend.app.routes.api import api_response


def test_auth_sync_missing_header_returns_401(client):
    res = client.post("/api/v1/auth/sync")
    assert res.status_code == 401
    body = res.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "MISSING_TOKEN"


def test_auth_sync_malformed_headers_return_401(client):
    for header in ("Basic abc123", "Bearer", "Bearer ", "Token xyz", "Bearer a b"):
        res = client.post("/api/v1/auth/sync", headers={"Authorization": header})
        assert res.status_code == 401
        body = res.get_json()
        assert body["success"] is False
        assert body["error"]["code"] == "INVALID_AUTH_HEADER"


def test_auth_sync_valid_token_and_ignores_spoofed_body(client):
    decoded_claims = {
        "uid": "firebase_uid_123",
        "email": "trader@example.com",
        "name": "Alice Trader",
        "picture": "https://example.com/avatar.png",
        "email_verified": True,
        "firebase": {"sign_in_provider": "google.com"},
    }

    with patch.object(fb_auth, "verify_id_token", return_value=decoded_claims) as mock_verify:
        res = client.post(
            "/api/v1/auth/sync",
            headers={"Authorization": "Bearer valid-id-token"},
            json={"uid": "spoofed_uid", "user_id": "default_user", "email": "evil@example.com"},
        )

    assert res.status_code == 200
    mock_verify.assert_called_once_with("valid-id-token", check_revoked=True)

    body = res.get_json()
    assert body["success"] is True
    assert body["data"]["uid"] == "firebase_uid_123"
    assert body["data"]["email"] == "trader@example.com"
    assert body["data"]["name"] == "Alice Trader"
    assert body["data"]["photo_url"] == "https://example.com/avatar.png"
    assert body["data"]["email_verified"] is True
    assert body["data"]["sign_in_provider"] == "google.com"
    assert body["data"]["synced"] is True


def test_auth_sync_expired_token_returns_401(client):
    with patch.object(fb_auth, "verify_id_token", side_effect=fb_auth.ExpiredIdTokenError("expired", None)):
        res = client.post("/api/v1/auth/sync", headers={"Authorization": "Bearer expired-token"})

    assert res.status_code == 401
    body = res.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "TOKEN_EXPIRED"


def test_auth_sync_revoked_token_returns_401(client):
    with patch.object(fb_auth, "verify_id_token", side_effect=fb_auth.RevokedIdTokenError("revoked")):
        res = client.post("/api/v1/auth/sync", headers={"Authorization": "Bearer revoked-token"})

    assert res.status_code == 401
    body = res.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "TOKEN_REVOKED"


def test_auth_sync_invalid_token_returns_401(client):
    with patch.object(fb_auth, "verify_id_token", side_effect=fb_auth.InvalidIdTokenError("invalid")):
        res = client.post("/api/v1/auth/sync", headers={"Authorization": "Bearer bad-token"})

    assert res.status_code == 401
    body = res.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "INVALID_TOKEN"


def test_auth_sync_disabled_user_returns_403(client):
    with patch.object(fb_auth, "verify_id_token", side_effect=fb_auth.UserDisabledError("disabled")):
        res = client.post("/api/v1/auth/sync", headers={"Authorization": "Bearer disabled-token"})

    assert res.status_code == 403
    body = res.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "USER_DISABLED"


def test_unconfigured_firebase_admin_fails_closed(app):
    reset_firebase_app()
    app.config["FIREBASE_CREDENTIALS_PATH"] = None
    app.config["GOOGLE_APPLICATION_CREDENTIALS"] = None

    with app.test_client() as c:
        res = c.post("/api/v1/auth/sync", headers={"Authorization": "Bearer some-token"})

    assert res.status_code == 503
    body = res.get_json()
    assert body["success"] is False
    assert body["error"]["code"] == "AUTH_NOT_CONFIGURED"


def test_require_and_optional_auth_decorators(app):
    @app.route("/_test/protected")
    @require_auth
    def _protected():
        return api_response(data={"uid": g.firebase_uid})

    @app.route("/_test/optional")
    @optional_auth
    def _optional():
        return api_response(data={"uid": g.firebase_uid})

    client = app.test_client()

    # Protected route blocks anonymous
    assert client.get("/_test/protected").status_code == 401

    # Optional route allows anonymous
    res_anon = client.get("/_test/optional")
    assert res_anon.status_code == 200
    assert res_anon.get_json()["data"]["uid"] is None

    # Optional route rejects malformed/invalid token strictly
    with patch.object(fb_auth, "verify_id_token", side_effect=fb_auth.InvalidIdTokenError("bad")):
        res_bad = client.get("/_test/optional", headers={"Authorization": "Bearer bad"})
        assert res_bad.status_code == 401

    # Both routes accept verified token
    with patch.object(fb_auth, "verify_id_token", return_value={"uid": "uid_abc"}):
        res_prot = client.get("/_test/protected", headers={"Authorization": "Bearer good"})
        assert res_prot.status_code == 200
        assert res_prot.get_json()["data"]["uid"] == "uid_abc"

        res_opt = client.get("/_test/optional", headers={"Authorization": "Bearer good"})
        assert res_opt.status_code == 200
        assert res_opt.get_json()["data"]["uid"] == "uid_abc"


def test_api_v1_before_request_secures_all_endpoints(app):
    app.config["API_AUTH_REQUIRED"] = True
    c = app.test_client()

    # Health probe remains public and carries security headers
    health_res = c.get("/api/v1/health")
    assert health_res.status_code == 200
    assert health_res.headers.get("X-Content-Type-Options") == "nosniff"
    assert health_res.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert "no-store" in (health_res.headers.get("Cache-Control") or "")

    # Business APIs reject unauthenticated callers
    for path in ("/api/v1/assets", "/api/v1/trading/portfolios", "/api/v1/signals/latest"):
        res = c.get(path)
        assert res.status_code == 401
        assert res.get_json()["error"]["code"] == "MISSING_TOKEN"

    # Valid verified token unlocks endpoints
    with patch.object(fb_auth, "verify_id_token", return_value={"uid": "uid_sec_123"}):
        res_assets = c.get("/api/v1/assets", headers={"Authorization": "Bearer valid-token"})
        assert res_assets.status_code == 200
        assert res_assets.get_json()["success"] is True


def test_public_key_jwt_verification_when_no_admin_json_in_non_testing_mode(app):
    reset_firebase_app()
    app.config["TESTING"] = False
    app.config["FIREBASE_CREDENTIALS_PATH"] = None
    app.config["GOOGLE_APPLICATION_CREDENTIALS"] = None
    app.config["FIREBASE_PROJECT_ID"] = "trademind-7ad93"
    app.config["API_AUTH_REQUIRED"] = True

    claims = {
        "uid": "pub_uid_1",
        "sub": "pub_uid_1",
        "email": "tester@example.com",
        "email_verified": True,
        "firebase": {"sign_in_provider": "password"},
    }
    try:
        with patch("backend.app.auth.firebase_auth.google_id_token.verify_firebase_token", return_value=claims) as mock_pub:
            res = app.test_client().post("/api/v1/auth/sync", headers={"Authorization": "Bearer real-jwt"})
            assert res.status_code == 200
            assert res.get_json()["data"]["uid"] == "pub_uid_1"
            mock_pub.assert_called_once()
    finally:
        app.config["TESTING"] = True
