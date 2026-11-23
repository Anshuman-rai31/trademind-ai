"""Tests for the frontend-facing REST endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from trademind.api.main import app
from trademind.db.database import init_db

client = TestClient(app)


class TestPortfolio:
    def test_returns_schema(self) -> None:
        resp = client.get("/portfolio")
        assert resp.status_code == 200
        data = resp.json()
        assert "portfolio_value" in data
        assert "positions" in data
        assert "status" in data

    def test_idle_fallback(self) -> None:
        resp = client.get("/portfolio")
        assert resp.status_code == 200
        # At minimum returns a well-formed idle response.
        assert resp.json()["initial_capital"] > 0


class TestEquityCurve:
    def test_default_range(self) -> None:
        resp = client.get("/equity-curve")
        assert resp.status_code == 200
        data = resp.json()
        assert "points" in data
        assert isinstance(data["points"], list)

    def test_custom_range(self) -> None:
        resp = client.get("/equity-curve?range=1w")
        assert resp.status_code == 200
        data = resp.json()
        assert data["range"] == "1w"
        assert len(data["points"]) <= 5

    def test_all_range(self) -> None:
        resp = client.get("/equity-curve?range=all")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["points"]) <= 500


class TestMetrics:
    def test_returns_schema(self) -> None:
        resp = client.get("/metrics")
        assert resp.status_code == 200
        data = resp.json()
        for key in ("sharpe", "sortino", "max_drawdown", "n_trades"):
            assert key in data

    def test_mock_fallback(self) -> None:
        resp = client.get("/metrics?session_id=nonexistent-id")
        # No data → returns zero-valued mock, not a 404.
        assert resp.status_code == 200
        assert resp.json()["total_return"] == 0.0


class TestRegime:
    def test_unknown_for_missing_symbol(self) -> None:
        resp = client.get("/regime?symbol=NOPE")
        assert resp.status_code == 200
        assert resp.json()["label"] == "unknown"

    def test_returns_schema(self) -> None:
        # Ingest enough synthetic data for the detector to work.
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "REGTEST", "n_bars": 300, "seed": 7},
        )
        resp = client.get("/regime?symbol=REGTEST")
        assert resp.status_code == 200
        data = resp.json()
        assert data["symbol"] == "REGTEST"
        assert data["label"] in (
            "bull_low_vol", "bull_high_vol", "bear_low_vol", "bear_high_vol", "unknown"
        )
        assert 0.0 <= data["confidence"] <= 1.0


class TestAgent:
    def test_idle_fallback(self) -> None:
        resp = client.get("/agent")
        assert resp.status_code == 200
        data = resp.json()
        assert "agent_type" in data
        assert "status" in data


class TestTrades:
    def test_returns_list(self) -> None:
        resp = client.get("/trades")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    def test_unknown_session_returns_empty(self) -> None:
        resp = client.get("/trades?session_id=nonexistent")
        assert resp.status_code == 200
        assert resp.json() == []


class TestBacktestEndpoints:
    def test_post_backtest_missing_symbol(self) -> None:
        resp = client.post(
            "/backtest",
            json={"symbol": "NOPE", "agent_type": "ppo",
                  "total_timesteps": 64, "model_name": "x"},
        )
        assert resp.status_code == 404

    def test_get_backtest_missing_id(self) -> None:
        resp = client.get("/backtest/nonexistent-id")
        assert resp.status_code == 404

    def test_post_and_get_backtest(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "BTFE", "n_bars": 400, "seed": 10},
        )
        resp = client.post(
            "/backtest",
            json={
                "agent_type": "ppo",
                "symbol": "BTFE",
                "total_timesteps": 512,
                "model_name": "fe_bt",
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert "id" in data
        assert "equity_curve" in data

        # Now retrieve it by id.
        resp2 = client.get(f"/backtest/{data['id']}")
        assert resp2.status_code == 200
        assert resp2.json()["id"] == data["id"]


class TestPaperToggle:
    def test_missing_model_returns_404(self) -> None:
        resp = client.post(
            "/paper/toggle",
            json={"model_name": "no_such_model", "symbol": "AAPL"},
        )
        assert resp.status_code == 404

    def test_toggle_start_stop(self) -> None:
        """Train a tiny model then toggle it on and off."""
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "PPTGL", "n_bars": 400, "seed": 11},
        )
        # Train.
        train_resp = client.post(
            "/agent/train",
            json={
                "agent_type": "ppo",
                "symbol": "PPTGL",
                "total_timesteps": 512,
                "model_name": "tgl_model",
            },
        )
        assert train_resp.status_code == 200, train_resp.text

        # Toggle ON → starts and completes.
        on = client.post(
            "/paper/toggle",
            json={"model_name": "tgl_model", "symbol": "PPTGL"},
        )
        assert on.status_code == 200
        assert on.json()["action"] == "started"

        # Toggle again → stops the recorded running session... but since the
        # first run completes synchronously (status="completed"), a second
        # toggle will start a new session (no running session found).
        off = client.post(
            "/paper/toggle",
            json={"model_name": "tgl_model", "symbol": "PPTGL"},
        )
        assert off.status_code == 200
