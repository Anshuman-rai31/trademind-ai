"""Tests for the backtesting engine (end-to-end with minimal training)."""

from __future__ import annotations

import pytest

from trademind.agents.trainer import Trainer
from trademind.backtest.engine import BacktestConfig, BacktestEngine
from trademind.backtest.report import generate_report


class TestBacktestEngine:
    def test_run_backtest(self, populated_session, tmp_path) -> None:
        trainer = Trainer(model_dir=tmp_path)
        engine = BacktestEngine(session=populated_session, trainer=trainer)
        config = BacktestConfig(
            agent_type="ppo",
            symbol="TEST",
            total_timesteps=512,
            model_name="bt_test",
        )
        # Override PPO hyperparams for fast training via the engine path.
        config = BacktestConfig(
            agent_type="ppo",
            symbol="TEST",
            total_timesteps=512,
            model_name="bt_test",
        )
        result = engine.run(config)
        assert result.session_id
        assert result.agent_type == "ppo"
        assert result.symbol == "TEST"
        assert len(result.equity_curve) > 0
        assert "total_return" in result.metrics
        assert "sharpe" in result.metrics
        assert "n_trades" in result.metrics
        assert sum(result.split_sizes) > 0

    def test_report_generation(self, populated_session, tmp_path) -> None:
        trainer = Trainer(model_dir=tmp_path)
        engine = BacktestEngine(session=populated_session, trainer=trainer)
        config = BacktestConfig(
            agent_type="ppo", symbol="TEST", total_timesteps=512, model_name="bt_report"
        )
        result = engine.run(config)
        report = generate_report(result)
        assert result.session_id in report.text
        assert "Sharpe" in report.text
        assert "Total Return" in report.text

    def test_missing_symbol_raises(self, session, tmp_path) -> None:
        trainer = Trainer(model_dir=tmp_path)
        engine = BacktestEngine(session=session, trainer=trainer)
        config = BacktestConfig(symbol="NONEXISTENT", total_timesteps=64, model_name="x")
        with pytest.raises(ValueError):
            engine.run(config)
