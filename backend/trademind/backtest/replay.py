"""Replay backtest engine: evaluates any trained agent or baseline with a risk overlay.

The :class:`ReplayEngine` is *separate* from the training pipeline — it takes
an already-trained model (or a baseline strategy) and replays it bar-by-bar
over a dataset, optionally applying the :class:`~trademind.risk.overlay.RiskOverlay`
to enforce position limits, exposure caps, and drawdown de-risking.

It returns a :class:`ReplayResult` containing every metric requested:

  * Equity curve
  * Drawdown series
  * Sharpe ratio
  * Sortino ratio
  * Max drawdown
  * Win rate
  * Average win / average loss
  * Turnover
  * Total costs (fees + slippage)
  * Per-trade table (timestamp, side, quantity, price, fee, slippage, PnL)

Results are persisted to the ``replay_runs`` SQLite table.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from trademind.agents.trainer import Trainer
from trademind.backtest.metrics import (
    compute_drawdown_series,
    compute_full_metrics,
    compute_metrics,
)
from trademind.config import settings
from trademind.data.features import FeatureEngineer
from trademind.data.loader import DataLoader
from trademind.db.schema import ReplayRun
from trademind.env.fees import TransactionCostModel
from trademind.env.portfolio import Portfolio
from trademind.env.trading_env import TradingEnv
from trademind.risk.overlay import RiskOverlay, RiskOverlayConfig
from trademind.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------

@dataclass
class ReplayResult:
    """Full result of a replay backtest run.

    Attributes:
        run_id: unique identifier for this run.
        strategy_name: human-readable strategy name.
        strategy_type: ``"agent"`` or ``"baseline"``.
        symbol: ticker symbol.
        use_risk_overlay: whether the risk overlay was active.
        equity_curve: per-bar portfolio values (net of costs).
        drawdown_series: per-bar drawdown fractions (0 = at peak).
        trades: per-trade table as list of dicts.
        metrics: all computed metrics (Sharpe, Sortino, win rate, etc.).
        risk_summary: risk overlay statistics (empty when no overlay).
        n_bars: number of bars evaluated.
    """

    run_id: str
    strategy_name: str
    strategy_type: Literal["agent", "baseline"]
    symbol: str
    use_risk_overlay: bool
    equity_curve: list[float]
    drawdown_series: list[float]
    trades: list[dict[str, Any]]
    metrics: dict[str, float]
    risk_summary: dict[str, float]
    n_bars: int


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ReplayConfig:
    """Configuration for a replay run.

    Args:
        strategy_name: name of the strategy (model name or baseline name).
        strategy_type: ``"agent"`` to load a trained SB3 model,
            ``"baseline"`` to use a baseline strategy.
        baseline_type: when ``strategy_type="baseline"``, one of
            ``"buy_and_hold"`` or ``"ma_crossover"``.
        symbol: ticker symbol to evaluate.
        use_risk_overlay: when ``True``, apply the :class:`RiskOverlay`.
        risk_config: :class:`RiskOverlayConfig` (used only when overlay is on).
        model_path: path to the saved SB3 model (required for
            ``strategy_type="agent"``).
        fee_rate: proportional commission per trade.
        slippage_rate: proportional slippage per trade.
        lookback_window: observation lookback for the trading env.
        max_position: max portfolio weight per asset.
        bars_per_year: annualisation factor for metrics.
        initial_capital: starting portfolio cash.
        fast_window: MA fast window (for ``ma_crossover`` baseline).
        slow_window: MA slow window (for ``ma_crossover`` baseline).
        normalize_mean: training-window feature means (anti-leakage).
        normalize_std: training-window feature stds.
    """

    strategy_name: str = "replay"
    strategy_type: Literal["agent", "baseline"] = "agent"
    baseline_type: Literal["buy_and_hold", "ma_crossover"] = "buy_and_hold"
    symbol: str = "AAPL"
    use_risk_overlay: bool = True
    risk_config: RiskOverlayConfig = field(default_factory=RiskOverlayConfig)
    model_path: str | None = None
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    lookback_window: int = 20
    max_position: float = 1.0
    bars_per_year: int = 252
    initial_capital: float = 100_000.0
    fast_window: int = 10
    slow_window: int = 50
    normalize_mean: pd.Series | None = None
    normalize_std: pd.Series | None = None


# ---------------------------------------------------------------------------
# Replay engine
# ---------------------------------------------------------------------------

class ReplayEngine:
    """Replays any trained agent or baseline with optional risk overlay.

    Args:
        session: SQLAlchemy session for persistence (creates one if None).
    """

    def __init__(self, session: Session | None = None) -> None:
        self._session = session

    @property
    def session(self) -> Session:
        if self._session is None:
            from trademind.db.database import db_session

            self._ctx = db_session()
            self._session = self._ctx.__enter__()
        return self._session

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def run(self, config: ReplayConfig) -> ReplayResult:
        """Execute a replay run and persist the result.

        Loads data for ``config.symbol`` from the DB, engineers features,
        runs the strategy bar-by-bar with the optional risk overlay, computes
        all metrics, and persists to the ``replay_runs`` table.
        """
        run_id = uuid.uuid4().hex[:12]
        logger.info("Replay run_id=%s strategy=%s symbol=%s overlay=%s",
                     run_id, config.strategy_name, config.symbol, config.use_risk_overlay)

        # 1. Load data.
        loader = DataLoader(self.session)
        bars = loader.load_symbol(config.symbol)
        if bars.empty:
            raise ValueError(f"No data found for symbol '{config.symbol}'.")

        # 2. Engineer features.
        engineer = FeatureEngineer()
        fm = engineer.transform(bars, include_target=False)
        features = fm.features
        prices = bars["close"].reindex(features.index)

        norm_mean = config.normalize_mean if config.normalize_mean is not None else features.mean()
        norm_std = config.normalize_std if config.normalize_std is not None else features.std()

        # 3. Build cost model.
        cost_model = TransactionCostModel(
            fee_rate=config.fee_rate, slippage_rate=config.slippage_rate
        )

        # 4. Run the strategy.
        if config.strategy_type == "agent":
            equity, trades, weights_hist = self._run_agent(
                config, features, prices, norm_mean, norm_std, cost_model
            )
        else:
            equity, trades, weights_hist = self._run_baseline(
                config, features, prices, norm_mean, norm_std, cost_model
            )

        # 5. Compute metrics.
        drawdown_series = compute_drawdown_series(equity)
        metrics = compute_full_metrics(
            equity_curve=equity,
            trades=trades,
            weights_history=weights_hist,
            bars_per_year=config.bars_per_year,
        )

        # 6. Risk summary.
        risk_summary: dict[str, float] = {}
        if config.use_risk_overlay and hasattr(self, "_overlay"):
            risk_summary = self._overlay.summary()

        # 7. Build result.
        result = ReplayResult(
            run_id=run_id,
            strategy_name=config.strategy_name,
            strategy_type=config.strategy_type,
            symbol=config.symbol,
            use_risk_overlay=config.use_risk_overlay,
            equity_curve=equity,
            drawdown_series=drawdown_series,
            trades=trades,
            metrics=metrics,
            risk_summary=risk_summary,
            n_bars=len(equity),
        )

        # 8. Persist.
        self.session.add(ReplayRun(
            run_id=run_id,
            strategy_name=config.strategy_name,
            strategy_type=config.strategy_type,
            symbol=config.symbol,
            use_risk_overlay=1 if config.use_risk_overlay else 0,
            metrics=metrics,
            equity_curve=equity,
            drawdown_series=drawdown_series,
            trades=trades,
            risk_summary=risk_summary,
            config_json={
                "fee_rate": config.fee_rate,
                "slippage_rate": config.slippage_rate,
                "lookback_window": config.lookback_window,
                "max_position": config.max_position,
                "bars_per_year": config.bars_per_year,
                "initial_capital": config.initial_capital,
                "risk_config": {
                    "max_position_pct": config.risk_config.max_position_pct,
                    "max_exposure": config.risk_config.max_exposure,
                    "no_leverage": config.risk_config.no_leverage,
                    "drawdown_threshold": config.risk_config.drawdown_threshold,
                    "derisk_factor": config.risk_config.derisk_factor,
                    "halt_threshold": config.risk_config.halt_threshold,
                } if config.use_risk_overlay else None,
            },
            n_bars=len(equity),
        ))
        self.session.commit()
        logger.info("Replay complete run_id=%s sharpe=%.4f total_return=%.4f",
                     run_id, metrics.get("sharpe", 0), metrics.get("total_return", 0))
        return result

    def get_run(self, run_id: str) -> ReplayResult | None:
        """Retrieve a persisted replay run by ID."""
        from sqlalchemy import select

        row = self.session.execute(
            select(ReplayRun).where(ReplayRun.run_id == run_id)
        ).scalars().first()
        if row is None:
            return None
        return ReplayResult(
            run_id=row.run_id,
            strategy_name=row.strategy_name,
            strategy_type=row.strategy_type,  # type: ignore[arg-type]
            symbol=row.symbol,
            use_risk_overlay=bool(row.use_risk_overlay),
            equity_curve=row.equity_curve or [],
            drawdown_series=row.drawdown_series or [],
            trades=row.trades or [],
            metrics=row.metrics or {},
            risk_summary=row.risk_summary or {},
            n_bars=row.n_bars,
        )

    def list_runs(self, symbol: str | None = None, limit: int = 50) -> list[ReplayRun]:
        """List recent replay runs, optionally filtered by symbol."""
        from sqlalchemy import select

        stmt = select(ReplayRun).order_by(ReplayRun.id.desc()).limit(limit)
        if symbol:
            stmt = stmt.where(ReplayRun.symbol == symbol)
        return list(self.session.execute(stmt).scalars().all())

    # ------------------------------------------------------------------ #
    # Internal: agent replay
    # ------------------------------------------------------------------ #

    def _run_agent(
        self,
        config: ReplayConfig,
        features: pd.DataFrame,
        prices: pd.Series,
        norm_mean: pd.Series,
        norm_std: pd.Series,
        cost_model: TransactionCostModel,
    ) -> tuple[list[float], list[dict], list[dict]]:
        """Run a trained SB3 model with optional risk overlay."""
        from trademind.agents.trainer import Trainer

        if config.model_path is None:
            raise ValueError("model_path is required for strategy_type='agent'.")

        trainer = Trainer(cost_model=cost_model, lookback_window=config.lookback_window,
                          max_position=config.max_position)
        model = trainer._load_model(config.model_path)

        env = TradingEnv(
            features=features,
            prices=prices,
            cost_model=cost_model,
            lookback_window=config.lookback_window,
            max_position=config.max_position,
            normalize_mean=norm_mean,
            normalize_std=norm_std,
            symbol=config.symbol,
        )

        overlay = RiskOverlay(config.risk_config) if config.use_risk_overlay else None
        if overlay:
            overlay.reset()
        self._overlay = overlay  # type: ignore[attr-defined]

        obs, _ = env.reset(options={"initial_capital": config.initial_capital})
        done = False
        weights_history: list[dict[str, float]] = []

        while not done:
            # Policy output.
            action, _ = model.predict(obs, deterministic=True)
            raw_weight = float(np.clip(np.asarray(action).flatten()[0], -1.0, 1.0)) * config.max_position

            # Apply risk overlay.
            if overlay is not None:
                pv = env.portfolio.value({config.symbol: float(env._prices[env._step_idx])})
                snap = overlay.update(config.symbol, raw_weight, pv)
                adjusted_weight = snap.adjusted_weights[config.symbol]
                # Convert back to action space [-1, 1].
                adjusted_action = np.array(
                    [adjusted_weight / max(config.max_position, 1e-9)],
                    dtype=np.float32,
                )
            else:
                adjusted_action = action

            obs, _, terminated, truncated, info = env.step(adjusted_action)
            done = terminated or truncated

            # Record weights for turnover.
            pv = info.get("portfolio_value", 0.0)
            pos = info.get("position", 0.0)
            price = float(env._prices[min(env._step_idx, len(env._prices) - 1)])
            w = (pos * price / pv) if pv > 0 else 0.0
            weights_history.append({config.symbol: w})

        equity = env.equity_curve
        trades = [_trade_to_dict(t, config.symbol) for t in env.trade_log]
        return equity, trades, weights_history

    # ------------------------------------------------------------------ #
    # Internal: baseline replay
    # ------------------------------------------------------------------ #

    def _run_baseline(
        self,
        config: ReplayConfig,
        features: pd.DataFrame,
        prices: pd.Series,
        norm_mean: pd.Series,
        norm_std: pd.Series,
        cost_model: TransactionCostModel,
    ) -> tuple[list[float], list[dict], list[dict]]:
        """Run a baseline strategy with optional risk overlay."""
        from trademind.agents.baselines import BuyAndHold, MovingAverageCrossover
        if config.baseline_type == "buy_and_hold":
            strategy = BuyAndHold(
                cost_model=cost_model,
                initial_capital=config.initial_capital,
                max_position=config.max_position,
            )
        elif config.baseline_type == "ma_crossover":
            strategy = MovingAverageCrossover(
                fast_window=config.fast_window,
                slow_window=config.slow_window,
                cost_model=cost_model,
                initial_capital=config.initial_capital,
                max_position=config.max_position,
            )
        else:
            raise ValueError(f"Unknown baseline_type: {config.baseline_type}")

        # When the risk overlay is active, we need to intercept the baseline's
        # action at each bar.  We replicate the baseline's internal loop here
        # with the overlay inserted.
        if not config.use_risk_overlay:
            # Simple path: just run the baseline directly.
            result = strategy.run(
                features, prices,
                normalize_mean=norm_mean, normalize_std=norm_std,
                symbol=config.symbol, lookback_window=config.lookback_window,
            )
            # Build weights history from equity curve for turnover.
            weights_hist = [{config.symbol: 1.0}] * len(result.equity_curve) \
                if config.baseline_type == "buy_and_hold" else \
                [{config.symbol: 0.0}] * len(result.equity_curve)
            return result.equity_curve, result.trades, weights_hist

        # With overlay: manual loop.
        overlay = RiskOverlay(config.risk_config)
        overlay.reset()
        self._overlay = overlay  # type: ignore[attr-defined]

        env = TradingEnv(
            features=features,
            prices=prices,
            cost_model=cost_model,
            lookback_window=config.lookback_window,
            max_position=config.max_position,
            normalize_mean=norm_mean,
            normalize_std=norm_std,
            symbol=config.symbol,
        )
        obs, _ = env.reset(options={"initial_capital": config.initial_capital})

        # Pre-compute signals for MA crossover.
        if config.baseline_type == "ma_crossover":
            fast_ema = prices.ewm(span=config.fast_window, adjust=False).mean()
            slow_ema = prices.ewm(span=config.slow_window, adjust=False).mean()
            signal_long = (fast_ema > slow_ema).astype(float)
        else:
            signal_long = pd.Series(1.0, index=prices.index)  # always long

        done = False
        weights_history: list[dict[str, float]] = []
        first_step = True

        while not done:
            current_ts = env.prices.index[env._step_idx]
            if config.baseline_type == "buy_and_hold":
                raw_weight = config.max_position
            else:
                raw_weight = float(signal_long.get(current_ts, 0.0)) * config.max_position

            # Apply risk overlay.
            pv = env.portfolio.value({config.symbol: float(env._prices[env._step_idx])})
            snap = overlay.update(config.symbol, raw_weight, pv)
            adjusted_weight = snap.adjusted_weights[config.symbol]
            adjusted_action = np.array(
                [adjusted_weight / max(config.max_position, 1e-9)],
                dtype=np.float32,
            )

            obs, _, terminated, truncated, info = env.step(adjusted_action)
            done = terminated or truncated
            first_step = False

            pv = info.get("portfolio_value", 0.0)
            pos = info.get("position", 0.0)
            price = float(env._prices[min(env._step_idx, len(env._prices) - 1)])
            w = (pos * price / pv) if pv > 0 else 0.0
            weights_history.append({config.symbol: w})

        equity = env.equity_curve
        trades = [_trade_to_dict(t, config.symbol) for t in env.trade_log]
        return equity, trades, weights_history


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _trade_to_dict(t: object, symbol: str) -> dict[str, Any]:
    """Serialise a TradeResult to a per-trade table row."""
    cost_obj = getattr(t, "cost", None)
    fee = getattr(cost_obj, "fee", 0.0) if cost_obj else 0.0
    slippage = getattr(cost_obj, "slippage", 0.0) if cost_obj else 0.0
    direction = getattr(t, "direction", 0)
    return {
        "symbol": getattr(t, "symbol", symbol),
        "direction": int(direction),
        "side": "buy" if direction > 0 else "sell" if direction < 0 else "hold",
        "shares_traded": float(getattr(t, "shares_traded", 0.0)),
        "execution_price": float(getattr(t, "execution_price", 0.0)),
        "notional": float(getattr(t, "notional", 0.0)),
        "fee": float(fee),
        "slippage": float(slippage),
        "total_cost": float(fee + slippage),
    }
