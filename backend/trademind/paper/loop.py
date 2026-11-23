"""Scheduled paper-trading loop with risk overlay and simulated broker.

The :class:`PaperTradingLoop` runs in a background thread, pulling the
latest bar from the database on a configurable schedule.  On each tick:

1. **Pull latest bar** — loads the most recent N bars from the DB.
2. **Build state** — engineers features and constructs the observation
   (lookback window + current portfolio weight).
3. **Get agent action** — ``model.predict(obs, deterministic=True)``.
4. **Pass through risk layer** — :class:`~trademind.risk.overlay.RiskOverlay`
   clips position size, caps exposure, and forces de-risking on drawdown.
5. **Fill in simulated broker** — :class:`~trademind.paper.broker.SimulatedBroker`
   executes the adjusted order with the same cost model as backtest.
6. **Persist** — every order and portfolio snapshot is written to SQLite
   with ``simulated=1``.

The loop is started and stopped via :meth:`start` / :meth:`stop`,
which the ``POST /paper/toggle`` API endpoint calls.

All records are marked ``simulated`` — this is research-only software
with no live capital.
"""

from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from trademind.agents.trainer import Trainer
from trademind.config import settings
from trademind.data.features import FeatureEngineer
from trademind.data.loader import DataLoader
from trademind.db.schema import PaperTrade, PaperTradeSession, PortfolioSnapshot
from trademind.env.fees import AdvancedCostModel, TransactionCostModel
from trademind.env.portfolio import Portfolio
from trademind.env.rewards import LogReturnReward
from trademind.env.trading_env import TradingEnv
from trademind.paper.broker import FillResult, SimulatedBroker
from trademind.risk.overlay import RiskOverlay, RiskOverlayConfig, RiskOverlaySnapshot
from trademind.utils.logging import get_logger

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PaperLoopConfig:
    """Configuration for the paper-trading loop.

    Args:
        model_name: name of the trained model (looked up in ModelArtifact).
        symbol: ticker symbol to trade.
        initial_capital: starting portfolio cash.
        fee_rate: proportional commission per trade.
        slippage_rate: proportional slippage per trade.
        lookback_window: observation lookback for the trading env.
        max_position: max portfolio weight per asset.
        interval_seconds: seconds between each tick (bar pull).
        risk_config: risk overlay configuration (None = no overlay).
        use_risk_overlay: whether to apply the risk overlay.
        n_history_bars: number of bars to load from the DB each tick
            (must be > lookback_window + warmup).
        bars_per_year: for metrics (not used in the loop itself but
            stored in the session config).
    """

    model_name: str = "model"
    symbol: str = "AAPL"
    initial_capital: float = 100_000.0
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    lookback_window: int = 20
    max_position: float = 1.0
    interval_seconds: float = 60.0
    risk_config: RiskOverlayConfig = field(default_factory=RiskOverlayConfig)
    use_risk_overlay: bool = True
    n_history_bars: int = 200
    bars_per_year: int = 252


# ---------------------------------------------------------------------------
# Per-tick result
# ---------------------------------------------------------------------------

@dataclass
class PaperTickResult:
    """The result of processing one bar in the paper-trading loop."""

    timestamp: str
    bar_index: int
    raw_action: float
    risk_action: str
    adjusted_weight: float
    fill: FillResult
    portfolio_value: float
    drawdown: float
    is_halted: bool


# ---------------------------------------------------------------------------
# Paper trading loop
# ---------------------------------------------------------------------------

class PaperTradingLoop:
    """Background paper-trading loop with risk overlay and simulated broker.

    The loop runs in a daemon thread.  Call :meth:`start` to begin and
    :meth:`stop` to terminate.  The :meth:`tick` method processes one bar
    and can be called directly for testing without the scheduler.

    Args:
        model_path: path to the trained SB3 model.
        config: :class:`PaperLoopConfig` with all parameters.
        session: SQLAlchemy session for persistence.
        normalize_mean: training-window feature means (anti-leakage).
        normalize_std: training-window feature stds.
    """

    def __init__(
        self,
        model_path: str,
        config: PaperLoopConfig,
        session: Session,
        normalize_mean: pd.Series | None = None,
        normalize_std: pd.Series | None = None,
    ) -> None:
        self.config = config
        self._session = session
        self._model_path = model_path
        self._normalize_mean = normalize_mean
        self._normalize_std = normalize_std

        # Load model once.
        trainer = Trainer()
        self._model = trainer._load_model(model_path)

        # Cost model (same as backtest).
        self.cost_model = TransactionCostModel(
            fee_rate=config.fee_rate,
            slippage_rate=config.slippage_rate,
        )

        # Risk overlay.
        self.overlay: RiskOverlay | None = (
            RiskOverlay(config.risk_config) if config.use_risk_overlay else None
        )

        # State (initialised in start()).
        self.portfolio: Portfolio | None = None
        self.broker: SimulatedBroker | None = None
        self.session_id: str = ""
        self._db_session: PaperTradeSession | None = None
        self._bar_index: int = 0
        self._feature_cache: pd.DataFrame | None = None
        self._prices_cache: pd.Series | None = None
        self._env: TradingEnv | None = None
        self._obs: np.ndarray | None = None

        # Threading.
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._running = False

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #

    def start(self) -> str:
        """Initialise the loop and start the background thread.

        Returns the paper-trading session ID.
        """
        self.session_id = uuid.uuid4().hex[:12]
        self._stop_event.clear()
        self._running = True
        self._bar_index = 0

        # Initialise portfolio and broker.
        self.portfolio = Portfolio(initial_capital=self.config.initial_capital)
        self.broker = SimulatedBroker(self.portfolio, self.cost_model)

        # Reset risk overlay.
        if self.overlay is not None:
            self.overlay.reset()

        # Create DB session record (marked simulated).
        self._db_session = PaperTradeSession(
            session_id=self.session_id,
            agent_type=self.config.model_name,
            symbol=self.config.symbol,
            status="running",
            initial_capital=self.config.initial_capital,
            current_value=self.config.initial_capital,
            simulated=1,
        )
        self._session.add(self._db_session)
        self._session.commit()

        logger.info(
            "Paper trading loop started: session=%s symbol=%s model=%s",
            self.session_id, self.config.symbol, self.config.model_name,
        )

        # Start background thread.
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self.session_id

    def stop(self) -> None:
        """Stop the background thread and mark the session as stopped."""
        self._stop_event.set()
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None

        if self._db_session is not None:
            self._db_session.status = "stopped"
            self._session.commit()

        logger.info("Paper trading loop stopped: session=%s", self.session_id)

    @property
    def is_running(self) -> bool:
        return self._running

    def status(self) -> dict[str, Any]:
        """Return the current loop status."""
        pv = 0.0
        cash = 0.0
        position = 0.0
        drawdown = 0.0
        if self.portfolio is not None and self._prices_cache is not None and len(self._prices_cache) > 0:
            price = float(self._prices_cache.iloc[-1])
            pv = self.portfolio.value({self.config.symbol: price})
            cash = self.portfolio.cash
            position = self.portfolio.positions.get(self.config.symbol, 0.0)
        if self.overlay is not None and self.overlay.history:
            drawdown = self.overlay.history[-1].drawdown

        return {
            "session_id": self.session_id,
            "status": "running" if self._running else "stopped",
            "symbol": self.config.symbol,
            "model_name": self.config.model_name,
            "portfolio_value": pv,
            "cash": cash,
            "position": position,
            "bar_index": self._bar_index,
            "drawdown": drawdown,
            "is_halted": self.overlay.is_halted if self.overlay else False,
            "simulated": True,
        }

    # ------------------------------------------------------------------ #
    # Background thread
    # ------------------------------------------------------------------ #

    def _run(self) -> None:
        """Main loop: tick on schedule until stopped."""
        while not self._stop_event.is_set():
            try:
                self.tick()
            except Exception as exc:
                logger.exception("Paper trading tick failed: %s", exc)
            self._stop_event.wait(timeout=self.config.interval_seconds)

    # ------------------------------------------------------------------ #
    # Core tick logic
    # ------------------------------------------------------------------ #

    def tick(self) -> PaperTickResult | None:
        """Process one bar: pull → build state → predict → risk → fill → persist.

        Returns ``None`` when there is no new bar to process.
        """
        # 1. Pull latest bars from DB.
        loader = DataLoader(self._session)
        bars = loader.load_symbol(self.config.symbol)
        if bars.empty:
            logger.warning("No bars for symbol %s", self.config.symbol)
            return None

        # Keep only the most recent n_history_bars for efficiency.
        if len(bars) > self.config.n_history_bars:
            bars = bars.iloc[-self.config.n_history_bars:]

        # 2. Engineer features.
        engineer = FeatureEngineer()
        fm = engineer.transform(bars, include_target=False)
        features = fm.features
        prices = bars["close"].reindex(features.index)

        if len(features) <= self.config.lookback_window:
            logger.warning("Not enough feature bars (%d) for lookback %d",
                           len(features), self.config.lookback_window)
            return None

        norm_mean = self._normalize_mean if self._normalize_mean is not None else features.mean()
        norm_std = self._normalize_std if self._normalize_std is not None else features.std()

        # 3. Build observation using the latest lookback window.
        latest_idx = len(features) - 1
        if latest_idx < self.config.lookback_window:
            return None

        # Build a single-step env with the latest data for observation construction.
        # We use the last (lookback + 1) bars so the env can produce one observation.
        env = TradingEnv(
            features=features,
            prices=prices,
            cost_model=self.cost_model,
            reward_fn=LogReturnReward(),
            lookback_window=self.config.lookback_window,
            max_position=self.config.max_position,
            normalize_mean=norm_mean,
            normalize_std=norm_std,
            symbol=self.config.symbol,
        )
        obs, _ = env.reset(options={"initial_capital": self.config.initial_capital})

        # Move the env to the latest bar by stepping through (no trades, just to
        # get the latest observation). We step with action=0 (hold) until we reach
        # the last bar.
        # Actually, a simpler approach: construct the observation directly from
        # the feature array (which is already normalised inside the env).
        # The env's _feat array is normalised; we take the last `lookback` rows.
        feat_arr = env._feat  # (T, n_features), normalised
        latest_price = float(prices.iloc[-1])

        # Current portfolio weight.
        if self.portfolio is not None:
            pv = self.portfolio.value({self.config.symbol: latest_price})
            current_weight = self.portfolio.weight(self.config.symbol, {self.config.symbol: latest_price})
        else:
            pv = self.config.initial_capital
            current_weight = 0.0

        # Build observation: flattened lookback window + current weight.
        start = latest_idx - self.config.lookback_window
        window = feat_arr[start:latest_idx].flatten()
        obs_vec = np.concatenate([window, [current_weight]]).astype(np.float32)

        # 4. Get agent action.
        action, _ = self._model.predict(obs_vec, deterministic=True)
        raw_weight = float(np.clip(np.asarray(action).flatten()[0], -1.0, 1.0)) * self.config.max_position

        # 5. Pass through risk overlay.
        risk_action_str = "passthrough"
        adjusted_weight = raw_weight
        drawdown = 0.0
        is_halted = False
        if self.overlay is not None:
            snap = self.overlay.update(self.config.symbol, raw_weight, pv)
            adjusted_weight = snap.adjusted_weights[self.config.symbol]
            risk_action_str = snap.action.value
            drawdown = snap.drawdown
            is_halted = snap.is_halted

        # 6. Fill via simulated broker.
        fill = self.broker.fill(self.config.symbol, adjusted_weight, latest_price)

        # Update session current value.
        pv_after = fill.portfolio_value_after
        if self._db_session is not None:
            self._db_session.current_value = pv_after

        # 7. Persist order (simulated).
        ts = pd.Timestamp(prices.index[-1]).to_pydatetime()
        if fill.filled:
            self._session.add(PaperTrade(
                session_id=self._db_session.id,  # type: ignore[arg-type]
                timestamp=ts,
                symbol=self.config.symbol,
                side=fill.side,
                quantity=fill.quantity,
                price=fill.execution_price,
                fee=fill.fee,
                slippage=fill.slippage,
                simulated=1,
                risk_action=risk_action_str,
            ))

        # 8. Persist portfolio snapshot (simulated).
        self._session.add(PortfolioSnapshot(
            session_id=self._db_session.id,  # type: ignore[arg-type]
            timestamp=ts,
            portfolio_value=pv_after,
            cash=fill.cash_after,
            position=fill.position_after,
            weight=current_weight,
            drawdown=drawdown,
            risk_action=risk_action_str,
            simulated=1,
        ))
        self._session.commit()

        self._bar_index += 1
        self._prices_cache = prices

        result = PaperTickResult(
            timestamp=str(prices.index[-1]),
            bar_index=self._bar_index,
            raw_action=raw_weight,
            risk_action=risk_action_str,
            adjusted_weight=adjusted_weight,
            fill=fill,
            portfolio_value=pv_after,
            drawdown=drawdown,
            is_halted=is_halted,
        )
        logger.info(
            "Paper tick: bar=%d ts=%s action=%.3f risk=%s weight=%.3f pv=%.2f",
            self._bar_index, result.timestamp, raw_weight,
            risk_action_str, adjusted_weight, pv_after,
        )
        return result

    # ------------------------------------------------------------------ #
    # Run N ticks synchronously (for testing without the scheduler)
    # ------------------------------------------------------------------ #

    def run_ticks(self, n_ticks: int) -> list[PaperTickResult]:
        """Run *n_ticks* ticks synchronously without the background thread.

        Useful for testing.  Does NOT start the scheduler thread.
        """
        # Initialise without starting the thread.
        self.session_id = uuid.uuid4().hex[:12]
        self._bar_index = 0
        self.portfolio = Portfolio(initial_capital=self.config.initial_capital)
        self.broker = SimulatedBroker(self.portfolio, self.cost_model)
        if self.overlay is not None:
            self.overlay.reset()

        self._db_session = PaperTradeSession(
            session_id=self.session_id,
            agent_type=self.config.model_name,
            symbol=self.config.symbol,
            status="running",
            initial_capital=self.config.initial_capital,
            current_value=self.config.initial_capital,
            simulated=1,
        )
        self._session.add(self._db_session)
        self._session.commit()

        results: list[PaperTickResult] = []
        for _ in range(n_ticks):
            r = self.tick()
            if r is not None:
                results.append(r)

        if self._db_session is not None:
            self._db_session.status = "completed"
            self._session.commit()
        return results


# ---------------------------------------------------------------------------
# In-process loop registry (for the API toggle endpoint)
# ---------------------------------------------------------------------------

_active_loops: dict[str, PaperTradingLoop] = {}


def get_active_loop(session_id: str) -> PaperTradingLoop | None:
    """Return the active loop for *session_id*, or ``None``."""
    return _active_loops.get(session_id)


def stop_active_loop(session_id: str) -> bool:
    """Stop and remove the active loop for *session_id*.

    Returns ``True`` if a loop was found and stopped.
    """
    loop = _active_loops.pop(session_id, None)
    if loop is not None:
        loop.stop()
        return True
    return False


def register_loop(session_id: str, loop: PaperTradingLoop) -> None:
    """Register a running loop so it can be stopped later."""
    _active_loops[session_id] = loop
