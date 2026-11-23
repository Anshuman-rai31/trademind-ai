"""Tests for portfolio state and trade execution."""

from __future__ import annotations

import pytest

from trademind.env.fees import TransactionCostModel
from trademind.env.portfolio import Portfolio


class TestPortfolio:
    def test_initial_value(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        assert pf.value({"AAPL": 100.0}) == pytest.approx(100_000.0)
        assert pf.cash == 100_000.0
        assert pf.positions == {}

    def test_weight_no_position(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        assert pf.weight("AAPL", {"AAPL": 100.0}) == 0.0

    def test_buy_increases_position(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)
        trade = pf.rebalance("AAPL", target_weight=0.5, price=100.0, cost_model=model)
        assert trade.direction == 1
        assert trade.shares_traded > 0
        assert pf.positions["AAPL"] > 0
        assert pf.cash < 100_000.0  # cash reduced by purchase + fee

    def test_buy_costs_deducted(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)
        pf.rebalance("AAPL", target_weight=1.0, price=100.0, cost_model=model)
        # All capital deployed plus fee, so cash should be slightly below 0 buffer.
        invested_value = pf.positions["AAPL"] * 100.0
        assert invested_value < 100_000.0  # less than capital due to costs
        assert pf.cash + invested_value < 100_000.0  # net of costs

    def test_sell_decreases_position(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)
        pf.rebalance("AAPL", target_weight=1.0, price=100.0, cost_model=model)
        shares_before = pf.positions["AAPL"]
        trade = pf.rebalance("AAPL", target_weight=0.0, price=100.0, cost_model=model)
        assert trade.direction == -1
        assert pf.positions["AAPL"] < shares_before

    def test_rebalance_to_same_weight_no_trade(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)
        pf.rebalance("AAPL", target_weight=0.5, price=100.0, cost_model=model)
        shares_before = pf.positions["AAPL"]
        trade = pf.rebalance("AAPL", target_weight=pf.weight("AAPL", {"AAPL": 100.0}),
                             price=100.0, cost_model=model)
        # Tiny trade to adjust for the (now-stale) price effect; should be near zero.
        assert abs(trade.shares_traded) < shares_before * 0.01

    def test_value_reflects_position(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        pf.rebalance("AAPL", target_weight=1.0, price=100.0, cost_model=model)
        # At price 100 the portfolio is ~100k (1000 shares). At price 110 it should rise.
        value_at_110 = pf.value({"AAPL": 110.0})
        assert value_at_110 > 100_000.0

    def test_weight_after_position(self) -> None:
        pf = Portfolio(initial_capital=100_000.0)
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.0)
        pf.rebalance("AAPL", target_weight=1.0, price=100.0, cost_model=model)
        assert pf.weight("AAPL", {"AAPL": 100.0}) == pytest.approx(1.0)
