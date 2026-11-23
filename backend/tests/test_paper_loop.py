"""Tests for the paper-trading loop, simulated broker, and API toggle."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import pytest

from trademind.agents.trainer import TrainConfig, Trainer
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.data.models import SplitConfig
from trademind.data.splitter import DataSplitter
from trademind.env.fees import TransactionCostModel
from trademind.env.portfolio import Portfolio
from trademind.paper.broker import FillResult, SimulatedBroker
from trademind.paper.loop import PaperLoopConfig, PaperTradingLoop, PaperTickResult
from trademind.risk.overlay import RiskOverlay, RiskOverlayConfig


# =========================================================================
# Fixtures
# =========================================================================

@pytest.fixture
def trained_model(tmp_path):
    """Train a tiny PPO model for paper-trading tests."""
    bars = generate_synthetic_candles("PAPER", n_bars=200, seed=1)
    fm = FeatureEngineer().transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)
    splitter = DataSplitter(SplitConfig(0.7, 0.15, 0.15))
    split = splitter.split(features)
    train_p = prices.reindex(split.train.index).dropna()
    val_p = prices.reindex(split.validation.index).dropna()
    train_f = split.train.loc[train_p.index]
    val_f = split.validation.loc[val_p.index]

    trainer = Trainer(model_dir=tmp_path)
    config = TrainConfig(
        agent_type="ppo", total_timesteps=512, model_name="paper_loop_test",
        hyperparams={"n_steps": 256, "batch_size": 64, "n_epochs": 2},
    )
    result = trainer.train(train_f, train_p, val_f, val_p, config, "PAPER")
    return result.model_path, train_f.mean(), train_f.std()


@pytest.fixture
def populated_session(session):
    """Ingest synthetic data for the paper symbol."""
    from trademind.data.ingestor import Ingestor
    bars = generate_synthetic_candles("PAPER", n_bars=200, seed=1)
    Ingestor(session).ingest_dataframe(bars, "PAPER")
    return session


# =========================================================================
# SimulatedBroker
# =========================================================================

class TestSimulatedBroker:
    def test_fill_buy(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        broker = SimulatedBroker(pf, TransactionCostModel(0.001, 0.0005))
        fill = broker.fill("AAPL", 0.5, 100.0)
        assert fill.filled
        assert fill.side == "buy"
        assert fill.quantity > 0
        assert fill.execution_price > 100.0  # slippage makes it higher
        assert fill.fee > 0
        assert fill.portfolio_value_after < 100_000.0  # fee reduces value

    def test_fill_hold_when_target_equals_current(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        broker = SimulatedBroker(pf, TransactionCostModel(0.001, 0.0005))
        # First fill to establish a position.
        broker.fill("AAPL", 0.5, 100.0)
        # Second fill to the same target → should not trade.
        fill = broker.fill("AAPL", pf.weight("AAPL", {"AAPL": 100.0}), 100.0)
        assert not fill.filled or abs(fill.quantity) < 1e-6

    def test_fill_sell(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        broker = SimulatedBroker(pf, TransactionCostModel(0.001, 0.0005))
        broker.fill("AAPL", 0.8, 100.0)  # buy
        fill = broker.fill("AAPL", 0.0, 100.0)  # sell to flat
        assert fill.filled
        assert fill.side == "sell"

    def test_fill_returns_fill_result(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        broker = SimulatedBroker(pf, TransactionCostModel(0.001, 0.0005))
        fill = broker.fill("AAPL", 0.3, 100.0)
        assert isinstance(fill, FillResult)
        assert fill.symbol == "AAPL"

    def test_fill_no_trade_when_zero_target_and_flat(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        broker = SimulatedBroker(pf, TransactionCostModel(0.001, 0.0005))
        fill = broker.fill("AAPL", 0.0, 100.0)
        assert not fill.filled


# =========================================================================
# PaperTradingLoop — synchronous ticks (no scheduler thread)
# =========================================================================

class TestPaperTradingLoopTicks:
    def test_run_ticks_returns_results(self, populated_session, trained_model) -> None:
        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(
            model_name="paper_loop_test",
            symbol="PAPER",
            initial_capital=100_000.0,
            lookback_window=20,
            interval_seconds=1.0,
            use_risk_overlay=True,
            risk_config=RiskOverlayConfig(max_position_pct=0.95),
        )
        loop = PaperTradingLoop(
            model_path=model_path,
            config=config,
            session=populated_session,
            normalize_mean=norm_mean,
            normalize_std=norm_std,
        )
        results = loop.run_ticks(n_ticks=5)
        assert len(results) > 0
        for r in results:
            assert isinstance(r, PaperTickResult)
            assert r.portfolio_value > 0

    def test_tick_persists_orders(self, populated_session, trained_model) -> None:
        from trademind.db.schema import PaperTrade

        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(
            model_name="paper_loop_test",
            symbol="PAPER",
            use_risk_overlay=True,
        )
        loop = PaperTradingLoop(
            model_path=model_path, config=config, session=populated_session,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        loop.run_ticks(n_ticks=5)

        # Check orders persisted.
        trades = populated_session.query(PaperTrade).filter(
            PaperTrade.session_id == loop._db_session.id
        ).all()
        # Some ticks may produce trades.
        for t in trades:
            assert t.simulated == 1
            assert t.symbol == "PAPER"

    def test_tick_persists_snapshots(self, populated_session, trained_model) -> None:
        from trademind.db.schema import PortfolioSnapshot

        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(
            model_name="paper_loop_test",
            symbol="PAPER",
            use_risk_overlay=True,
        )
        loop = PaperTradingLoop(
            model_path=model_path, config=config, session=populated_session,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        results = loop.run_ticks(n_ticks=5)

        snapshots = populated_session.query(PortfolioSnapshot).filter(
            PortfolioSnapshot.session_id == loop._db_session.id
        ).all()
        assert len(snapshots) == len(results)
        for s in snapshots:
            assert s.simulated == 1
            assert s.portfolio_value > 0

    def test_session_marked_simulated(self, populated_session, trained_model) -> None:
        from trademind.db.schema import PaperTradeSession

        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(model_name="paper_loop_test", symbol="PAPER")
        loop = PaperTradingLoop(
            model_path=model_path, config=config, session=populated_session,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        loop.run_ticks(n_ticks=3)
        assert loop._db_session is not None
        assert loop._db_session.simulated == 1

    def test_risk_overlay_applied(self, populated_session, trained_model) -> None:
        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(
            model_name="paper_loop_test",
            symbol="PAPER",
            use_risk_overlay=True,
            risk_config=RiskOverlayConfig(max_position_pct=0.3, drawdown_threshold=0.05,
                                           halt_threshold=0.15),
        )
        loop = PaperTradingLoop(
            model_path=model_path, config=config, session=populated_session,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        results = loop.run_ticks(n_ticks=5)
        # Every tick should have a risk_action.
        for r in results:
            assert r.risk_action in ("passthrough", "clipped", "rescaled", "de_risked", "halted")

    def test_no_overlay_mode(self, populated_session, trained_model) -> None:
        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(
            model_name="paper_loop_test",
            symbol="PAPER",
            use_risk_overlay=False,
        )
        loop = PaperTradingLoop(
            model_path=model_path, config=config, session=populated_session,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        results = loop.run_ticks(n_ticks=3)
        for r in results:
            assert r.risk_action == "passthrough"

    def test_status_returns_dict(self, populated_session, trained_model) -> None:
        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(model_name="paper_loop_test", symbol="PAPER")
        loop = PaperTradingLoop(
            model_path=model_path, config=config, session=populated_session,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        loop.run_ticks(n_ticks=3)
        status = loop.status()
        assert "session_id" in status
        assert "portfolio_value" in status
        assert status["simulated"] is True


# =========================================================================
# PaperTradingLoop — start/stop lifecycle
# =========================================================================

class TestPaperTradingLoopLifecycle:
    def test_start_and_stop(self, populated_session, trained_model) -> None:
        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(
            model_name="paper_loop_test",
            symbol="PAPER",
            interval_seconds=0.1,  # fast interval for testing
        )
        loop = PaperTradingLoop(
            model_path=model_path, config=config, session=populated_session,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        sid = loop.start()
        assert loop.is_running
        assert sid == loop.session_id

        # Let it run briefly.
        time.sleep(0.5)

        loop.stop()
        assert not loop.is_running

    def test_stop_marks_session_stopped(self, populated_session, trained_model) -> None:
        from trademind.db.schema import PaperTradeSession

        model_path, norm_mean, norm_std = trained_model
        config = PaperLoopConfig(
            model_name="paper_loop_test", symbol="PAPER", interval_seconds=0.1,
        )
        loop = PaperTradingLoop(
            model_path=model_path, config=config, session=populated_session,
            normalize_mean=norm_mean, normalize_std=norm_std,
        )
        loop.start()
        time.sleep(0.3)
        loop.stop()

        assert loop._db_session is not None
        assert loop._db_session.status == "stopped"


# =========================================================================
# API toggle endpoint
# =========================================================================

class TestPaperToggleAPI:
    def test_missing_model_404(self) -> None:
        from fastapi.testclient import TestClient
        from trademind.api.main import app
        client = TestClient(app)
        resp = client.post("/paper/toggle", json={"model_name": "no_such_model"})
        assert resp.status_code == 404

    def test_missing_symbol_404(self) -> None:
        from fastapi.testclient import TestClient
        from trademind.api.main import app
        client = TestClient(app)
        # First ingest data and train a model so the model exists.
        client.post("/api/data/ingest/synthetic",
                     json={"symbol": "PTGL", "n_bars": 200, "seed": 5})
        client.post("/api/agents/train", json={
            "agent_type": "ppo", "symbol": "PTGL",
            "total_timesteps": 256, "model_name": "ptgl_model",
            "train_ratio": 0.6, "validation_ratio": 0.2, "test_ratio": 0.2,
        })
        # Toggle with a different symbol that has no data.
        resp = client.post("/paper/toggle",
                            json={"model_name": "ptgl_model", "symbol": "NODATA"})
        assert resp.status_code == 404

    def test_toggle_starts_loop(self) -> None:
        from fastapi.testclient import TestClient
        from trademind.api.main import app
        from trademind.paper.loop import _active_loops
        client = TestClient(app)

        # Ensure data and model exist.
        client.post("/api/data/ingest/synthetic",
                     json={"symbol": "PTOG", "n_bars": 200, "seed": 7})
        client.post("/api/agents/train", json={
            "agent_type": "ppo", "symbol": "PTOG",
            "total_timesteps": 256, "model_name": "ptog_model",
            "train_ratio": 0.6, "validation_ratio": 0.2, "test_ratio": 0.2,
        })

        resp = client.post("/paper/toggle",
                            json={"model_name": "ptog_model", "symbol": "PTOG",
                                  "interval_seconds": 0.1})
        assert resp.status_code == 200, resp.text
        data = resp.json()
        assert data["action"] == "started"
        assert data["status"] == "running"

        # Let it tick once.
        time.sleep(0.5)

        # Stop it.
        resp2 = client.post("/paper/toggle",
                             json={"model_name": "ptog_model", "symbol": "PTOG"})
        assert resp2.status_code == 200
        assert resp2.json()["action"] == "stopped"

    def test_toggle_status(self) -> None:
        from fastapi.testclient import TestClient
        from trademind.api.main import app
        client = TestClient(app)
        resp = client.get("/paper/toggle/status")
        assert resp.status_code == 200
        data = resp.json()
        assert "status" in data
        assert data.get("simulated") is True
