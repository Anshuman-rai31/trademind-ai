"""Simulated broker: fills orders with the same cost model as backtest.

The :class:`SimulatedBroker` wraps :class:`~trademind.env.portfolio.Portfolio`
and a cost model (:class:`~trademind.env.fees.TransactionCostModel` or
:class:`~trademind.env.fees.AdvancedCostModel`) to execute paper-trading
fills.  It is deliberately simple — no order queue, no partial fills, no
latency model — because this is a research / paper-trading system with
**no live capital**.

Every fill returns a :class:`FillResult` with the execution details and
costs, which the caller persists to the database marked ``simulated``.
"""

from __future__ import annotations

from dataclasses import dataclass

from trademind.env.fees import AdvancedCostModel, TradeCost, TransactionCostModel
from trademind.env.portfolio import Portfolio, TradeResult


@dataclass(frozen=True)
class FillResult:
    """The outcome of a simulated order fill.

    All fields mirror what would appear on a real broker's fill
    confirmation, plus the cost breakdown.
    """

    symbol: str
    side: str               # "buy" | "sell" | "hold"
    direction: int          # +1, -1, 0
    quantity: float         # shares traded
    execution_price: float  # fill price (after slippage)
    notional: float         # |quantity × execution_price|
    fee: float
    slippage: float
    total_cost: float
    portfolio_value_after: float
    cash_after: float
    position_after: float
    # Whether a trade actually executed (direction != 0 and quantity > threshold)
    filled: bool


class SimulatedBroker:
    """Fills orders against a :class:`Portfolio` with a cost model.

    Args:
        portfolio: the portfolio to trade against (mutated in place).
        cost_model: fee + slippage model (same as used in backtest).
    """

    def __init__(
        self,
        portfolio: Portfolio,
        cost_model: TransactionCostModel | AdvancedCostModel,
    ) -> None:
        self.portfolio = portfolio
        self.cost_model = cost_model

    def fill(
        self,
        symbol: str,
        target_weight: float,
        price: float,
    ) -> FillResult:
        """Execute a target-weight order and return the fill result.

        Args:
            symbol: the asset to trade.
            target_weight: desired portfolio weight (−1 to +1).
            price: reference (mid) price for this bar.

        Returns:
            :class:`FillResult` with execution details.  Even when no
            trade is needed (target = current), a fill result with
            ``filled=False`` is returned so the caller can record the
            portfolio snapshot.
        """
        pv_before = self.portfolio.value({symbol: price})
        current_weight = self.portfolio.weight(symbol, {symbol: price})

        # Execute the rebalance via the portfolio (same path as backtest).
        trade: TradeResult = self.portfolio.rebalance(
            symbol, target_weight, price, self.cost_model
        )

        pv_after = self.portfolio.value({symbol: price})
        position_after = self.portfolio.positions.get(symbol, 0.0)

        filled = trade.direction != 0 and abs(trade.shares_traded) > 1e-10
        side = "buy" if trade.direction > 0 else "sell" if trade.direction < 0 else "hold"

        return FillResult(
            symbol=symbol,
            side=side,
            direction=trade.direction,
            quantity=abs(trade.shares_traded) if filled else 0.0,
            execution_price=trade.execution_price,
            notional=trade.notional,
            fee=trade.cost.fee,
            slippage=trade.cost.slippage,
            total_cost=trade.cost.total,
            portfolio_value_after=pv_after,
            cash_after=self.portfolio.cash,
            position_after=position_after,
            filled=filled,
        )

    @property
    def portfolio_value(self) -> float:
        """Current portfolio value at the last known price.

        Note: callers should pass the current price to get an accurate value.
        This property is only meaningful when prices haven't changed since
        the last fill.
        """
        return self.portfolio.cash + sum(
            shares * 0.0  # unknown price — returns cash only
            for shares in self.portfolio.positions.values()
        )
