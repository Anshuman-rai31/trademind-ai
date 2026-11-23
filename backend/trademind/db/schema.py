"""SQLAlchemy ORM schema for SQLite persistence."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base shared by all ORM models."""


class Candle(Base):
    """OHLCV market-data bar."""

    __tablename__ = "candles"
    __table_args__ = (
        UniqueConstraint("symbol", "timestamp", name="uq_candle_symbol_timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    open: Mapped[float] = mapped_column(Float, nullable=False)
    high: Mapped[float] = mapped_column(Float, nullable=False)
    low: Mapped[float] = mapped_column(Float, nullable=False)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


class ModelArtifact(Base):
    """Persisted trained RL model metadata."""

    __tablename__ = "model_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    agent_type: Mapped[str] = mapped_column(String(16), nullable=False)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    hyperparams: Mapped[dict] = mapped_column(JSON, default=dict)
    best_mean_reward: Mapped[float | None] = mapped_column(Float, nullable=True)
    train_end: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class BacktestResult(Base):
    """Result of a backtest run, including metrics and equity curve."""

    __tablename__ = "backtest_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    agent_type: Mapped[str] = mapped_column(String(16), nullable=False)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    equity_curve: Mapped[list] = mapped_column(JSON, default=list)
    trades: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PaperTradeSession(Base):
    """A paper-trading session."""

    __tablename__ = "paper_trade_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    agent_type: Mapped[str] = mapped_column(String(16), nullable=False)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="running")
    initial_capital: Mapped[float] = mapped_column(Float, default=100_000.0)
    current_value: Mapped[float] = mapped_column(Float, default=100_000.0)
    simulated: Mapped[int] = mapped_column(Integer, default=1)
    # 1 = simulated (paper trading), 0 = would be live (never used in research mode)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    trades: Mapped[list[PaperTrade]] = relationship(
        "PaperTrade", back_populates="session", cascade="all, delete-orphan"
    )
    snapshots: Mapped[list["PortfolioSnapshot"]] = relationship(
        "PortfolioSnapshot", back_populates="session",
        cascade="all, delete-orphan",
    )


class PaperTrade(Base):
    """An individual paper trade (simulated execution)."""

    __tablename__ = "paper_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("paper_trade_sessions.id"), nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)  # buy / sell
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    fee: Mapped[float] = mapped_column(Float, default=0.0)
    slippage: Mapped[float] = mapped_column(Float, default=0.0)
    simulated: Mapped[int] = mapped_column(Integer, default=1)
    # Every record is marked "simulated" — this is research-only software
    risk_action: Mapped[str | None] = mapped_column(String(16), nullable=True)
    # What the risk overlay did: passthrough/clipped/rescaled/de_risked/halted

    session: Mapped[PaperTradeSession] = relationship("PaperTradeSession", back_populates="trades")


class PortfolioSnapshot(Base):
    """Per-bar portfolio snapshot persisted during paper trading.

    Every snapshot is marked ``simulated=1`` so there is never ambiguity
    about whether a record came from live trading or simulation.
    """

    __tablename__ = "portfolio_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("paper_trade_sessions.id"), nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    portfolio_value: Mapped[float] = mapped_column(Float, nullable=False)
    cash: Mapped[float] = mapped_column(Float, nullable=False)
    position: Mapped[float] = mapped_column(Float, nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=0.0)
    drawdown: Mapped[float] = mapped_column(Float, default=0.0)
    risk_action: Mapped[str | None] = mapped_column(String(16), nullable=True)
    simulated: Mapped[int] = mapped_column(Integer, default=1)

    session: Mapped[PaperTradeSession] = relationship("PaperTradeSession", back_populates="snapshots")


# ---------------------------------------------------------------------------
# Walk-forward training jobs
# ---------------------------------------------------------------------------

class TrainingJob(Base):
    """A walk-forward training job spanning multiple folds and seeds."""

    __tablename__ = "training_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(64), index=True, unique=True, nullable=False)
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    agent_type: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    # pending → running → completed / failed
    n_folds: Mapped[int] = mapped_column(Integer, default=0)
    n_seeds: Mapped[int] = mapped_column(Integer, default=5)
    total_timesteps: Mapped[int] = mapped_column(Integer, default=50_000)
    config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    summary: Mapped[dict] = mapped_column(JSON, default=dict)
    error_msg: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    folds: Mapped[list["TrainingJobFold"]] = relationship(
        "TrainingJobFold", back_populates="job", cascade="all, delete-orphan"
    )


class TrainingJobFold(Base):
    """One fold × one seed within a walk-forward training job."""

    __tablename__ = "training_job_folds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(Integer, ForeignKey("training_jobs.id"), nullable=False)
    fold_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    agent_type: Mapped[str] = mapped_column(String(16), nullable=False)
    model_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    train_start: Mapped[str | None] = mapped_column(String(32), nullable=True)
    train_end: Mapped[str | None] = mapped_column(String(32), nullable=True)
    val_end: Mapped[str | None] = mapped_column(String(32), nullable=True)
    test_end: Mapped[str | None] = mapped_column(String(32), nullable=True)
    best_val_reward: Mapped[float | None] = mapped_column(Float, nullable=True)
    test_metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    reward_curve: Mapped[list] = mapped_column(JSON, default=list)
    # list of (timestep, mean_reward) pairs logged during training
    status: Mapped[str] = mapped_column(String(16), default="pending")

    job: Mapped[TrainingJob] = relationship("TrainingJob", back_populates="folds")


class RegimeTimeline(Base):
    """Persisted regime label series for a symbol and detection method.

    Each row stores the full timeline as a JSON list of
    ``{"timestamp": "...", "label": "..."}`` dicts so the API can serve
    slices without re-running the detector.
    """

    __tablename__ = "regime_timelines"
    __table_args__ = (
        UniqueConstraint(
            "symbol", "method", name="uq_regime_timeline_symbol_method"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    method: Mapped[str] = mapped_column(String(16), nullable=False)
    # "rule_based" | "kmeans" | "hmm"
    timeline: Mapped[list] = mapped_column(JSON, default=list)
    # [{"timestamp": "2020-01-05", "label": "trending"}, ...]
    cluster_stats: Mapped[dict] = mapped_column(JSON, default=dict)
    # cluster_idx → {mean_return, mean_vol, mean_momentum, label}
    n_bars: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ReplayRun(Base):
    """A replay backtest run: agent or baseline evaluated with risk overlay.

    Stores the full equity curve, drawdown series, per-trade table, and all
    computed metrics in JSON columns so the API can serve them without
    recomputation.
    """

    __tablename__ = "replay_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True, unique=True, nullable=False)
    strategy_name: Mapped[str] = mapped_column(String(64), nullable=False)
    # "ppo" | "sac" | "buy_and_hold" | "ma_crossover_10_50" | ...
    strategy_type: Mapped[str] = mapped_column(String(16), nullable=False)
    # "agent" | "baseline"
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    use_risk_overlay: Mapped[int] = mapped_column(Integer, default=0)
    # 0 = no overlay, 1 = overlay active
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    # All compute_full_metrics keys + risk summary
    equity_curve: Mapped[list] = mapped_column(JSON, default=list)
    drawdown_series: Mapped[list] = mapped_column(JSON, default=list)
    trades: Mapped[list] = mapped_column(JSON, default=list)
    # Per-trade table: [{timestamp, symbol, side, quantity, price, fee, slippage, pnl}, ...]
    risk_summary: Mapped[dict] = mapped_column(JSON, default=dict)
    # Risk overlay statistics when active
    config_json: Mapped[dict] = mapped_column(JSON, default=dict)
    n_bars: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
