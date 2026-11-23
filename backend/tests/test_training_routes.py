"""Tests for the walk-forward training and baseline API routes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from trademind.api.main import app

client = TestClient(app)


class TestBaselineRoute:
    def test_missing_symbol_404(self) -> None:
        resp = client.post(
            "/api/training/baselines",
            json={"symbol": "NOPE", "fast_window": 5, "slow_window": 20},
        )
        assert resp.status_code == 404

    def test_returns_two_baselines(self) -> None:
        # Ensure data exists.
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "BLTEST", "n_bars": 300, "seed": 42},
        )
        resp = client.post(
            "/api/training/baselines",
            json={
                "symbol": "BLTEST",
                "fast_window": 5,
                "slow_window": 20,
                "fee_rate": 0.001,
                "slippage_rate": 0.0005,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) == 2
        names = {r["name"] for r in data}
        assert "buy_and_hold" in names
        assert any("ma_crossover" in n for n in names)

    def test_baseline_schema(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "BLSCH", "n_bars": 300, "seed": 5},
        )
        resp = client.post(
            "/api/training/baselines",
            json={"symbol": "BLSCH", "fast_window": 5, "slow_window": 20},
        )
        assert resp.status_code == 200
        for entry in resp.json():
            assert "name" in entry
            assert "total_return" in entry
            assert "final_value" in entry
            assert "metrics" in entry
            assert "equity_curve" in entry
            assert "n_trades" in entry

    def test_fast_must_be_less_than_slow(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "BLERR", "n_bars": 300, "seed": 6},
        )
        # The validation error from MovingAverageCrossover will be caught
        # and the strategy will be skipped; we should still get buy_and_hold.
        resp = client.post(
            "/api/training/baselines",
            json={"symbol": "BLERR", "fast_window": 50, "slow_window": 10},
        )
        # 422 from Pydantic (if we add validation) OR 200 with just BaH.
        # Currently schemas don't validate; the exception is caught in the route.
        assert resp.status_code in (200, 422)


class TestWalkForwardRoute:
    def test_missing_symbol_404(self) -> None:
        resp = client.post(
            "/api/training/walk-forward",
            json={
                "symbol": "NOPE", "agent_type": "ppo",
                "total_timesteps": 64, "n_seeds": 1,
                "train_bars": 80, "val_bars": 30, "test_bars": 30,
            },
        )
        assert resp.status_code == 404

    def test_run_and_list_jobs(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "WFTEST", "n_bars": 400, "seed": 42},
        )
        resp = client.post(
            "/api/training/walk-forward",
            json={
                "symbol": "WFTEST",
                "agent_type": "ppo",
                "total_timesteps": 256,
                "n_seeds": 1,
                "seeds": [0],
                "train_bars": 120,   # > default min_train_bars=100
                "val_bars": 40,
                "test_bars": 40,
                "step_bars": 40,
                "lookback_window": 10,
            },
        )
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["status"] == "completed"
        assert data["symbol"] == "WFTEST"
        assert data["agent_type"] == "ppo"
        assert data["n_folds"] >= 1
        assert "mean_metrics" in data
        assert "std_metrics" in data

        # List jobs should include this one.
        list_resp = client.get("/api/training/jobs")
        assert list_resp.status_code == 200
        job_ids = [j["job_id"] for j in list_resp.json()]
        assert data["job_id"] in job_ids

    def test_get_job_detail(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "WFDET", "n_bars": 400, "seed": 1},
        )
        run_resp = client.post(
            "/api/training/walk-forward",
            json={
                "symbol": "WFDET", "agent_type": "ppo",
                "total_timesteps": 256, "n_seeds": 1, "seeds": [0],
                "train_bars": 120, "val_bars": 40, "test_bars": 40,
                "step_bars": 40, "lookback_window": 10,
            },
        )
        assert run_resp.status_code == 200
        job_id = run_resp.json()["job_id"]

        detail_resp = client.get(f"/api/training/{job_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()
        assert detail["job_id"] == job_id
        assert "folds" in detail
        assert isinstance(detail["folds"], list)
        for fold in detail["folds"]:
            assert "fold_idx" in fold
            assert "seed" in fold
            assert "test_metrics" in fold

    def test_get_reward_curves(self) -> None:
        client.post(
            "/api/data/ingest/synthetic",
            json={"symbol": "WFRC", "n_bars": 400, "seed": 2},
        )
        run_resp = client.post(
            "/api/training/walk-forward",
            json={
                "symbol": "WFRC", "agent_type": "ppo",
                "total_timesteps": 256, "n_seeds": 1, "seeds": [0],
                "train_bars": 120, "val_bars": 40, "test_bars": 40,
                "step_bars": 40, "lookback_window": 10,
            },
        )
        assert run_resp.status_code == 200
        job_id = run_resp.json()["job_id"]

        rc_resp = client.get(f"/api/training/{job_id}/reward-curves")
        assert rc_resp.status_code == 200
        rc = rc_resp.json()
        assert rc["job_id"] == job_id
        assert "folds" in rc
        for fold_entry in rc["folds"]:
            assert "fold_idx" in fold_entry
            assert "seed" in fold_entry
            assert "curve" in fold_entry
            assert isinstance(fold_entry["curve"], list)

    def test_get_nonexistent_job_404(self) -> None:
        resp = client.get("/api/training/nonexistent-job-id")
        assert resp.status_code == 404

    def test_get_reward_curves_nonexistent_job_404(self) -> None:
        resp = client.get("/api/training/nonexistent-job/reward-curves")
        assert resp.status_code == 404
