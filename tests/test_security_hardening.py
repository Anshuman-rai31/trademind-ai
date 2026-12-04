"""Security hardening regression tests (IDOR, input validation, headers, path traversal)."""
from __future__ import annotations

from unittest.mock import patch

from firebase_admin import auth as fb_auth

from backend.app.db import db
from backend.app.models.trading_signal import RLTradingSignal


def _auth_headers(uid: str) -> dict[str, str]:
    return {"Authorization": f"Bearer token-{uid}"}


def _fake_verify(token: str, check_revoked: bool = True):
    uid = token.replace("token-", "", 1)
    return {
        "uid": uid,
        "email": f"{uid}@example.com",
        "name": f"User {uid}",
        "email_verified": True,
        "firebase": {"sign_in_provider": "password"},
    }


def test_security_headers_present_on_api_and_html(app):
    """Ensure hardened HTTP security headers are attached on API responses."""
    c = app.test_client()
    res = c.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert res.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("Permissions-Policy") == "geolocation=(), microphone=(), camera=()"
    assert res.headers.get("Cross-Origin-Opener-Policy") == "same-origin-allow-popups"
    assert "no-store" in res.headers.get("Cache-Control", "")


def test_idor_blocked_on_realtime_sync_and_portfolio_signals(app):
    """User B must not sync User A's portfolio or inspect User A's portfolio-linked signals."""
    app.config["API_AUTH_REQUIRED"] = True
    c = app.test_client()

    with patch.object(fb_auth, "verify_id_token", side_effect=_fake_verify):
        c.post("/api/v1/auth/sync", headers=_auth_headers("alice"))
        c.post("/api/v1/auth/sync", headers=_auth_headers("bob"))

        create_res = c.post(
            "/api/v1/trading/portfolios",
            headers=_auth_headers("alice"),
            json={
                "name": "Alice Secret",
                "initial_cash": 100000.0,
                "bucket": [{"symbol": "RELIANCE.NS", "target_pct": 100.0}],
            },
        )
        assert create_res.status_code == 201
        alice_pid = create_res.get_json()["data"]["id"]

        # Seed a portfolio-scoped signal tied to Alice's portfolio
        with app.app_context():
            sig = RLTradingSignal(
                signal_id="sig_alice_private_1",
                symbol="RELIANCE.NS",
                interval="1d",
                source_candle_timestamp="2026-12-01T00:00:00Z",
                proposed_action="BUY",
                effective_action="BUY",
                action="BUY",
                confidence=0.88,
                close_price=1370.0,
                status="EXECUTED",
                portfolio_id=alice_pid,
                timestamp="2026-12-01T00:00:05Z",
            )
            db.session.add(sig)
            db.session.commit()

        # Bob tries to sync Alice's portfolio by ID -> blocked (404)
        sync_res = c.post(
            "/api/v1/realtime/sync-portfolio",
            headers=_auth_headers("bob"),
            json={"portfolio": alice_pid},
        )
        assert sync_res.status_code == 404

        # Bob queries signal history & direct signal ID -> must not see Alice's private portfolio signal
        hist_bob = c.get("/api/v1/signals/history", headers=_auth_headers("bob")).get_json()["data"]
        assert all(row.get("signal_id") != "sig_alice_private_1" for row in hist_bob)

        detail_bob = c.get("/api/v1/signals/sig_alice_private_1", headers=_auth_headers("bob"))
        assert detail_bob.status_code == 404

        # Alice can inspect her own signal
        detail_alice = c.get("/api/v1/signals/sig_alice_private_1", headers=_auth_headers("alice"))
        assert detail_alice.status_code == 200


def test_wallet_deposit_no_double_credit_and_nan_inf_rejected(app):
    """Verify wallet/portfolio deposit cannot double-credit or accept NaN/Infinity/booleans."""
    app.config["API_AUTH_REQUIRED"] = True
    c = app.test_client()

    with patch.object(fb_auth, "verify_id_token", side_effect=_fake_verify):
        c.post("/api/v1/auth/sync", headers=_auth_headers("alice"))
        p_res = c.post(
            "/api/v1/trading/portfolios",
            headers=_auth_headers("alice"),
            json={
                "name": "Alice Fund",
                "initial_cash": 100000.0,
                "bucket": [{"symbol": "TCS.NS", "target_pct": 100.0}],
            },
        )
        pid = p_res.get_json()["data"]["id"]

        # Deposit into target portfolio: wallet stays 100,000, portfolio becomes 125,000
        dep_res = c.post(
            "/api/v1/trading/wallet/deposit",
            headers=_auth_headers("alice"),
            json={"amount": 25000, "target_portfolio_id": pid},
        )
        assert dep_res.status_code == 200
        dep_data = dep_res.get_json()["data"]
        assert dep_data["wallet_balance"] == 100000.0
        assert dep_data["portfolio"]["cash"] == 125000.0

        # Reject NaN, Inf, booleans, and huge numbers across wallet & risk endpoints
        for bad_val in ("nan", "inf", "-inf", True, -100, 1e12):
            r1 = c.post(
                "/api/v1/trading/wallet/deposit",
                headers=_auth_headers("alice"),
                json={"amount": bad_val},
            )
            assert r1.status_code == 400

            r2 = c.put(
                "/api/v1/trading/workspace",
                headers=_auth_headers("alice"),
                json={"wallet_balance": bad_val},
            )
            assert r2.status_code == 400

        r_risk = c.post(
            "/api/v1/risk/evaluate",
            headers=_auth_headers("alice"),
            json={"symbol": "RELIANCE.NS", "side": "BUY", "quantity": "nan", "price": 1300},
        )
        assert r_risk.status_code == 400


def test_asset_traversal_blocked(app):
    """Asset endpoint must reject path traversal attempts cleanly."""
    c = app.test_client()
    res = c.get("/assets/../../backend/app/config.py")
    assert res.status_code == 404
