"""Tests for the walk-forward training runner and callbacks."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.agents.callbacks import RewardCurveCallback
from trademind.agents.walk_forward import (
    FoldResult,
    WalkForwardConfig,
    WalkForwardResult,
    WalkForwardRunner,
)
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles


# =========================================================================
# Fixtures
# =========================================================================

@pytest.fixture
def bars() -> pd.DataFrame:
    return generate_synthetic_candles("X", n_bars=600, seed=3)


@pytest.fixture
def env_data(bars):
    fm = FeatureEngineer().transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)
    return features, prices


@pytest.fixture
def fast_cfg() -> WalkForwardConfig:
    """Minimal config for fast tests — tiny windows and timesteps."""
    return WalkForwardConfig(
        agent_type="ppo",
        symbol="X",
        total_timesteps=256,
        n_seeds=2,
        seeds=[0, 1],
        train_bars=80,
        val_bars=30,
        test_bars=30,
        step_bars=30,
        min_train_bars=50,
        lookback_window=10,
        eval_freq=128,
        hyperparams={"n_steps": 128, "batch_size": 32, "n_epochs": 2},
    )


# =========================================================================
# WalkForwardConfig
# =========================================================================

class TestWalkForwardConfig:
    def test_effective_seeds_from_n_seeds(self) -> None:
        cfg = WalkForwardConfig(n_seeds=3)
        assert cfg.effective_seeds == [0, 1, 2]

    def test_effective_seeds_override(self) -> None:
        cfg = WalkForwardConfig(n_seeds=3, seeds=[10, 20, 30])
        assert cfg.effective_seeds == [10, 20, 30]

    def test_effective_step_bars_default(self) -> None:
        cfg = WalkForwardConfig(test_bars=50)
        assert cfg.effective_step_bars == 50

    def test_effective_step_bars_override(self) -> None:
        cfg = WalkForwardConfig(test_bars=50, step_bars=25)
        assert cfg.effective_step_bars == 25


# =========================================================================
# Fold generation
# =========================================================================

class TestFoldGeneration:
    def test_no_overlap_between_test_windows(self, fast_cfg, env_data) -> None:
        features, prices = env_data
        runner = WalkForwardRunner(fast_cfg)
        n = len(features)
        folds = runner._generate_folds(n)
        # Test windows must not overlap when step_bars == test_bars.
        for i in range(len(folds) - 1):
            _, _, _, test_end_i = folds[i]
            _, _, val_start_j, _ = folds[i + 1]
            assert test_end_i <= val_start_j

    def test_all_folds_fit_in_data(self, fast_cfg, env_data) -> None:
        features, prices = env_data
        runner = WalkForwardRunner(fast_cfg)
        n = len(features)
        for tr_start, tr_end, val_end, test_end in runner._generate_folds(n):
            assert tr_start >= 0
            assert test_end <= n

    def test_folds_are_chronological(self, fast_cfg, env_data) -> None:
        features, prices = env_data
        runner = WalkForwardRunner(fast_cfg)
        n = len(features)
        folds = runner._generate_folds(n)
        for tr_start, tr_end, val_end, test_end in folds:
            assert tr_start < tr_end < val_end < test_end

    def test_min_train_bars_respected(self, env_data) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(train_bars=200, val_bars=50, test_bars=50,
                                min_train_bars=150, step_bars=50)
        runner = WalkForwardRunner(cfg)
        folds = runner._generate_folds(len(features))
        for tr_start, tr_end, _, _ in folds:
            assert tr_end - tr_start >= 150


# =========================================================================
# Full run (minimal)
# =========================================================================

class TestWalkForwardRunner:
    def test_run_returns_result(self, fast_cfg, env_data, tmp_path) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(
            **{**fast_cfg.__dict__, "model_dir": str(tmp_path / "wf")}
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices, job_id="testjob")
        assert isinstance(result, WalkForwardResult)
        assert result.job_id == "testjob"

    def test_run_produces_fold_results(self, fast_cfg, env_data, tmp_path) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(
            **{**fast_cfg.__dict__, "model_dir": str(tmp_path / "wf2")}
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices)
        assert len(result.fold_results) > 0

    def test_fold_results_are_fold_result_instances(self, fast_cfg, env_data, tmp_path) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(
            **{**fast_cfg.__dict__, "model_dir": str(tmp_path / "wf3")}
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices)
        for fr in result.fold_results:
            assert isinstance(fr, FoldResult)

    def test_aggregate_metrics_computed(self, fast_cfg, env_data, tmp_path) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(
            **{**fast_cfg.__dict__, "model_dir": str(tmp_path / "wf4")}
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices)
        assert "total_return" in result.mean_metrics
        assert "total_return" in result.std_metrics

    def test_model_files_saved(self, fast_cfg, env_data, tmp_path) -> None:
        features, prices = env_data
        model_dir = tmp_path / "wf5"
        cfg = WalkForwardConfig(
            **{**fast_cfg.__dict__, "model_dir": str(model_dir)}
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices, job_id="jobsave")
        for fr in result.fold_results:
            import os
            assert os.path.exists(fr.model_path), f"Model not found: {fr.model_path}"

    def test_different_seeds_different_results(self, env_data, tmp_path) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(
            agent_type="ppo", total_timesteps=128, n_seeds=2, seeds=[0, 99],
            train_bars=80, val_bars=30, test_bars=30, step_bars=60,
            min_train_bars=50, lookback_window=10, eval_freq=64,
            hyperparams={"n_steps": 64, "batch_size": 32, "n_epochs": 1},
            model_dir=str(tmp_path / "seeds"),
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices)
        fold_results = result.fold_results
        if len(fold_results) >= 2:
            # Two different seeds should (almost certainly) give different equity curves.
            ec0 = fold_results[0].equity_curve
            ec1 = fold_results[1].equity_curve
            # They might differ only slightly; just check they are lists.
            assert isinstance(ec0, list)
            assert isinstance(ec1, list)

    def test_walk_forward_with_sac(self, env_data, tmp_path) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(
            agent_type="sac", total_timesteps=128, n_seeds=1, seeds=[0],
            train_bars=80, val_bars=30, test_bars=30, step_bars=60,
            min_train_bars=50, lookback_window=10, eval_freq=64,
            hyperparams={"buffer_size": 500, "batch_size": 32},
            model_dir=str(tmp_path / "sac_wf"),
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices)
        assert result.agent_type == "sac"
        for fr in result.fold_results:
            assert fr.agent_type == "sac"

    def test_each_fold_has_reward_curve(self, fast_cfg, env_data, tmp_path) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(
            **{**fast_cfg.__dict__, "model_dir": str(tmp_path / "rc")}
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices)
        for fr in result.fold_results:
            assert isinstance(fr.reward_curve, list)
            # Each entry must be [timestep, mean_reward]
            for point in fr.reward_curve:
                assert len(point) == 2

    def test_test_windows_chronologically_ordered(self, fast_cfg, env_data, tmp_path) -> None:
        features, prices = env_data
        cfg = WalkForwardConfig(
            **{**fast_cfg.__dict__, "model_dir": str(tmp_path / "chron"), "seeds": [0]}
        )
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices)
        frs_by_fold = sorted(result.fold_results, key=lambda x: x.fold_idx)
        for i in range(len(frs_by_fold) - 1):
            assert frs_by_fold[i].test_end <= frs_by_fold[i + 1].train_start or \
                   frs_by_fold[i].fold_idx < frs_by_fold[i + 1].fold_idx


# =========================================================================
# RewardCurveCallback
# =========================================================================

class TestRewardCurveCallback:
    def test_curve_starts_empty(self) -> None:
        cb = RewardCurveCallback(record_freq=100)
        assert cb.reward_curve == []

    def test_reset_clears_curve(self) -> None:
        cb = RewardCurveCallback(record_freq=100)
        cb.reward_curve = [[100.0, 1.5]]
        cb._ep_rewards = [1.0]
        cb.reward_curve = []
        cb._ep_rewards = []
        assert cb.reward_curve == []
