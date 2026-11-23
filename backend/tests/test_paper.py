"""Tests for the paper-trading engine."""

from __future__ import annotations

import pandas as pd
import pytest

from trademind.agents.trainer import TrainConfig, Trainer
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.paper.trader import PaperTrader, PaperTraderConfig


@pytest.fixture
def trained_model(tmp_path) -> tuple[str, pd.Series, pd.Series]:
    """Train a tiny model and return (model_path, normalize_mean, normalize_std)."""
    bars = generate_synthetic_candles("T", n_bars=200, seed=8)
    fm = FeatureEngineer().transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)
    split_idx = int(len(features) * 0.7)
    train_f = features.iloc[:split_idx]
    train_p = prices.iloc[:split_idx]
    val_f = features.iloc[split_idx:]
    val_p = prices.iloc[split_idx:]
    trainer = Trainer(model_dir=tmp_path)
    config = TrainConfig(
        agent_type="ppo",
        total_timesteps=512,
        model_name="paper_test",
        hyperparams={"n_steps": 256, "batch_size": 64, "n_epochs": 2},
    )
    result = trainer.train(train_f, train_p, val_f, val_p, config, "T")
    return result.model_path, train_f.mean(), train_f.std()


class TestPaperTrader:
    def test_run_returns_states(self, trained_model, session) -> None:
        model_path, mean, std = trained_model
        bars = generate_synthetic_candles("T", n_bars=200, seed=8)
        fm = FeatureEngineer().transform(bars, include_target=False)
        features = fm.features
        prices = bars["close"].reindex(features.index)
        # Use the last 20% for paper trading.
        paper_f = features.iloc[int(len(features) * 0.8):]
        paper_p = prices.iloc[int(len(prices) * 0.8):]
        trader = PaperTrader(
            model_path=model_path,
            normalize_mean=mean,
            normalize_std=std,
            session=session,
            config=PaperTraderConfig(model_name="paper_test", symbol="T"),
        )
        states = trader.run(paper_f, paper_p)
        assert len(states) > 0
        assert all(s.portfolio_value > 0 for s in states)

    def test_status(self, trained_model, session) -> None:
        model_path, mean, std = trained_model
        bars = generate_synthetic_candles("T", n_bars=200, seed=8)
        fm = FeatureEngineer().transform(bars, include_target=False)
        features = fm.features
        prices = bars["close"].reindex(features.index)
        paper_f = features.iloc[int(len(features) * 0.8):]
        paper_p = prices.iloc[int(len(prices) * 0.8):]
        trader = PaperTrader(
            model_path=model_path,
            normalize_mean=mean,
            normalize_std=std,
            session=session,
            config=PaperTraderConfig(model_name="paper_test2", symbol="T"),
        )
        trader.run(paper_f, paper_p)
        status = trader.status()
        assert status["status"] == "completed"
        assert status["portfolio_value"] > 0
