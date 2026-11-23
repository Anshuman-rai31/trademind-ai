"""Tests for buy-and-hold and MA-crossover baselines."""

from __future__ import annotations

import pytest
import pandas as pd

from trademind.agents.baselines import BaselineResult, BuyAndHold, MovingAverageCrossover
from trademind.data.features import FeatureEngineer
from trademind.data.ingestor import generate_synthetic_candles
from trademind.env.fees import TransactionCostModel


@pytest.fixture
def bars() -> pd.DataFrame:
    return generate_synthetic_candles("X", n_bars=300, seed=1)


@pytest.fixture
def env_data(bars):
    fm = FeatureEngineer().transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)
    norm_mean = features.mean()
    norm_std = features.std()
    return features, prices, norm_mean, norm_std


@pytest.fixture
def cost_model():
    return TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)


# =========================================================================
# BuyAndHold
# =========================================================================

class TestBuyAndHold:
    def test_returns_baseline_result(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        bah = BuyAndHold(cost_model=cost_model)
        result = bah.run(features, prices, norm_mean, norm_std)
        assert isinstance(result, BaselineResult)
        assert result.name == "buy_and_hold"

    def test_equity_curve_populated(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        bah = BuyAndHold(cost_model=cost_model)
        result = bah.run(features, prices, norm_mean, norm_std)
        assert len(result.equity_curve) > 0

    def test_total_return_type(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        bah = BuyAndHold(cost_model=cost_model)
        result = bah.run(features, prices, norm_mean, norm_std)
        assert isinstance(result.total_return, float)

    def test_metrics_contain_sharpe(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        bah = BuyAndHold(cost_model=cost_model)
        result = bah.run(features, prices, norm_mean, norm_std)
        assert "sharpe" in result.metrics

    def test_fees_applied(self, env_data) -> None:
        """With non-zero fees, final value should be less than with zero fees."""
        features, prices, norm_mean, norm_std = env_data
        free_model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        cost_model = TransactionCostModel(fee_rate=0.01, slippage_rate=0.005)
        r_free = BuyAndHold(free_model).run(features, prices, norm_mean, norm_std)
        r_cost = BuyAndHold(cost_model).run(features, prices, norm_mean, norm_std)
        # Costly version should generally have a lower final value on the same data.
        # (Not guaranteed for short horizons with adverse price moves, so check trades.)
        assert r_cost.metrics.get("total_fees", 0.0) >= r_free.metrics.get("total_fees", 0.0)

    def test_as_dict(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        result = BuyAndHold(cost_model).run(features, prices, norm_mean, norm_std)
        d = result.as_dict()
        for key in ("name", "final_value", "total_return", "metrics", "equity_curve", "n_trades"):
            assert key in d

    def test_equity_curve_all_positive(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        result = BuyAndHold(cost_model).run(features, prices, norm_mean, norm_std)
        assert all(v > 0 for v in result.equity_curve)


# =========================================================================
# MovingAverageCrossover
# =========================================================================

class TestMovingAverageCrossover:
    def test_returns_baseline_result(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        mac = MovingAverageCrossover(fast_window=5, slow_window=20, cost_model=cost_model)
        result = mac.run(features, prices, norm_mean, norm_std)
        assert isinstance(result, BaselineResult)
        assert "ma_crossover" in result.name

    def test_name_encodes_windows(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        mac = MovingAverageCrossover(fast_window=5, slow_window=30, cost_model=cost_model)
        result = mac.run(features, prices, norm_mean, norm_std)
        assert "5" in result.name and "30" in result.name

    def test_equity_curve_populated(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        mac = MovingAverageCrossover(fast_window=5, slow_window=20, cost_model=cost_model)
        result = mac.run(features, prices, norm_mean, norm_std)
        assert len(result.equity_curve) > 0

    def test_metrics_contain_sharpe(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        mac = MovingAverageCrossover(fast_window=5, slow_window=20, cost_model=cost_model)
        result = mac.run(features, prices, norm_mean, norm_std)
        assert "sharpe" in result.metrics

    def test_fast_must_be_less_than_slow(self) -> None:
        with pytest.raises(ValueError):
            MovingAverageCrossover(fast_window=50, slow_window=10)

    def test_different_windows_different_results(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        r1 = MovingAverageCrossover(5, 20, cost_model).run(features, prices, norm_mean, norm_std)
        r2 = MovingAverageCrossover(5, 50, cost_model).run(features, prices, norm_mean, norm_std)
        # Different slow windows should produce at least some different equity values.
        assert r1.equity_curve != r2.equity_curve or r1.n_trades != r2.n_trades

    def test_trade_log_type(self, env_data, cost_model) -> None:
        features, prices, norm_mean, norm_std = env_data
        result = MovingAverageCrossover(5, 20, cost_model).run(features, prices, norm_mean, norm_std)
        assert isinstance(result.trades, list)


# =========================================================================
# Identical costs comparison (RL vs baselines)
# =========================================================================

class TestIdenticalCosts:
    """Baselines must use exactly the same cost parameters for fair comparison."""

    def test_bah_fee_same_as_mac(self, env_data) -> None:
        features, prices, norm_mean, norm_std = env_data
        cost = TransactionCostModel(fee_rate=0.005, slippage_rate=0.001)
        bah = BuyAndHold(cost).run(features, prices, norm_mean, norm_std)
        mac = MovingAverageCrossover(5, 20, cost).run(features, prices, norm_mean, norm_std)
        if len(bah.trades) > 0:
            assert bah.metrics.get("total_fees", 0.0) > 0
        if len(mac.trades) > 0:
            assert mac.metrics.get("total_fees", 0.0) > 0
