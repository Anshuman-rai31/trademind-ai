"""Tests for reward functions."""

from __future__ import annotations

import math

import pytest

from trademind.env.rewards import LogReturnReward, SharpeReward


class TestLogReturnReward:
    def test_known_value(self) -> None:
        r = LogReturnReward()
        assert r.step(100.0, 110.0) == pytest.approx(math.log(1.1))

    def test_decrease_is_negative(self) -> None:
        r = LogReturnReward()
        assert r.step(100.0, 90.0) < 0.0

    def test_no_change_is_zero(self) -> None:
        r = LogReturnReward()
        assert r.step(100.0, 100.0) == 0.0

    def test_wiped_out_returns_negative(self) -> None:
        r = LogReturnReward()
        assert r.step(100.0, 0.0) == -1.0
        assert r.step(0.0, 100.0) == -1.0


class TestSharpeReward:
    def test_reset_clears_state(self) -> None:
        r = SharpeReward(eta=0.1)
        r.step(100.0, 110.0)
        r.reset()
        # After reset the internal accumulators should be zero again.
        assert r._a == 0.0
        assert r._b == 0.0

    def test_bounded(self) -> None:
        r = SharpeReward(eta=0.01)
        for _ in range(50):
            reward = r.step(100.0, 200.0)  # huge positive return
            assert -2.0 <= reward <= 2.0

    def test_first_step_low_denominator(self) -> None:
        r = SharpeReward(eta=0.01)
        # First step: denom is zero -> reward 0.
        assert r.step(100.0, 110.0) == 0.0
