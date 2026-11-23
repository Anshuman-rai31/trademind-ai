"""Tests for the Gymnasium trading environment."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.env.fees import TransactionCostModel
from trademind.env.rewards import LogReturnReward
from trademind.env.trading_env import TradingEnv


@pytest.fixture
def env_data() -> tuple[pd.DataFrame, pd.Series]:
    bars = generate_synthetic_candles("T", n_bars=200, seed=3)
    fm = FeatureEngineer().transform(bars, include_target=False)
    prices = bars["close"].reindex(fm.features.index)
    return fm.features, prices


class TestTradingEnv:
    def test_observation_shape(self, env_data) -> None:
        features, prices = env_data
        env = TradingEnv(features, prices, TransactionCostModel(0.001, 0.0005))
        obs, info = env.reset()
        n_features = features.shape[1]
        expected = env.lookback_window * n_features + 1
        assert obs.shape == (expected,)
        assert obs.dtype == np.float32

    def test_step_returns_tuple(self, env_data) -> None:
        features, prices = env_data
        env = TradingEnv(features, prices, TransactionCostModel(0.001, 0.0005))
        env.reset()
        action = np.array([0.5], dtype=np.float32)
        obs, reward, terminated, truncated, info = env.step(action)
        assert isinstance(reward, float)
        assert isinstance(terminated, bool)
        assert isinstance(truncated, bool)
        assert "portfolio_value" in info

    def test_action_space_clipping(self, env_data) -> None:
        features, prices = env_data
        env = TradingEnv(features, prices, TransactionCostModel(0.001, 0.0005))
        env.reset()
        # Out-of-bound action should be clipped by the env logic.
        obs, reward, terminated, truncated, info = env.step(np.array([5.0], dtype=np.float32))
        assert not np.isnan(reward)

    def test_equity_curve_populated(self, env_data) -> None:
        features, prices = env_data
        env = TradingEnv(features, prices, TransactionCostModel(0.001, 0.0005))
        env.reset()
        for _ in range(10):
            obs, reward, terminated, truncated, info = env.step(np.array([0.0], dtype=np.float32))
            if terminated:
                break
        assert len(env.equity_curve) > 0

    def test_terminates_at_end(self, env_data) -> None:
        features, prices = env_data
        env = TradingEnv(features, prices, TransactionCostModel(0.001, 0.0005))
        env.reset()
        terminated = False
        steps = 0
        while not terminated and steps < len(prices) + 5:
            _, _, terminated, truncated, _ = env.step(np.array([0.0], dtype=np.float32))
            steps += 1
        assert terminated or truncated

    def test_no_lookahead_observation(self) -> None:
        """Reset observation uses only the first lookback window of features."""
        bars = generate_synthetic_candles("T", n_bars=150, seed=5)
        fm = FeatureEngineer().transform(bars, include_target=False)
        prices = bars["close"].reindex(fm.features.index)

        # Shared normalisation stats (computed from the full dataset, as in production).
        shared_mean = fm.features.mean()
        shared_std = fm.features.std()

        full_env = TradingEnv(
            fm.features, prices, TransactionCostModel(0.001, 0.0005),
            lookback_window=20,
            normalize_mean=shared_mean,
            normalize_std=shared_std,
        )
        # Truncate to exactly the first lookback_window+1 bars.
        trunc_idx = full_env.lookback_window + 1
        trunc_fm = fm.features.iloc[:trunc_idx]
        trunc_prices = prices.iloc[:trunc_idx]
        trunc_env = TradingEnv(
            trunc_fm, trunc_prices, TransactionCostModel(0.001, 0.0005),
            lookback_window=20,
            normalize_mean=shared_mean,
            normalize_std=shared_std,
        )
        obs_full, _ = full_env.reset()
        obs_trunc, _ = trunc_env.reset()
        np.testing.assert_allclose(obs_full, obs_trunc)

    def test_step_before_reset_raises(self, env_data) -> None:
        features, prices = env_data
        env = TradingEnv(features, prices, TransactionCostModel(0.001, 0.0005))
        with pytest.raises(RuntimeError):
            env.step(np.array([0.0], dtype=np.float32))

    def test_insufficient_bars_raises(self) -> None:
        bars = generate_synthetic_candles("T", n_bars=150, seed=5)
        fm = FeatureEngineer().transform(bars, include_target=False)
        prices = bars["close"].reindex(fm.features.index)
        with pytest.raises(ValueError):
            TradingEnv(fm.features, prices, TransactionCostModel(0.001, 0.0005),
                       lookback_window=len(fm.features))

    def test_reward_net_of_costs(self, env_data) -> None:
        """A trade incurs costs, so a no-price-move bar should reduce value."""
        features, prices = env_data
        # Build an env with deterministic flat prices after the first bar.
        flat_prices = pd.Series(
            [100.0] * len(prices), index=prices.index, dtype=float
        )
        env = TradingEnv(features, flat_prices, TransactionCostModel(0.01, 0.01))
        env.reset()
        before = env.portfolio.value({"T": 100.0})
        env.step(np.array([1.0], dtype=np.float32))  # go fully long (triggers trade + costs)
        after = env.portfolio.value({"T": 100.0})
        assert after < before  # costs reduced the portfolio value
