"""Tests for the replay backtest engine."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.agents.trainer import TrainConfig, Trainer
from trademind.backtest.replay import ReplayConfig, ReplayEngine, ReplayResult
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.data.models import SplitConfig
from trademind.data.splitter import DataSplitter
from trademind.risk.overlay import RiskOverlayConfig


# =========================================================================
# Fixtures
# =========================================================================

@pytest.fixture
def trained_model(tmp_path):
    """Train a tiny PPO model to use in replay tests."""
    bars = generate_synthetic_candles("RPL", n_bars=200, seed=1)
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
        agent_type="ppo", total_timesteps=512, model_name="replay_test",
        hyperparams={"n_steps": 256, "batch_size": 64, "n_epochs": 2},
    )
    result = trainer.train(train_f, train_p, val_f, val_p, config, "RPL")
    return result.model_path, train_f.mean(), train_f.std()


@pytest.fixture
def populated_session(session):
    """Ingest synthetic data for the replay symbol."""
    from trademind.data.ingestor import Ingestor
    bars = generate_synthetic_candles("RPL", n_bars=200, seed=1)
    Ingestor(session).ingest_dataframe(bars, "RPL")
    return session


# =========================================================================
# ReplayEngine — baseline replay
# =========================================================================

class TestReplayBaseline:
    def test_buy_and_hold_no_overlay(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_name="bah_test",
            strategy_type="baseline",
            baseline_type="buy_and_hold",
            symbol="RPL",
            use_risk_overlay=False,
        )
        result = engine.run(config)
        assert isinstance(result, ReplayResult)
        assert len(result.equity_curve) > 0
        assert result.strategy_name == "bah_test"
        assert result.use_risk_overlay is False

    def test_buy_and_hold_with_overlay(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_name="bah_overlay",
            strategy_type="baseline",
            baseline_type="buy_and_hold",
            symbol="RPL",
            use_risk_overlay=True,
            risk_config=RiskOverlayConfig(max_position_pct=0.8),
        )
        result = engine.run(config)
        assert result.use_risk_overlay is True
        assert len(result.risk_summary) > 0

    def test_ma_crossover_no_overlay(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_name="mac_test",
            strategy_type="baseline",
            baseline_type="ma_crossover",
            symbol="RPL",
            use_risk_overlay=False,
            fast_window=5,
            slow_window=20,
        )
        result = engine.run(config)
        assert len(result.equity_curve) > 0
        assert "sharpe" in result.metrics

    def test_ma_crossover_with_overlay(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_name="mac_overlay",
            strategy_type="baseline",
            baseline_type="ma_crossover",
            symbol="RPL",
            use_risk_overlay=True,
            fast_window=5,
            slow_window=20,
            risk_config=RiskOverlayConfig(drawdown_threshold=0.05, halt_threshold=0.15),
        )
        result = engine.run(config)
        assert result.use_risk_overlay is True
        assert "de_risked_bars" in result.risk_summary or \
               "halted_bars" in result.risk_summary or \
               "passthrough_bars" in result.risk_summary


# =========================================================================
# ReplayEngine — agent replay
# =========================================================================

class TestReplayAgent:
    def test_agent_no_overlay(self, populated_session, trained_model) -> None:
        model_path, norm_mean, norm_std = trained_model
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_name="agent_test",
            strategy_type="agent",
            model_path=model_path,
            symbol="RPL",
            use_risk_overlay=False,
            normalize_mean=norm_mean,
            normalize_std=norm_std,
        )
        result = engine.run(config)
        assert len(result.equity_curve) > 0
        assert "sharpe" in result.metrics
        assert isinstance(result.trades, list)

    def test_agent_with_overlay(self, populated_session, trained_model) -> None:
        model_path, norm_mean, norm_std = trained_model
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_name="agent_overlay",
            strategy_type="agent",
            model_path=model_path,
            symbol="RPL",
            use_risk_overlay=True,
            risk_config=RiskOverlayConfig(max_position_pct=0.5, drawdown_threshold=0.05,
                                            halt_threshold=0.15),
            normalize_mean=norm_mean,
            normalize_std=norm_std,
        )
        result = engine.run(config)
        assert result.use_risk_overlay is True
        assert len(result.risk_summary) > 0

    def test_agent_missing_model_raises(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_type="agent",
            model_path=None,
            symbol="RPL",
        )
        with pytest.raises(ValueError, match="model_path"):
            engine.run(config)


# =========================================================================
# ReplayEngine — metrics completeness
# =========================================================================

class TestReplayMetrics:
    def test_all_required_metrics_present(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_name="metrics_test",
            strategy_type="baseline",
            baseline_type="buy_and_hold",
            symbol="RPL",
            use_risk_overlay=False,
        )
        result = engine.run(config)
        required = {
            "total_return", "sharpe", "sortino", "max_drawdown",
            "win_rate", "avg_win", "avg_loss", "turnover", "total_cost",
            "n_trades", "volatility", "calmar",
        }
        assert required.issubset(set(result.metrics.keys())), \
            f"Missing: {required - set(result.metrics.keys())}"

    def test_drawdown_series_matches_equity_length(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        result = engine.run(ReplayConfig(
            strategy_type="baseline", baseline_type="buy_and_hold",
            symbol="RPL", use_risk_overlay=False,
        ))
        assert len(result.drawdown_series) == len(result.equity_curve)

    def test_per_trade_table_structure(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        result = engine.run(ReplayConfig(
            strategy_type="baseline", baseline_type="ma_crossover",
            symbol="RPL", use_risk_overlay=False,
            fast_window=5, slow_window=20,
        ))
        for trade in result.trades:
            assert "symbol" in trade
            assert "side" in trade
            assert "shares_traded" in trade
            assert "execution_price" in trade
            assert "fee" in trade
            assert "slippage" in trade
            assert "total_cost" in trade

    def test_missing_symbol_raises(self, session) -> None:
        engine = ReplayEngine(session)
        with pytest.raises(ValueError, match="No data"):
            engine.run(ReplayConfig(symbol="NOPE"))


# =========================================================================
# ReplayEngine — persistence
# =========================================================================

class TestReplayPersistence:
    def test_run_persisted_and_retrievable(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        config = ReplayConfig(
            strategy_name="persist_test",
            strategy_type="baseline",
            baseline_type="buy_and_hold",
            symbol="RPL",
            use_risk_overlay=False,
        )
        result = engine.run(config)

        # Retrieve.
        retrieved = engine.get_run(result.run_id)
        assert retrieved is not None
        assert retrieved.run_id == result.run_id
        assert retrieved.strategy_name == "persist_test"
        assert len(retrieved.equity_curve) == len(result.equity_curve)

    def test_list_runs(self, populated_session) -> None:
        engine = ReplayEngine(populated_session)
        engine.run(ReplayConfig(strategy_name="run1", strategy_type="baseline",
                                 baseline_type="buy_and_hold", symbol="RPL"))
        engine.run(ReplayConfig(strategy_name="run2", strategy_type="baseline",
                                 baseline_type="buy_and_hold", symbol="RPL"))
        runs = engine.list_runs()
        assert len(runs) >= 2

    def test_list_runs_filtered_by_symbol(self, populated_session, session) -> None:
        from trademind.data.ingestor import Ingestor
        Ingestor(session).ingest_dataframe(
            generate_synthetic_candles("OTHER", n_bars=200, seed=2), "OTHER"
        )
        engine = ReplayEngine(session)
        engine.run(ReplayConfig(strategy_name="rpl", symbol="RPL",
                                 strategy_type="baseline", baseline_type="buy_and_hold"))
        engine.run(ReplayConfig(strategy_name="other", symbol="OTHER",
                                 strategy_type="baseline", baseline_type="buy_and_hold"))
        rpl_runs = engine.list_runs(symbol="RPL")
        assert all(r.symbol == "RPL" for r in rpl_runs)
        assert len(rpl_runs) >= 1
