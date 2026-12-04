"""Multi-user isolation tests across portfolios, trades, wallet, buckets, forecasts, and backtests."""
from __future__ import annotations

from unittest.mock import patch

from firebase_admin import auth as fb_auth

from backend.app.db import db
from backend.app.models.paper_trading import PaperPortfolio


def _auth_headers(uid: str, email: str) -> dict[str, str]:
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


def test_three_users_have_strictly_isolated_dashboards(app):
    """Logging in as 3 different UIDs keeps portfolios, trades, wallet, buckets, and forecasts isolated."""
    app.config["API_AUTH_REQUIRED"] = True
    c = app.test_client()

    with patch.object(fb_auth, "verify_id_token", side_effect=_fake_verify):
        # 1. Sync 3 distinct users
        for uid in ("user_1", "user_2", "user_3"):
            res = c.post("/api/v1/auth/sync", headers=_auth_headers(uid, f"{uid}@example.com"))
            assert res.status_code == 200
            assert res.get_json()["data"]["uid"] == uid
            assert res.get_json()["data"]["persisted"] is True

        # 2. User 1 modifies wallet, buckets, and creates custom portfolio + deposits cash
        res_dep1 = c.post(
            "/api/v1/trading/wallet/deposit",
            headers=_auth_headers("user_1", "user_1@example.com"),
            json={"amount": 50000},
        )
        assert res_dep1.status_code == 200
        assert res_dep1.get_json()["data"]["wallet_balance"] == 150000.0

        res_ws1 = c.put(
            "/api/v1/trading/workspace",
            headers=_auth_headers("user_1", "user_1@example.com"),
            json={"buckets": [{"id": "b-u1", "name": "User1 Alpha", "symbols": ["RELIANCE"], "description": "", "createdAt": "", "updatedAt": ""}]},
        )
        assert res_ws1.status_code == 200

        res_create1 = c.post(
            "/api/v1/trading/portfolios",
            headers=_auth_headers("user_1", "user_1@example.com"),
            json={
                "name": "Alpha Fund",
                "initial_cash": 250000.0,
                "bucket": [{"symbol": "RELIANCE.NS", "target_pct": 100.0}],
                "allocation_method": "CUSTOM",
                "user_id": "user_2",  # Attempt spoofing: backend must bind to verified user_1!
            },
        )
        assert res_create1.status_code == 201
        p1_id = res_create1.get_json()["data"]["id"]
        assert res_create1.get_json()["data"]["user_id"] == "user_1"

        # 3. User 2 & User 3 can ALSO create a portfolio with the exact same name "Alpha Fund"
        res_create2 = c.post(
            "/api/v1/trading/portfolios",
            headers=_auth_headers("user_2", "user_2@example.com"),
            json={
                "name": "Alpha Fund",
                "initial_cash": 75000.0,
                "bucket": [{"symbol": "TCS.NS", "target_pct": 100.0}],
                "allocation_method": "CUSTOM",
            },
        )
        assert res_create2.status_code == 201
        p2_id = res_create2.get_json()["data"]["id"]
        assert p2_id != p1_id
        assert res_create2.get_json()["data"]["user_id"] == "user_2"

        # Rebalance User 1's Alpha Fund so User 1 generates trades, while User 2 & 3 do not
        res_reb1 = c.post(
            f"/api/v1/trading/portfolios/{p1_id}/rebalance",
            headers=_auth_headers("user_1", "user_1@example.com"),
            json={"mode": "TARGET"},
        )
        assert res_reb1.status_code == 200

        # 4. Verify each user lists ONLY their own user-created portfolios (no auto-created 'default')
        ports_1 = c.get("/api/v1/trading/portfolios", headers=_auth_headers("user_1", "user_1@example.com")).get_json()["data"]
        ports_2 = c.get("/api/v1/trading/portfolios", headers=_auth_headers("user_2", "user_2@example.com")).get_json()["data"]
        ports_3 = c.get("/api/v1/trading/portfolios", headers=_auth_headers("user_3", "user_3@example.com")).get_json()["data"]

        assert {p["name"] for p in ports_1} == {"Alpha Fund"}
        assert {p["name"] for p in ports_2} == {"Alpha Fund"}
        assert ports_3 == []
        assert all(p["user_id"] == "user_1" for p in ports_1)
        assert all(p["user_id"] == "user_2" for p in ports_2)

        trades_1 = c.get("/api/v1/trading/trades", headers=_auth_headers("user_1", "user_1@example.com")).get_json()["data"]
        trades_2 = c.get("/api/v1/trading/trades", headers=_auth_headers("user_2", "user_2@example.com")).get_json()["data"]
        trades_3 = c.get("/api/v1/trading/trades", headers=_auth_headers("user_3", "user_3@example.com")).get_json()["data"]

        assert len(trades_1) >= 1
        assert trades_2 == []
        assert trades_3 == []

        ws2 = c.get("/api/v1/trading/workspace", headers=_auth_headers("user_2", "user_2@example.com")).get_json()["data"]
        ws3 = c.get("/api/v1/trading/workspace", headers=_auth_headers("user_3", "user_3@example.com")).get_json()["data"]
        assert ws2["wallet_balance"] == 100000.0
        assert ws3["wallet_balance"] == 100000.0
        assert ws2["buckets"] == []
        assert ws3["buckets"] == []

        # 5. Cross-user access by integer portfolio ID must be denied (404)
        assert c.get(f"/api/v1/trading/portfolios/{p1_id}", headers=_auth_headers("user_2", "user_2@example.com")).status_code == 404
        assert c.get(f"/api/v1/trading/portfolios/{p1_id}/forecast", headers=_auth_headers("user_2", "user_2@example.com")).status_code == 404
        assert c.delete(f"/api/v1/trading/portfolios/{p1_id}", headers=_auth_headers("user_2", "user_2@example.com")).status_code == 400


def test_backtests_and_dashboard_summary_are_isolated_per_user(app):
    """Backtests created by user_a are invisible to user_b in list, detail, and dashboard summary."""
    app.config["API_AUTH_REQUIRED"] = True
    c = app.test_client()

    with patch.object(fb_auth, "verify_id_token", side_effect=_fake_verify):
        bt_res = c.post(
            "/api/v1/backtests?sync=true",
            headers=_auth_headers("user_a", "user_a@example.com"),
            json={
                "name": "UserA Backtest",
                "symbol": "RELIANCE.NS",
                "strategy_type": "buy_and_hold",
                "initial_capital": 100000.0,
            },
        )
        assert bt_res.status_code == 201
        bt_id = bt_res.get_json()["data"]["id"]

        # User A sees 1 backtest
        list_a = c.get("/api/v1/backtests", headers=_auth_headers("user_a", "user_a@example.com")).get_json()["data"]
        sum_a = c.get("/api/v1/dashboard/summary", headers=_auth_headers("user_a", "user_a@example.com")).get_json()["data"]
        assert len(list_a) == 1
        assert sum_a["completed_backtests_count"] == 1

        # User B sees 0 backtests and gets 404 on User A's backtest ID
        list_b = c.get("/api/v1/backtests", headers=_auth_headers("user_b", "user_b@example.com")).get_json()["data"]
        sum_b = c.get("/api/v1/dashboard/summary", headers=_auth_headers("user_b", "user_b@example.com")).get_json()["data"]
        assert list_b == []
        assert sum_b["completed_backtests_count"] == 0
        assert c.get(f"/api/v1/backtests/{bt_id}", headers=_auth_headers("user_b", "user_b@example.com")).status_code == 404


def test_default_portfolios_with_same_name_allowed_across_different_users(app):
    """Per-user unique constraint allows every user to own a 'default' portfolio cleanly."""
    with app.app_context():
        p1 = PaperPortfolio(name="default", user_id="uid_one", cash=100000.0, portfolio_value=100000.0, peak_value=100000.0)
        p2 = PaperPortfolio(name="default", user_id="uid_two", cash=100000.0, portfolio_value=100000.0, peak_value=100000.0)
        db.session.add_all([p1, p2])
        db.session.commit()

        assert p1.id != p2.id
        assert PaperPortfolio.query.filter_by(name="default").count() >= 2


def test_manual_orders_record_all_buys_sells_and_holds_per_user(app):
    """Manual BUY, SELL, and HOLD orders record every fill in SQLite and reflect in /trading/trades."""
    app.config["API_AUTH_REQUIRED"] = True
    c = app.test_client()

    with patch.object(fb_auth, "verify_id_token", side_effect=_fake_verify):
        p_res = c.post(
            "/api/v1/trading/portfolios",
            headers=_auth_headers("trader_1", "t1@example.com"),
            json={
                "name": "My Book",
                "initial_cash": 100000.0,
                "bucket": [{"symbol": "RELIANCE.NS", "target_pct": 100.0}],
                "allocation_method": "CUSTOM",
            },
        )
        assert p_res.status_code == 201
        port_id = p_res.get_json()["data"]["id"]

        # 1. Record first BUY
        b1 = c.post(
            "/api/v1/trading/orders",
            headers=_auth_headers("trader_1", "t1@example.com"),
            json={"portfolio": port_id, "symbol": "RELIANCE.NS", "action": "BUY", "quantity": 5, "price": 1500.0},
        )
        assert b1.status_code == 201

        # 2. Record second BUY on different stock
        b2 = c.post(
            "/api/v1/trading/orders",
            headers=_auth_headers("trader_1", "t1@example.com"),
            json={"portfolio": port_id, "symbol": "TCS.NS", "action": "BUY", "quantity": 2, "price": 3000.0},
        )
        assert b2.status_code == 201

        # 3. Record partial SELL with profit
        s1 = c.post(
            "/api/v1/trading/orders",
            headers=_auth_headers("trader_1", "t1@example.com"),
            json={"portfolio": port_id, "symbol": "RELIANCE.NS", "action": "SELL", "quantity": 3, "price": 1600.0},
        )
        assert s1.status_code == 201
        assert s1.get_json()["data"]["trade"]["realized_pnl"] > 0

        # 4. Record HOLD audit entry
        h1 = c.post(
            "/api/v1/trading/orders",
            headers=_auth_headers("trader_1", "t1@example.com"),
            json={"portfolio": port_id, "symbol": "INFY.NS", "action": "HOLD", "quantity": 0, "price": 1500.0},
        )
        assert h1.status_code == 201

        # 5. Reject SELL exceeding held shares
        bad_sell = c.post(
            "/api/v1/trading/orders",
            headers=_auth_headers("trader_1", "t1@example.com"),
            json={"portfolio": port_id, "symbol": "RELIANCE.NS", "action": "SELL", "quantity": 10, "price": 1600.0},
        )
        assert bad_sell.status_code == 400

        # 6. Verify all 4 fills appear in /trading/trades for trader_1 and none for trader_2
        t1_list = c.get("/api/v1/trading/trades?limit=500", headers=_auth_headers("trader_1", "t1@example.com")).get_json()["data"]
        t2_list = c.get("/api/v1/trading/trades?limit=500", headers=_auth_headers("trader_2", "t2@example.com")).get_json()["data"]
        assert [(t["action"], t["symbol"], t["quantity"]) for t in t1_list] == [
            ("HOLD", "INFY.NS", 0.0),
            ("SELL", "RELIANCE.NS", 3.0),
            ("BUY", "TCS.NS", 2.0),
            ("BUY", "RELIANCE.NS", 5.0),
        ]
        assert t2_list == []
