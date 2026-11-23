"""Tests for the transaction-cost model."""

from __future__ import annotations

import pytest

from trademind.env.fees import TransactionCostModel


class TestTransactionCostModel:
    def test_buy_execution_price_higher(self) -> None:
        model = TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)
        assert model.execution_price(100.0, +1) == pytest.approx(100.05)

    def test_sell_execution_price_lower(self) -> None:
        model = TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)
        assert model.execution_price(100.0, -1) == pytest.approx(99.95)

    def test_no_trade_returns_reference(self) -> None:
        model = TransactionCostModel(fee_rate=0.001, slippage_rate=0.0005)
        assert model.execution_price(100.0, 0) == 100.0

    def test_fee_computation(self) -> None:
        model = TransactionCostModel(fee_rate=0.002, slippage_rate=0.0)
        cost = model.costs(10_000.0)
        assert cost.fee == pytest.approx(20.0)
        assert cost.slippage == pytest.approx(0.0)
        assert cost.total == pytest.approx(20.0)

    def test_slippage_computation(self) -> None:
        model = TransactionCostModel(fee_rate=0.0, slippage_rate=0.001)
        cost = model.costs(10_000.0)
        assert cost.slippage == pytest.approx(10.0)
        assert cost.fee == pytest.approx(0.0)

    def test_negative_rate_rejected(self) -> None:
        with pytest.raises(ValueError):
            TransactionCostModel(fee_rate=-0.01, slippage_rate=0.0)
        with pytest.raises(ValueError):
            TransactionCostModel(fee_rate=0.0, slippage_rate=-0.01)
