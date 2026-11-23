"""Tests for the risk manager."""

from __future__ import annotations

import pytest

from trademind.risk.manager import RiskConfig, RiskManager


class TestRiskManager:
    def test_initial_state_no_drawdown(self) -> None:
        rm = RiskManager()
        snap = rm.update(100_000.0)
        assert snap.drawdown == pytest.approx(0.0)
        assert not snap.is_halted
        assert snap.allowed_position > 0

    def test_drawdown_computed_correctly(self) -> None:
        rm = RiskManager()
        rm.update(100_000.0)  # peak
        snap = rm.update(90_000.0)  # 10% drawdown
        assert snap.drawdown == pytest.approx(0.10)

    def test_circuit_breaker_fires_at_max_drawdown(self) -> None:
        # Use a daily_loss_limit above any single step so only the cumulative
        # drawdown triggers the circuit breaker (not the per-step loss check).
        rm = RiskManager(RiskConfig(max_drawdown_pct=0.20, daily_loss_limit=1.0))
        rm.update(100_000.0)
        rm.update(92_000.0)   # 8% dd, 8% daily loss — not halted (limit=100%)
        assert not rm.update(85_000.0).is_halted   # 15% dd — still below 20%
        snap = rm.update(79_000.0)   # 21% dd — should halt
        assert snap.is_halted

    def test_halted_stays_halted(self) -> None:
        rm = RiskManager(RiskConfig(max_drawdown_pct=0.10))
        rm.update(100_000.0)
        rm.update(89_000.0)  # 11% — triggers halt
        snap = rm.update(100_000.0)  # price recovers, but still halted
        assert snap.is_halted

    def test_reset_clears_state(self) -> None:
        rm = RiskManager(RiskConfig(max_drawdown_pct=0.10))
        rm.update(100_000.0)
        rm.update(89_000.0)  # halted
        rm.reset()
        snap = rm.update(100_000.0)
        assert not snap.is_halted
        assert snap.drawdown == pytest.approx(0.0)

    def test_allowed_position_decreases_with_drawdown(self) -> None:
        rm = RiskManager(RiskConfig(max_drawdown_pct=0.20, kelly_fraction=0.5))
        snap_peak = rm.update(100_000.0)
        snap_dd = rm.update(90_000.0)  # 10% drawdown
        assert snap_dd.allowed_position < snap_peak.allowed_position

    def test_peak_value_never_decreases(self) -> None:
        rm = RiskManager()
        rm.update(100_000.0)
        rm.update(80_000.0)
        snap = rm.update(120_000.0)
        assert snap.peak_value == pytest.approx(120_000.0)
