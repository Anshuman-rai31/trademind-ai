"""Pydantic schemas for the frontend-facing REST endpoints.

These mirror exactly what the React dashboard expects. Where real data is
available it is sourced from the DB / modules; where it is not yet wired,
the endpoints return clearly-labelled mock data.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


# ------------------------------------------------------------------ #
# GET /portfolio
# ------------------------------------------------------------------ #
class PositionOut(BaseModel):
    symbol: str
    shares: float
    avg_cost: float
    market_value: float
    unrealised_pnl: float
    weight: float  # fraction of portfolio (0–1)


class PortfolioOut(BaseModel):
    session_id: str
    status: Literal["running", "stopped", "idle"]
    initial_capital: float
    portfolio_value: float
    cash: float
    total_return: float       # fraction
    daily_pnl: float          # fraction
    positions: list[PositionOut]


# ------------------------------------------------------------------ #
# GET /equity-curve?range=
# ------------------------------------------------------------------ #
class EquityPoint(BaseModel):
    timestamp: str
    value: float


class EquityCurveOut(BaseModel):
    session_id: str
    range: str
    points: list[EquityPoint]


# ------------------------------------------------------------------ #
# GET /metrics
# ------------------------------------------------------------------ #
class MetricsOut(BaseModel):
    session_id: str
    total_return: float
    annual_return: float
    volatility: float
    sharpe: float
    sortino: float
    max_drawdown: float
    calmar: float
    n_trades: int
    total_fees: float
    total_slippage: float
    win_rate: float           # fraction of profitable trades
    profit_factor: float      # gross profit / gross loss


# ------------------------------------------------------------------ #
# GET /regime
# ------------------------------------------------------------------ #
class RegimeOut(BaseModel):
    symbol: str
    label: str
    trend: str
    confidence: float
    sma_200: float | None
    realised_vol: float | None


class RegimeTimelinePoint(BaseModel):
    timestamp: str
    label: str


class RegimeTimelineOut(BaseModel):
    symbol: str
    method: str           # "rule_based" | "kmeans" | "hmm"
    n_bars: int
    timeline: list[RegimeTimelinePoint]
    cluster_stats: dict[str, object]


class RegimeFitRequest(BaseModel):
    symbol: str = "AAPL"
    method: str = Field(default="hmm", pattern="^(kmeans|hmm|both)$")
    n_clusters: int = Field(default=3, ge=2, le=10)
    train_ratio: float = 0.7
    random_state: int = 42


# ------------------------------------------------------------------ #
# GET /agent   (active agent snapshot)
# ------------------------------------------------------------------ #
class AgentOut(BaseModel):
    model_name: str
    agent_type: str
    symbol: str
    status: Literal["idle", "training", "predicting", "paper_running"]
    total_timesteps: int | None
    best_mean_reward: float | None


# ------------------------------------------------------------------ #
# POST /agent/train
# ------------------------------------------------------------------ #
class AgentTrainRequest(BaseModel):
    agent_type: str = Field(default="ppo", pattern="^(ppo|sac)$")
    symbol: str = "AAPL"
    total_timesteps: int = 50_000
    seed: int = 42
    learning_rate: float = 3e-4
    model_name: str = "model"
    train_ratio: float = 0.6
    validation_ratio: float = 0.2
    test_ratio: float = 0.2


class AgentTrainResponse(BaseModel):
    model_name: str
    agent_type: str
    model_path: str
    best_mean_reward: float | None = None


# ------------------------------------------------------------------ #
# POST /backtest   &   GET /backtest/{id}
# ------------------------------------------------------------------ #
class BacktestRunRequest(BaseModel):
    agent_type: str = Field(default="ppo", pattern="^(ppo|sac)$")
    symbol: str = "AAPL"
    total_timesteps: int = 50_000
    seed: int = 42
    learning_rate: float = 3e-4
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    model_name: str = "backtest_model"


class BacktestOut(BaseModel):
    id: str                    # session_id
    agent_type: str
    symbol: str
    status: str
    metrics: dict[str, float]
    equity_curve: list[float]
    n_trades: int


# ------------------------------------------------------------------ #
# GET /trades
# ------------------------------------------------------------------ #
class TradeOut(BaseModel):
    id: int
    session_id: str
    timestamp: str
    symbol: str
    side: str          # "buy" | "sell"
    quantity: float
    price: float
    fee: float
    slippage: float
    total_cost: float


# ------------------------------------------------------------------ #
# POST /paper/toggle
# ------------------------------------------------------------------ #
class PaperToggleRequest(BaseModel):
    model_name: str
    symbol: str = "AAPL"
    initial_capital: float = 100_000.0
    interval_seconds: float = 60.0


class PaperToggleResponse(BaseModel):
    session_id: str
    action: Literal["started", "stopped"]
    status: str
    portfolio_value: float
