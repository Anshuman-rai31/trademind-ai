"""Pydantic request/response schemas for the REST API."""

from __future__ import annotations

from pydantic import BaseModel, Field


# ------------------------------------------------------------------ #
# Data
# ------------------------------------------------------------------ #
class SyntheticDataRequest(BaseModel):
    symbol: str = "SYNTH"
    n_bars: int = 1000
    start_price: float = 100.0
    mu: float = 0.0005
    sigma: float = 0.015
    seed: int = 42
    start_date: str = "2020-01-01"


class IngestResponse(BaseModel):
    symbol: str
    rows_ingested: int


class CandleOut(BaseModel):
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class SymbolList(BaseModel):
    symbols: list[str]


# ------------------------------------------------------------------ #
# Agents / Training
# ------------------------------------------------------------------ #
class TrainRequest(BaseModel):
    agent_type: str = Field(default="ppo", pattern="^(ppo|sac)$")
    symbol: str = "AAPL"
    total_timesteps: int = 50_000
    seed: int = 42
    learning_rate: float = 3e-4
    model_name: str = "model"
    train_ratio: float = 0.6
    validation_ratio: float = 0.2
    test_ratio: float = 0.2


class TrainResponse(BaseModel):
    model_name: str
    agent_type: str
    model_path: str
    best_mean_reward: float | None = None


class ModelInfo(BaseModel):
    id: int
    name: str
    agent_type: str
    symbol: str
    file_path: str
    best_mean_reward: float | None = None


# ------------------------------------------------------------------ #
# Backtest
# ------------------------------------------------------------------ #
class BacktestRequest(BaseModel):
    agent_type: str = Field(default="ppo", pattern="^(ppo|sac)$")
    symbol: str = "AAPL"
    total_timesteps: int = 50_000
    seed: int = 42
    learning_rate: float = 3e-4
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    bars_per_year: int = 252
    model_name: str = "backtest_model"


class BacktestResponse(BaseModel):
    session_id: str
    agent_type: str
    symbol: str
    metrics: dict[str, float]
    equity_curve: list[float]
    n_trades: int


class BacktestResultOut(BaseModel):
    session_id: str
    agent_type: str
    symbol: str
    metrics: dict[str, float]


# ------------------------------------------------------------------ #
# Paper trading
# ------------------------------------------------------------------ #
class PaperStartRequest(BaseModel):
    model_name: str
    symbol: str = "AAPL"
    initial_capital: float = 100_000.0


class PaperStateOut(BaseModel):
    timestamp: str
    portfolio_value: float
    cash: float
    position: float
    weight: float
    action: float
    trade_executed: bool
    fee: float
    slippage: float


class PaperStatusOut(BaseModel):
    session_id: str
    status: str
    portfolio_value: float
    cash: float
    position: float


class PaperStartResponse(BaseModel):
    session_id: str
    n_steps: int
    final_value: float


# ------------------------------------------------------------------ #
# Walk-forward training
# ------------------------------------------------------------------ #
class WalkForwardRequest(BaseModel):
    agent_type: str = Field(default="ppo", pattern="^(ppo|sac)$")
    symbol: str = "AAPL"
    total_timesteps: int = 50_000
    n_seeds: int = Field(default=5, ge=1, le=20)
    train_bars: int = Field(default=400, ge=50)
    val_bars: int = Field(default=100, ge=20)
    test_bars: int = Field(default=100, ge=20)
    step_bars: int | None = None
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    lookback_window: int = 20
    learning_rate: float = 3e-4
    seeds: list[int] | None = None


class FoldResultOut(BaseModel):
    fold_idx: int
    seed: int
    agent_type: str
    train_start: str
    train_end: str
    val_end: str
    test_end: str
    model_path: str
    best_val_reward: float | None = None
    test_metrics: dict[str, float]
    n_reward_curve_points: int


class WalkForwardJobOut(BaseModel):
    job_id: str
    symbol: str
    agent_type: str
    status: str
    n_folds: int
    n_seeds: int
    mean_metrics: dict[str, float]
    std_metrics: dict[str, float]
    fold_count_completed: int


class WalkForwardJobDetailOut(WalkForwardJobOut):
    folds: list[FoldResultOut]


class RewardCurvesOut(BaseModel):
    job_id: str
    folds: list[dict[str, object]]
    # Each entry: {fold_idx, seed, agent_type, curve: [[ts, reward], ...]}


# ------------------------------------------------------------------ #
# Baselines
# ------------------------------------------------------------------ #
class BaselineRequest(BaseModel):
    symbol: str = "AAPL"
    fast_window: int = Field(default=10, ge=2)
    slow_window: int = Field(default=50, ge=3)
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    initial_capital: float = 100_000.0
    max_position: float = 1.0
    lookback_window: int = 20


class BaselineResultOut(BaseModel):
    name: str
    total_return: float
    final_value: float
    metrics: dict[str, float]
    equity_curve: list[float]
    n_trades: int
