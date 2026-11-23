"""Tests for the risk overlay and extended metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from trademind.risk.overlay import (
    RiskAction,
    RiskOverlay,
    RiskOverlayConfig,
    RiskOverlaySnapshot,
)


# =========================================================================
# RiskOverlayConfig
# =========================================================================

class TestRiskOverlayConfig:
    def test_defaults_valid(self) -> None:
        cfg = RiskOverlayConfig()
        assert cfg.max_position_pct == 1.0
        assert cfg.max_exposure == 1.0
        assert cfg.no_leverage is True
        assert cfg.drawdown_threshold == 0.10
        assert cfg.derisk_factor == 0.5
        assert cfg.halt_threshold == 0.20

    def test_invalid_position_pct(self) -> None:
        with pytest.raises(ValueError):
            RiskOverlayConfig(max_position_pct=0.0)
        with pytest.raises(ValueError):
            RiskOverlayConfig(max_position_pct=1.5)

    def test_halt_must_be_above_drawdown(self) -> None:
        with pytest.raises(ValueError):
            RiskOverlayConfig(drawdown_threshold=0.20, halt_threshold=0.10)

    def test_invalid_derisk_factor(self) -> None:
        with pytest.raises(ValueError):
            RiskOverlayConfig(derisk_factor=0.0)
        with pytest.raises(ValueError):
            RiskOverlayConfig(derisk_factor=1.5)


# =========================================================================
# RiskOverlay — single asset
# =========================================================================

class TestRiskOverlaySingleAsset:
    def test_passthrough_no_drawdown(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig())
        snap = ov.update("AAPL", 0.5, 100_000.0)
        assert snap.action == RiskAction.PASSTHROUGH
        assert snap.adjusted_weights["AAPL"] == pytest.approx(0.5)

    def test_clips_max_position(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=0.8))
        snap = ov.update("AAPL", 1.0, 100_000.0)
        assert snap.action == RiskAction.CLIPPED
        assert snap.adjusted_weights["AAPL"] == pytest.approx(0.8)

    def test_clips_negative_position(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=0.5))
        snap = ov.update("AAPL", -1.0, 100_000.0)
        assert snap.adjusted_weights["AAPL"] == pytest.approx(-0.5)

    def test_de_risk_on_drawdown(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(drawdown_threshold=0.10, derisk_factor=0.5,
                                           halt_threshold=0.30))
        ov.update("AAPL", 0.8, 100_000.0)  # peak
        snap = ov.update("AAPL", 0.8, 88_000.0)  # 12% drawdown → de-risk
        assert snap.action == RiskAction.DE_RISKED
        assert snap.adjusted_weights["AAPL"] == pytest.approx(0.4)  # 0.8 * 0.5

    def test_halt_on_severe_drawdown(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(drawdown_threshold=0.10, halt_threshold=0.20))
        ov.update("AAPL", 0.8, 100_000.0)
        snap = ov.update("AAPL", 0.8, 78_000.0)  # 22% drawdown → halt
        assert snap.action == RiskAction.HALTED
        assert snap.adjusted_weights["AAPL"] == 0.0
        assert ov.is_halted

    def test_halt_is_sticky(self) -> None:
        """Once halted, all subsequent bars are flat even if price recovers."""
        ov = RiskOverlay(RiskOverlayConfig(halt_threshold=0.15))
        ov.update("AAPL", 0.8, 100_000.0)
        ov.update("AAPL", 0.8, 84_000.0)  # 16% → halt
        snap = ov.update("AAPL", 0.8, 100_000.0)  # price recovers
        assert snap.action == RiskAction.HALTED
        assert snap.adjusted_weights["AAPL"] == 0.0

    def test_no_leverage_caps_exposure(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=1.0, no_leverage=True))
        snap = ov.update("AAPL", 1.5, 100_000.0)
        # 1.5 > 1.0 → clipped to 1.0, then exposure 1.0 ≤ cap 1.0 → OK
        assert snap.adjusted_weights["AAPL"] <= 1.0

    def test_reset_clears_state(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(halt_threshold=0.10))
        ov.update("AAPL", 0.8, 100_000.0)
        ov.update("AAPL", 0.8, 88_000.0)  # halt
        assert ov.is_halted
        ov.reset()
        assert not ov.is_halted
        assert ov.history == []

    def test_drawdown_computed_from_peak(self) -> None:
        ov = RiskOverlay()
        ov.update("AAPL", 0.5, 100_000.0)
        ov.update("AAPL", 0.5, 120_000.0)  # new peak
        snap = ov.update("AAPL", 0.5, 108_000.0)  # 10% DD from 120k peak
        assert snap.drawdown == pytest.approx(0.10)

    def test_history_recorded(self) -> None:
        ov = RiskOverlay()
        for pv in [100_000, 105_000, 95_000]:
            ov.update("AAPL", 0.5, float(pv))
        assert len(ov.history) == 3
        assert all(isinstance(s, RiskOverlaySnapshot) for s in ov.history)

    def test_summary(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(drawdown_threshold=0.05, halt_threshold=0.15))
        ov.update("AAPL", 0.8, 100_000.0)
        ov.update("AAPL", 0.8, 93_000.0)   # 7% → de-risk
        ov.update("AAPL", 0.8, 83_000.0)   # 17% → halt
        ov.update("AAPL", 0.8, 83_000.0)   # halted
        s = ov.summary()
        assert s["de_risked_bars"] == 1.0
        assert s["halted_bars"] == 2.0
        assert s["passthrough_bars"] == 1.0


# =========================================================================
# RiskOverlay — multi-asset
# =========================================================================

class TestRiskOverlayMultiAsset:
    def test_passthrough(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=0.5, max_exposure=0.9))
        weights = {"BTC": 0.4, "ETH": 0.3}
        snap = ov.update_multi(weights, 100_000.0)
        assert snap.action == RiskAction.PASSTHROUGH
        assert snap.adjusted_weights["BTC"] == pytest.approx(0.4)

    def test_clips_individual_positions(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=0.4))
        snap = ov.update_multi({"BTC": 0.6, "ETH": 0.2}, 100_000.0)
        assert snap.adjusted_weights["BTC"] <= 0.4

    def test_rescales_when_exposure_exceeds_cap(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(max_position_pct=1.0, max_exposure=0.5,
                                            no_leverage=False))
        snap = ov.update_multi({"BTC": 0.4, "ETH": 0.4}, 100_000.0)
        # Total = 0.8 > 0.5 → scale to 0.5
        total = sum(snap.adjusted_weights.values())
        assert total <= 0.5 + 1e-9

    def test_no_leverage_caps_total(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(no_leverage=True, max_exposure=2.0))
        snap = ov.update_multi({"BTC": 0.7, "ETH": 0.5}, 100_000.0)
        total = sum(abs(v) for v in snap.adjusted_weights.values())
        assert total <= 1.0 + 1e-9

    def test_halt_zeros_all(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(halt_threshold=0.10))
        ov.update_multi({"BTC": 0.5, "ETH": 0.3}, 100_000.0)
        snap = ov.update_multi({"BTC": 0.5, "ETH": 0.3}, 88_000.0)  # 12% → halt
        assert all(v == 0.0 for v in snap.adjusted_weights.values())

    def test_de_risk_scales_all(self) -> None:
        ov = RiskOverlay(RiskOverlayConfig(drawdown_threshold=0.05, derisk_factor=0.5,
                                            halt_threshold=0.20))
        ov.update_multi({"BTC": 0.5, "ETH": 0.3}, 100_000.0)
        snap = ov.update_multi({"BTC": 0.5, "ETH": 0.3}, 93_000.0)  # 7% → de-risk
        assert snap.adjusted_weights["BTC"] == pytest.approx(0.25)
        assert snap.adjusted_weights["ETH"] == pytest.approx(0.15)


# =========================================================================
# Extended metrics
# =========================================================================

class TestExtendedMetrics:
    def test_drawdown_series(self) -> None:
        from trademind.backtest.metrics import compute_drawdown_series
        equity = [100.0, 120.0, 90.0, 95.0, 110.0]
        dd = compute_drawdown_series(equity)
        assert len(dd) == 5
        assert dd[0] == 0.0
        assert dd[2] == pytest.approx(0.25)  # 120→90 = 25% dd
        assert dd[4] == pytest.approx((120 - 110) / 120, rel=1e-2)

    def test_drawdown_series_empty(self) -> None:
        from trademind.backtest.metrics import compute_drawdown_series
        assert compute_drawdown_series([]) == []

    def test_win_loss_stats_empty(self) -> None:
        from trademind.backtest.metrics import compute_win_loss_stats
        stats = compute_win_loss_stats([])
        assert stats["win_rate"] == 0.0
        assert stats["n_wins"] == 0.0
        assert stats["n_losses"] == 0.0

    def test_win_loss_stats_with_pnl(self) -> None:
        from trademind.backtest.metrics import compute_win_loss_stats
        trades = [
            {"pnl": 100.0, "fee": 1.0, "slippage": 0.5},
            {"pnl": -50.0, "fee": 1.0, "slippage": 0.5},
            {"pnl": 200.0, "fee": 1.0, "slippage": 0.5},
        ]
        stats = compute_win_loss_stats(trades)
        assert stats["win_rate"] == pytest.approx(2 / 3)
        assert stats["n_wins"] == 2.0
        assert stats["n_losses"] == 1.0
        assert stats["avg_win"] == pytest.approx(150.0)
        assert stats["avg_loss"] == pytest.approx(-50.0)
        assert stats["profit_factor"] == pytest.approx(300.0 / 50.0)

    def test_turnover_empty(self) -> None:
        from trademind.backtest.metrics import compute_turnover
        assert compute_turnover(None) == 0.0
        assert compute_turnover([]) == 0.0
        assert compute_turnover([{"A": 0.5}]) == 0.0

    def test_turnover_computed(self) -> None:
        from trademind.backtest.metrics import compute_turnover
        weights = [
            {"A": 0.0},
            {"A": 0.5},  # +0.5 change → turnover 0.25
            {"A": 0.3},  # |0.3-0.5|/2 = 0.1
        ]
        to = compute_turnover(weights)
        assert to == pytest.approx(0.25 + 0.1)

    def test_full_metrics_contains_all_keys(self) -> None:
        from trademind.backtest.metrics import compute_full_metrics
        equity = [100_000.0 * (1.001 ** i) for i in range(100)]
        trades = [{"pnl": 10.0, "fee": 1.0, "slippage": 0.5, "direction": 1, "notional": 1000.0}]
        metrics = compute_full_metrics(equity, trades, weights_history=[{"A": 0.5}] * 100)
        required = {"total_return", "sharpe", "sortino", "max_drawdown",
                    "win_rate", "avg_win", "avg_loss", "turnover", "total_cost",
                    "n_trades", "calmar", "volatility"}
        assert required.issubset(set(metrics.keys()))

    def test_full_metrics_empty(self) -> None:
        from trademind.backtest.metrics import compute_full_metrics
        metrics = compute_full_metrics([], None, None)
        assert metrics["total_return"] == 0.0
        assert metrics["win_rate"] == 0.0
        assert metrics["turnover"] == 0.0
