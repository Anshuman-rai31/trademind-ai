"""Tests for the RL agent trainer (PPO & SAC) with minimal training."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from trademind.agents.trainer import PredictResult, TrainConfig, Trainer
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.data.models import SplitConfig
from trademind.data.splitter import DataSplitter


@pytest.fixture
def split_data() -> tuple:
    bars = generate_synthetic_candles("T", n_bars=200, seed=1)
    fm = FeatureEngineer().transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)
    splitter = DataSplitter(SplitConfig(0.7, 0.15, 0.15))
    split = splitter.split(features)
    train_p = prices.reindex(split.train.index).dropna()
    val_p = prices.reindex(split.validation.index).dropna()
    test_p = prices.reindex(split.test.index).dropna()
    return (
        split.train.loc[train_p.index], train_p,
        split.validation.loc[val_p.index], val_p,
        split.test.loc[test_p.index], test_p,
    )


class TestTrainer:
    def test_train_ppo(self, split_data, tmp_path) -> None:
        train_f, train_p, val_f, val_p, test_f, test_p = split_data
        trainer = Trainer(model_dir=tmp_path)
        config = TrainConfig(
            agent_type="ppo",
            total_timesteps=512,
            model_name="test_ppo",
            hyperparams={"n_steps": 256, "batch_size": 64, "n_epochs": 2},
        )
        result = trainer.train(train_f, train_p, val_f, val_p, config, "T")
        assert Path(result.model_path).exists()
        assert result.agent_type == "ppo"

    def test_predict_returns_result(self, split_data, tmp_path) -> None:
        train_f, train_p, val_f, val_p, test_f, test_p = split_data
        trainer = Trainer(model_dir=tmp_path)
        config = TrainConfig(
            agent_type="ppo",
            total_timesteps=512,
            model_name="test_ppo_pred",
            hyperparams={"n_steps": 256, "batch_size": 64, "n_epochs": 2},
        )
        result = trainer.train(train_f, train_p, val_f, val_p, config, "T")
        pred = trainer.predict(
            result.model_path, test_f, test_p,
            normalize_mean=train_f.mean(), normalize_std=train_f.std(), symbol="T",
        )
        assert isinstance(pred, PredictResult)
        assert len(pred.actions) > 0
        assert len(pred.equity_curve) > 0
        assert pred.final_value > 0
        assert "sharpe" in pred.metrics
        assert all(isinstance(t, dict) for t in pred.trades)

    def test_train_sac(self, split_data, tmp_path) -> None:
        train_f, train_p, val_f, val_p, test_f, test_p = split_data
        trainer = Trainer(model_dir=tmp_path)
        config = TrainConfig(
            agent_type="sac",
            total_timesteps=256,
            model_name="test_sac",
            hyperparams={"buffer_size": 1000, "batch_size": 32, "train_freq": 1},
        )
        result = trainer.train(train_f, train_p, val_f, val_p, config, "T")
        assert Path(result.model_path).exists()
        assert result.agent_type == "sac"

    def test_invalid_agent_type_raises(self, split_data, tmp_path) -> None:
        train_f, train_p, val_f, val_p, _, _ = split_data
        trainer = Trainer(model_dir=tmp_path)
        config = TrainConfig(agent_type="ppo", total_timesteps=1, model_name="x")  # type: ignore
        # Train with an invalid type via direct construction.
        from trademind.agents.trainer import TrainConfig as TC

        bad = TC(agent_type="invalid", total_timesteps=1)  # type: ignore
        with pytest.raises(ValueError):
            trainer.train(train_f, train_p, val_f, val_p, bad, "T")
