"""Trading baselines for benchmarking RL agents.

Both baselines are evaluated on **identical data and costs** as the RL
agents — they use the same :class:`~trademind.env.trading_env.TradingEnv`
step loop, the same :class:`~trademind.env.fees.TransactionCostModel`, and
the same normalisation stats — so all results are net of fees and slippage
and directly comparable.

Baselines
---------
:class:`BuyAndHold`
    Buys ``max_position`` of the asset at the first bar and holds until
    the end. The simplest possible benchmark; any strategy that cannot
    beat it is not adding value.

:class:`MovingAverageCrossover`
    Goes long (``+max_position``) when the fast EMA crosses above the
    slow EMA, goes flat (0) when it crosses below.  The strategy is
    implemented *causally*: the EMA values at bar ``t`` are computed from
    bars ``[0 … t]`` only, matching the causal constraint in
    ``FeatureEngineer``.

Both classes expose a :meth:`run` method that returns a
:class:`BaselineResult` with the equity curve, trade log, and performance
metrics, matching the interface of :class:`~trademind.agents.trainer.PredictResult`.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from trademind.backtest.metrics import compute_metrics, compute_trade_stats
from trademind.config import settings
from trademind.env.fees import TransactionCostModel
from trademind.env.portfolio import Portfolio
from trademind.env.trading_env import TradingEnv
from trademind.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class BaselineResult:
    """Outcome of running a baseline strategy."""

    name: str
    equity_curve: list[float]
    trades: list[dict[str, object]]
    final_value: float
    total_return: float
    metrics: dict[str, float]

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "final_value": self.final_value,
            "total_return": self.total_return,
            "metrics": self.metrics,
            "equity_curve": self.equity_curve,
            "n_trades": len(self.trades),
        }


# ---------------------------------------------------------------------------
# Buy-and-Hold
# ---------------------------------------------------------------------------

class BuyAndHold:
    """Buy at the first bar, hold until the last.

    Args:
        cost_model: fee + slippage model (must match the RL agent's).
        initial_capital: starting portfolio cash.
        max_position: weight allocated to the asset (default 1.0 = fully
            invested).
        bars_per_year: for annualisation in metrics.
    """

    def __init__(
        self,
        cost_model: TransactionCostModel | None = None,
        initial_capital: float | None = None,
        max_position: float = 1.0,
        bars_per_year: int = 252,
    ) -> None:
        self.cost_model = cost_model or TransactionCostModel(
            fee_rate=settings.fee_rate, slippage_rate=settings.slippage_rate
        )
        self.initial_capital = initial_capital or settings.initial_capital
        self.max_position = max_position
        self.bars_per_year = bars_per_year

    def run(
        self,
        features: pd.DataFrame,
        prices: pd.Series,
        normalize_mean: pd.Series | None = None,
        normalize_std: pd.Series | None = None,
        symbol: str = "ASSET",
        lookback_window: int = 20,
    ) -> BaselineResult:
        """Run buy-and-hold through the standard :class:`TradingEnv` step loop.

        Using the env loop guarantees that all cost accounting is identical
        to the RL evaluation.
        """
        env = TradingEnv(
            features=features,
            prices=prices,
            cost_model=self.cost_model,
            lookback_window=lookback_window,
            max_position=self.max_position,
            normalize_mean=normalize_mean,
            normalize_std=normalize_std,
            symbol=symbol,
        )
        obs, _ = env.reset(options={"initial_capital": self.initial_capital})
        done = False
        first_step = True
        while not done:
            # Buy fully on the first bar, then hold (action = max_position).
            action = np.array([1.0], dtype=np.float32)
            if not first_step:
                # After buying, the env already has a position; hold by
                # targeting the same max_position weight every bar.
                action = np.array([1.0], dtype=np.float32)
            obs, _, terminated, truncated, _ = env.step(action)
            first_step = False
            done = terminated or truncated

        equity = env.equity_curve
        trades = [_trade_to_dict(t) for t in env.trade_log]
        metrics = compute_metrics(equity, bars_per_year=self.bars_per_year) if equity else {}
        initial = self.initial_capital
        final_value = equity[-1] if equity else initial
        total_return = (final_value / initial) - 1.0 if initial > 0 else 0.0

        trade_stats = compute_trade_stats(trades)
        metrics.update(trade_stats)

        return BaselineResult(
            name="buy_and_hold",
            equity_curve=equity,
            trades=trades,
            final_value=final_value,
            total_return=total_return,
            metrics=metrics,
        )


# ---------------------------------------------------------------------------
# Moving-Average Crossover
# ---------------------------------------------------------------------------

class MovingAverageCrossover:
    """Goes long when fast EMA > slow EMA, flat otherwise.

    All signal computation is strictly causal: at bar ``t`` only data up to
    and including ``t`` is used, matching the no-look-ahead constraint
    enforced across the entire codebase.

    Args:
        fast_window: fast EMA span (bars).
        slow_window: slow EMA span (bars).
        cost_model: fee + slippage model.
        initial_capital: starting portfolio cash.
        max_position: weight when the signal is long.
        bars_per_year: for annualisation in metrics.
    """

    def __init__(
        self,
        fast_window: int = 10,
        slow_window: int = 50,
        cost_model: TransactionCostModel | None = None,
        initial_capital: float | None = None,
        max_position: float = 1.0,
        bars_per_year: int = 252,
    ) -> None:
        if fast_window >= slow_window:
            raise ValueError(
                f"fast_window ({fast_window}) must be < slow_window ({slow_window})."
            )
        self.fast_window = fast_window
        self.slow_window = slow_window
        self.cost_model = cost_model or TransactionCostModel(
            fee_rate=settings.fee_rate, slippage_rate=settings.slippage_rate
        )
        self.initial_capital = initial_capital or settings.initial_capital
        self.max_position = max_position
        self.bars_per_year = bars_per_year

    def run(
        self,
        features: pd.DataFrame,
        prices: pd.Series,
        normalize_mean: pd.Series | None = None,
        normalize_std: pd.Series | None = None,
        symbol: str = "ASSET",
        lookback_window: int = 20,
    ) -> BaselineResult:
        """Run the MA-crossover strategy through the env step loop."""
        # Pre-compute causal EMA signals on the full price series.
        # ewm(span, adjust=False) is the standard causal exponential filter.
        fast_ema = prices.ewm(span=self.fast_window, adjust=False).mean()
        slow_ema = prices.ewm(span=self.slow_window, adjust=False).mean()
        # Long when fast > slow; flat otherwise. Signal aligned to price index.
        signal_long = (fast_ema > slow_ema).astype(float)

        env = TradingEnv(
            features=features,
            prices=prices,
            cost_model=self.cost_model,
            lookback_window=lookback_window,
            max_position=self.max_position,
            normalize_mean=normalize_mean,
            normalize_std=normalize_std,
            symbol=symbol,
        )
        obs, _ = env.reset(options={"initial_capital": self.initial_capital})
        done = False

        # The env's first actionable bar is at index ``lookback_window``.
        price_index = prices.index

        while not done:
            current_ts = env.prices.index[env._step_idx]
            long_flag = float(signal_long.get(current_ts, 0.0))
            target_weight = long_flag * self.max_position
            # Scale to [-1, 1] action space of TradingEnv.
            action = np.array([target_weight / max(self.max_position, 1e-9)],
                              dtype=np.float32)
            obs, _, terminated, truncated, _ = env.step(action)
            done = terminated or truncated

        equity = env.equity_curve
        trades = [_trade_to_dict(t) for t in env.trade_log]
        metrics = compute_metrics(equity, bars_per_year=self.bars_per_year) if equity else {}
        initial = self.initial_capital
        final_value = equity[-1] if equity else initial
        total_return = (final_value / initial) - 1.0 if initial > 0 else 0.0

        trade_stats = compute_trade_stats(trades)
        metrics.update(trade_stats)

        return BaselineResult(
            name=f"ma_crossover_{self.fast_window}_{self.slow_window}",
            equity_curve=equity,
            trades=trades,
            final_value=final_value,
            total_return=total_return,
            metrics=metrics,
        )


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _trade_to_dict(t: object) -> dict[str, object]:
    direction = getattr(t, "direction", 0)
    return {
        "symbol": getattr(t, "symbol", ""),
        "direction": direction,
        "side": "buy" if direction > 0 else "sell" if direction < 0 else "hold",
        "shares_traded": getattr(t, "shares_traded", 0.0),
        "execution_price": getattr(t, "execution_price", 0.0),
        "notional": getattr(t, "notional", 0.0),
        "fee": getattr(t, "cost").fee,
        "slippage": getattr(t, "cost").slippage,
        "total_cost": getattr(t, "cost").total,
    }
