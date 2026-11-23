"""Tests for the FastAPI application (lightweight endpoints)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from trademind.api.main import app
from trademind.db.database import init_db

client = TestClient(app)


class TestMeta:
    def test_health(self) -> None:
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestDataRoutes:
    def test_ingest_synthetic(self) -> None:
        resp = client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "APITEST", "n_bars": 300, "seed": 42},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["symbol"] == "APITEST"
        assert data["rows_ingested"] == 300

    def test_list_symbols_contains_apitest(self) -> None:
        client.post("/api/data/ingest/synthetic", json={"symbol": "APITEST", "n_bars": 100})
        resp = client.get("/api/data/symbols")
        assert resp.status_code == 200
        assert "APITEST" in resp.json()["symbols"]

    def test_get_symbol_data(self) -> None:
        client.post("/api/data/ingest/synthetic", json={"symbol": "APITEST", "n_bars": 100})
        resp = client.get("/api/data/APITEST?limit=10")
        assert resp.status_code == 200
        candles = resp.json()
        assert len(candles) == 10
        assert "close" in candles[0]

    def test_get_missing_symbol_404(self) -> None:
        resp = client.get("/api/data/NOPE")
        assert resp.status_code == 404


class TestBacktestRoute:
    def test_backtest_run(self) -> None:
        # Ensure data exists for a fresh symbol.
        client.post("/api/data/ingest/synthetic", json={"symbol": "BTAPI", "n_bars": 400, "seed": 5})
        resp = client.post(
            "/api/backtest/run",
            json={
                "agent_type": "ppo",
                "symbol": "BTAPI",
                "total_timesteps": 512,
                "model_name": "api_bt",
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["symbol"] == "BTAPI"
        assert "equity_curve" in data
        assert "metrics" in data

    def test_backtest_missing_symbol_404(self) -> None:
        resp = client.post(
            "/api/backtest/run",
            json={"agent_type": "ppo", "symbol": "NOPE", "total_timesteps": 64, "model_name": "x"},
        )
        assert resp.status_code == 404
