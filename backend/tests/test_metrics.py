"""Tests for performance metrics."""

from __future__ import annotations

import math

import numpy as np
import pytest

from trademind.backtest.metrics import compute_metrics, compute_trade_stats


class TestComputeMetrics:
    def test_growing_equity_positive_return(self) -> None:
        equity = [100.0 * (1.01 ** i) for i in range(253)]
        m = compute_metrics(equity, bars_per_year=252)
        assert m["total_return"] > 0
        assert m["annual_return"] > 0
        assert m["max_drawdown"] == 0.0  # monotonically increasing

    def test_declining_equity_negative_return(self) -> None:
        equity = [100.0 * (0.99 ** i) for i in range(253)]
        m = compute_metrics(equity, bars_per_year=252)
        assert m["total_return"] < 0
        assert m["max_drawdown"] > 0

    def test_max_drawdown_value(self) -> None:
        equity = [100.0, 120.0, 90.0, 95.0]
        m = compute_metrics(equity, bars_per_year=252)
        # Peak 120, trough 90 -> dd = 0.25
        assert m["max_drawdown"] == pytest.approx(0.25)

    def test_empty_curve(self) -> None:
        m = compute_metrics([], bars_per_year=252)
        assert m["total_return"] == 0.0
        assert m["n_bars"] == 0.0

    def test_single_value(self) -> None:
        m = compute_metrics([100.0])
        assert m["total_return"] == 0.0
        assert m["sharpe"] == 0.0

    def test_sharpe_positive_for_steady_growth(self) -> None:
        # Constant positive log return → zero volatility, positive mean excess.
        # The Sharpe of a zero-variance positive-return series is +inf (perfect).
        returns = np.full(252, 0.001)
        equity = [100.0] + list(np.cumprod(np.exp(returns)) * 100.0)
        m = compute_metrics(equity, bars_per_year=252)
        assert m["sharpe"] > 0

    def test_calmar_is_annual_return_over_maxdd(self) -> None:
        equity = [100.0, 120.0, 90.0, 110.0]
        m = compute_metrics(equity, bars_per_year=4)
        if m["max_drawdown"] > 1e-12:
            assert m["calmar"] == pytest.approx(m["annual_return"] / m["max_drawdown"])


class TestComputeTradeStats:
    def test_empty_trades(self) -> None:
        stats = compute_trade_stats([])
        assert stats["n_trades"] == 0.0
        assert stats["total_cost"] == 0.0

    def test_aggregates(self) -> None:
        trades = [
            {"fee": 10.0, "slippage": 5.0},
            {"fee": 20.0, "slippage": 15.0},
        ]
        stats = compute_trade_stats(trades)
        assert stats["n_trades"] == 2.0
        assert stats["total_fees"] == 30.0
        assert stats["total_slippage"] == 20.0
        assert stats["total_cost"] == 50.0
