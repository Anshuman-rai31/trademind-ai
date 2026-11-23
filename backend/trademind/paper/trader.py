"""Paper-trading engine: step-by-step simulated execution against a model.

Unlike the backtest (which evaluates an already-trained model over a fixed
test window in one shot), the paper trader exposes a bar-by-bar ``step``
interface so it can be driven by a live data feed in the API layer. Every
trade is recorded in the ``paper_trades`` table for auditability.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from trademind.agents.trainer import Trainer
from trademind.config import settings
from trademind.db.schema import PaperTrade, PaperTradeSession
from trademind.env.fees import TransactionCostModel
from trademind.env.portfolio import Portfolio
from trademind.env.rewards import LogReturnReward
from trademind.env.trading_env import TradingEnv
from trademind.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class PaperTraderConfig:
    """Configuration for a paper-trading session."""

    model_name: str
    symbol: str = "AAPL"
    initial_capital: float = 100_000.0
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    lookback_window: int = 20
    max_position: float = 1.0


@dataclass
class PaperTraderState:
    """Snapshot of the paper trader after each bar."""

    timestamp: str
    portfolio_value: float
    cash: float
    position: float
    weight: float
    action: float
    trade_executed: bool
    fee: float
    slippage: float


class PaperTrader:
    """Simulated trader that applies a trained model bar by bar."""

    def __init__(
        self,
        model_path: str,
        normalize_mean: pd.Series | None = None,
        normalize_std: pd.Series | None = None,
        session: Session | None = None,
        config: PaperTraderConfig | None = None,
    ) -> None:
        self.config = config or PaperTraderConfig(model_name="paper")
        self._session = session
        self.trainer = Trainer()
        self.cost_model = TransactionCostModel(
            fee_rate=self.config.fee_rate, slippage_rate=self.config.slippage_rate
        )
        self._model = self.trainer._load_model(model_path)
        self._normalize_mean = normalize_mean
        self._normalize_std = normalize_std
        self._env: TradingEnv | None = None
        self._obs: np.ndarray | None = None
        self._done = False
        self.session_id = ""
        self._db_session_obj: PaperTradeSession | None = None

    def _ensure_session(self) -> Session:
        if self._session is None:
            from trademind.db.database import db_session

            self._ctx = db_session()
            self._session = self._ctx.__enter__()
        return self._session

    def start(self, features: pd.DataFrame, prices: pd.Series) -> str:
        """Initialise the trader with a feature matrix and price series.

        Returns the generated paper-trading session ID.
        """
        import uuid

        self.session_id = uuid.uuid4().hex[:12]
        self._env = TradingEnv(
            features=features,
            prices=prices,
            cost_model=self.cost_model,
            reward_fn=LogReturnReward(),
            lookback_window=self.config.lookback_window,
            max_position=self.config.max_position,
            normalize_mean=self._normalize_mean,
            normalize_std=self._normalize_std,
            symbol=self.config.symbol,
        )
        self._obs, _ = self._env.reset(options={"initial_capital": self.config.initial_capital})
        self._done = False

        db = self._ensure_session()
        self._db_session_obj = PaperTradeSession(
            session_id=self.session_id,
            agent_type=self.config.model_name,
            symbol=self.config.symbol,
            status="running",
            initial_capital=self.config.initial_capital,
            current_value=self.config.initial_capital,
        )
        db.add(self._db_session_obj)
        db.commit()
        return self.session_id

    def step(self) -> PaperTraderState | None:
        """Process the next bar: predict, execute, and record the trade."""
        if self._env is None or self._obs is None or self._done:
            return None

        info_before = self._env._info()
        action, _ = self._model.predict(self._obs, deterministic=True)
        action_val = float(np.asarray(action).flatten()[0])

        n_trades_before = len(self._env.trade_log)
        self._obs, _reward, terminated, truncated, info = self._env.step(action)
        self._done = terminated or truncated

        new_trade = None
        if len(self._env.trade_log) > n_trades_before:
            new_trade = self._env.trade_log[-1]

        portfolio_value = float(info["portfolio_value"])
        cash = float(info["cash"])
        position = float(info["position"])
        price = self._env._prices[self._env._step_idx]
        weight = (position * price / portfolio_value) if portfolio_value > 0 else 0.0

        fee = new_trade.cost.fee if new_trade else 0.0
        slippage = new_trade.cost.slippage if new_trade else 0.0

        # Persist the trade.
        if new_trade is not None and abs(new_trade.shares_traded) > 1e-10:
            db = self._ensure_session()
            db.add(
                PaperTrade(
                    session_id=self._db_session_obj.id,  # type: ignore[arg-type]
                    timestamp=pd.Timestamp(self._env.prices.index[self._env._step_idx]).to_pydatetime(),
                    symbol=self.config.symbol,
                    side="buy" if new_trade.direction > 0 else "sell",
                    quantity=abs(new_trade.shares_traded),
                    price=new_trade.execution_price,
                    fee=fee,
                    slippage=slippage,
                )
            )
            if self._db_session_obj is not None:
                self._db_session_obj.current_value = portfolio_value
            db.commit()

        return PaperTraderState(
            timestamp=info.get("timestamp", ""),
            portfolio_value=portfolio_value,
            cash=cash,
            position=position,
            weight=weight,
            action=action_val,
            trade_executed=new_trade is not None and abs(new_trade.shares_traded) > 1e-10,
            fee=fee,
            slippage=slippage,
        )

    def run(self, features: pd.DataFrame, prices: pd.Series) -> list[PaperTraderState]:
        """Run the trader over the entire provided series, returning all states."""
        self.start(features, prices)
        states: list[PaperTraderState] = []
        while True:
            state = self.step()
            if state is None:
                break
            states.append(state)
        if self._db_session_obj is not None:
            self._db_session_obj.status = "completed"
            self._ensure_session().commit()
        return states

    def status(self) -> dict[str, float | str]:
        """Return the current portfolio snapshot."""
        if self._env is None or self._env.portfolio is None:
            return {"session_id": self.session_id, "status": "idle"}
        info = self._env._info()
        return {
            "session_id": self.session_id,
            "status": "completed" if self._done else "running",
            "portfolio_value": float(info["portfolio_value"]),
            "cash": float(info["cash"]),
            "position": float(info["position"]),
        }
