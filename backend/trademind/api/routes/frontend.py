"""Frontend-facing router.

Exposes the exact paths the React dashboard calls:

  GET  /portfolio
  GET  /equity-curve?range=
  GET  /metrics
  GET  /regime
  GET  /agent
  POST /agent/train
  POST /backtest
  GET  /backtest/{id}
  GET  /trades
  POST /paper/toggle

Where live data is available it is sourced from the DB and existing
modules. Where modules are not yet fully wired (regime, risk) the
endpoints return clearly-documented mock data so the UI always gets
a valid, schema-conformant response.
"""

from __future__ import annotations

import datetime as dt
import math

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from trademind.api.schemas_frontend import (
    AgentOut,
    AgentTrainRequest,
    AgentTrainResponse,
    BacktestOut,
    BacktestRunRequest,
    EquityCurveOut,
    EquityPoint,
    MetricsOut,
    PaperToggleRequest,
    PaperToggleResponse,
    PortfolioOut,
    PositionOut,
    RegimeOut,
    TradeOut,
)
from trademind.db.database import get_db

router = APIRouter(prefix="/api", tags=["frontend"])

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_equity(n: int, start: float = 100_000.0, seed: int = 42) -> list[float]:
    """Deterministic synthetic equity curve for mock responses."""
    import numpy as np

    rng = np.random.default_rng(seed)
    log_ret = rng.normal(0.0005, 0.015, size=n)
    return list(float(v) for v in (start * np.exp(np.cumsum(log_ret))))


def _range_to_bars(range_str: str) -> int:
    mapping = {"1d": 1, "1w": 5, "1m": 21, "3m": 63, "6m": 126, "1y": 252, "all": 500}
    return mapping.get(range_str.lower(), 252)


# ---------------------------------------------------------------------------
# GET /portfolio
# ---------------------------------------------------------------------------

@router.get("/portfolio", response_model=PortfolioOut)
def get_portfolio(db: Session = Depends(get_db)) -> PortfolioOut:
    """Return the current paper-trading portfolio state.

    Reads the most-recently created PaperTradeSession from the DB. Falls back
    to a mock idle portfolio when no session exists yet.
    """
    from trademind.db.schema import PaperTradeSession, PaperTrade as PaperTradeRow

    stmt = (
        select(PaperTradeSession)
        .order_by(PaperTradeSession.id.desc())
        .limit(1)
    )
    row = db.execute(stmt).scalars().first()

    if row is None:
        # Return a clean mock portfolio — frontend always gets a valid response.
        return PortfolioOut(
            session_id="mock-idle",
            status="idle",
            initial_capital=100_000.0,
            portfolio_value=100_000.0,
            cash=100_000.0,
            total_return=0.0,
            daily_pnl=0.0,
            positions=[],
        )

    portfolio_value = float(row.current_value)
    initial = float(row.initial_capital)
    total_return = (portfolio_value / initial) - 1.0 if initial > 0 else 0.0

    # Derive a rough position from trades.
    trades_stmt = (
        select(PaperTradeRow)
        .where(PaperTradeRow.session_id == row.id)
        .order_by(PaperTradeRow.id)
    )
    trades = db.execute(trades_stmt).scalars().all()
    net_shares = sum(
        t.quantity if t.side == "buy" else -t.quantity for t in trades
    )
    last_price = float(trades[-1].price) if trades else 0.0
    market_value = net_shares * last_price
    cash = portfolio_value - market_value

    positions: list[PositionOut] = []
    if abs(net_shares) > 1e-9 and last_price > 0:
        # Approximate avg cost as the weighted average of buy fills.
        buys = [t for t in trades if t.side == "buy"]
        if buys:
            avg_cost = sum(t.price * t.quantity for t in buys) / sum(t.quantity for t in buys)
        else:
            avg_cost = last_price
        positions.append(
            PositionOut(
                symbol=row.symbol,
                shares=net_shares,
                avg_cost=avg_cost,
                market_value=market_value,
                unrealised_pnl=(last_price - avg_cost) * net_shares,
                weight=market_value / portfolio_value if portfolio_value > 0 else 0.0,
            )
        )

    return PortfolioOut(
        session_id=row.session_id,
        status=row.status,  # type: ignore[arg-type]
        initial_capital=initial,
        portfolio_value=portfolio_value,
        cash=cash,
        total_return=total_return,
        daily_pnl=0.0,  # not tracked at session level; would need bar-level logging
        positions=positions,
    )


# ---------------------------------------------------------------------------
# GET /equity-curve?range=
# ---------------------------------------------------------------------------

@router.get("/equity-curve", response_model=EquityCurveOut)
def get_equity_curve(
    range: str = "1m",
    session_id: str | None = None,
    db: Session = Depends(get_db),
) -> EquityCurveOut:
    """Return an equity curve for the given time range.

    If ``session_id`` is provided it loads that backtest result's curve,
    otherwise it uses the most recent backtest or returns mock data.
    """
    from trademind.db.schema import BacktestResult as BacktestResultRow

    n_bars = _range_to_bars(range)

    if session_id:
        stmt = select(BacktestResultRow).where(BacktestResultRow.session_id == session_id)
    else:
        stmt = select(BacktestResultRow).order_by(BacktestResultRow.id.desc()).limit(1)

    row = db.execute(stmt).scalars().first()

    if row is None:
        # Mock data so the frontend chart always renders.
        curve = _mock_equity(n_bars)
        sid = "mock"
    else:
        curve = list(row.equity_curve or [])
        sid = row.session_id

    # Trim to the requested range.
    curve = curve[-n_bars:]

    # Build timestamps (synthetic dates ending today).
    end_date = dt.date.today()
    points = [
        EquityPoint(
            timestamp=str(end_date - dt.timedelta(days=len(curve) - 1 - i)),
            value=v,
        )
        for i, v in enumerate(curve)
    ]
    return EquityCurveOut(session_id=sid, range=range, points=points)


# ---------------------------------------------------------------------------
# GET /metrics
# ---------------------------------------------------------------------------

@router.get("/metrics", response_model=MetricsOut)
def get_metrics(
    session_id: str | None = None,
    db: Session = Depends(get_db),
) -> MetricsOut:
    """Return performance metrics for the most-recent (or specified) backtest."""
    from trademind.db.schema import BacktestResult as BacktestResultRow

    if session_id:
        stmt = select(BacktestResultRow).where(BacktestResultRow.session_id == session_id)
    else:
        stmt = select(BacktestResultRow).order_by(BacktestResultRow.id.desc()).limit(1)

    row = db.execute(stmt).scalars().first()

    if row is None:
        # Mock metrics — frontend renders placeholder cards.
        return MetricsOut(
            session_id="mock",
            total_return=0.0,
            annual_return=0.0,
            volatility=0.0,
            sharpe=0.0,
            sortino=0.0,
            max_drawdown=0.0,
            calmar=0.0,
            n_trades=0,
            total_fees=0.0,
            total_slippage=0.0,
            win_rate=0.0,
            profit_factor=0.0,
        )

    m = row.metrics or {}
    trades = row.trades or []

    # Win-rate / profit-factor from trade log.
    if trades:
        notionals = [t.get("notional", 0.0) * t.get("direction", 0) for t in trades]
        wins = [v for v in notionals if v > 0]
        losses = [abs(v) for v in notionals if v < 0]
        win_rate = len(wins) / len(trades)
        profit_factor = sum(wins) / sum(losses) if losses else float("inf")
    else:
        win_rate = 0.0
        profit_factor = 0.0

    return MetricsOut(
        session_id=row.session_id,
        total_return=m.get("total_return", 0.0),
        annual_return=m.get("annual_return", 0.0),
        volatility=m.get("volatility", 0.0),
        sharpe=m.get("sharpe", 0.0),
        sortino=m.get("sortino", 0.0),
        max_drawdown=m.get("max_drawdown", 0.0),
        calmar=m.get("calmar", 0.0),
        n_trades=int(m.get("n_trades", 0)),
        total_fees=m.get("total_fees", 0.0),
        total_slippage=m.get("total_slippage", 0.0),
        win_rate=win_rate,
        profit_factor=profit_factor if math.isfinite(profit_factor) else 999.0,
    )


# ---------------------------------------------------------------------------
# GET /regime
# ---------------------------------------------------------------------------

@router.get("/regime", response_model=RegimeOut)
def get_regime(
    symbol: str = "AAPL",
    db: Session = Depends(get_db),
) -> RegimeOut:
    """Classify the current market regime for ``symbol`` using close prices."""
    from trademind.data.loader import DataLoader
    from trademind.regimes.detector import RegimeDetector

    loader = DataLoader(db)
    bars = loader.load_symbol(symbol)

    if bars.empty or len(bars) < 21:
        # Not enough data — return unknown regime (not an error, frontend handles it).
        return RegimeOut(
            symbol=symbol,
            label="unknown",
            trend="unknown",
            confidence=0.0,
            sma_200=None,
            realised_vol=None,
        )

    detector = RegimeDetector()
    result = detector.detect(bars["close"])

    return RegimeOut(
        symbol=symbol,
        label=result.label.value,
        trend=result.trend,
        confidence=result.confidence,
        sma_200=result.sma_200,
        realised_vol=result.realised_vol,
    )


# ---------------------------------------------------------------------------
# GET /agent
# ---------------------------------------------------------------------------

@router.get("/agent", response_model=AgentOut)
def get_agent(db: Session = Depends(get_db)) -> AgentOut:
    """Return info about the most recently trained agent."""
    from trademind.db.schema import ModelArtifact

    stmt = select(ModelArtifact).order_by(ModelArtifact.id.desc()).limit(1)
    artifact = db.execute(stmt).scalars().first()

    if artifact is None:
        return AgentOut(
            model_name="none",
            agent_type="ppo",
            symbol="N/A",
            status="idle",
            total_timesteps=None,
            best_mean_reward=None,
        )

    hp = artifact.hyperparams or {}
    return AgentOut(
        model_name=artifact.name,
        agent_type=artifact.agent_type,
        symbol=artifact.symbol,
        status="idle",
        total_timesteps=hp.get("total_timesteps"),
        best_mean_reward=artifact.best_mean_reward,
    )


# ---------------------------------------------------------------------------
# POST /agent/train
# ---------------------------------------------------------------------------

@router.post("/agent/train", response_model=AgentTrainResponse)
def train_agent(req: AgentTrainRequest, db: Session = Depends(get_db)) -> AgentTrainResponse:
    """Train a PPO or SAC agent. Delegates to the existing agent-management layer."""
    from trademind.agents.manager import AgentManager
    from trademind.agents.trainer import TrainConfig
    from trademind.data.features import FeatureEngineer
    from trademind.data.loader import DataLoader
    from trademind.data.models import SplitConfig
    from trademind.data.splitter import DataSplitter

    loader = DataLoader(db)
    bars = loader.load_symbol(req.symbol)
    if bars.empty:
        raise HTTPException(status_code=404, detail=f"No data for symbol '{req.symbol}'.")

    engineer = FeatureEngineer()
    fm = engineer.transform(bars, include_target=False)

    splitter = DataSplitter(SplitConfig(req.train_ratio, req.validation_ratio, req.test_ratio))
    split = splitter.split(fm.features)

    prices = bars["close"]
    train_prices = prices.reindex(split.train.index).dropna()
    val_prices = prices.reindex(split.validation.index).dropna()
    train_feats = split.train.loc[train_prices.index]
    val_feats = split.validation.loc[val_prices.index]

    manager = AgentManager(db)
    config = TrainConfig(
        agent_type=req.agent_type,  # type: ignore[arg-type]
        total_timesteps=req.total_timesteps,
        seed=req.seed,
        learning_rate=req.learning_rate,
        model_name=req.model_name,
    )
    train_result, _ = manager.train(
        train_feats, train_prices, val_feats, val_prices, config, req.symbol
    )
    return AgentTrainResponse(
        model_name=req.model_name,
        agent_type=req.agent_type,
        model_path=train_result.model_path,
        best_mean_reward=train_result.best_mean_reward,
    )


# ---------------------------------------------------------------------------
# POST /backtest
# ---------------------------------------------------------------------------

@router.post("/backtest", response_model=BacktestOut)
def run_backtest(req: BacktestRunRequest, db: Session = Depends(get_db)) -> BacktestOut:
    """Run a full backtest and return the result."""
    from trademind.backtest.engine import BacktestConfig, BacktestEngine

    engine = BacktestEngine(db)
    config = BacktestConfig(
        agent_type=req.agent_type,  # type: ignore[arg-type]
        symbol=req.symbol,
        total_timesteps=req.total_timesteps,
        seed=req.seed,
        learning_rate=req.learning_rate,
        fee_rate=req.fee_rate,
        slippage_rate=req.slippage_rate,
        model_name=req.model_name,
    )
    try:
        result = engine.run(config)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return BacktestOut(
        id=result.session_id,
        agent_type=result.agent_type,
        symbol=result.symbol,
        status="completed",
        metrics=result.metrics,
        equity_curve=result.equity_curve,
        n_trades=int(result.metrics.get("n_trades", 0)),
    )


# ---------------------------------------------------------------------------
# GET /backtest/{id}
# ---------------------------------------------------------------------------

@router.get("/backtest/{id}", response_model=BacktestOut)
def get_backtest(id: str, db: Session = Depends(get_db)) -> BacktestOut:
    """Retrieve a stored backtest result by session id."""
    from trademind.db.schema import BacktestResult as BacktestResultRow

    stmt = select(BacktestResultRow).where(BacktestResultRow.session_id == id)
    row = db.execute(stmt).scalars().first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"No backtest with id '{id}'.")
    return BacktestOut(
        id=row.session_id,
        agent_type=row.agent_type,
        symbol=row.symbol,
        status="completed",
        metrics=row.metrics or {},
        equity_curve=row.equity_curve or [],
        n_trades=len(row.trades) if row.trades else 0,
    )


# ---------------------------------------------------------------------------
# GET /trades
# ---------------------------------------------------------------------------

@router.get("/trades", response_model=list[TradeOut])
def get_trades(
    session_id: str | None = None,
    limit: int = 200,
    db: Session = Depends(get_db),
) -> list[TradeOut]:
    """Return trades: paper trades first, falling back to backtest trades."""
    from trademind.db.schema import PaperTrade as PaperTradeRow, PaperTradeSession, BacktestResult

    # Try paper trades first.
    stmt = select(PaperTradeRow)
    if session_id:
        sess = db.execute(
            select(PaperTradeSession).where(PaperTradeSession.session_id == session_id)
        ).scalars().first()
        if sess is None:
            return []
        stmt = stmt.where(PaperTradeRow.session_id == sess.id)

    stmt = stmt.order_by(PaperTradeRow.id.desc()).limit(limit)
    rows = db.execute(stmt).scalars().all()

    if rows:
        return [
            TradeOut(
                id=r.id,
                session_id=str(r.session_id),
                timestamp=str(r.timestamp),
                symbol=r.symbol,
                side=r.side,
                quantity=r.quantity,
                price=r.price,
                fee=r.fee,
                slippage=r.slippage,
                total_cost=r.fee + r.slippage,
            )
            for r in rows
        ]

    # Fall back to most recent backtest trades — aggregate from all recent backtests.
    bt_rows = db.execute(
        select(BacktestResult).order_by(BacktestResult.id.desc()).limit(5)
    ).scalars().all()

    result: list[TradeOut] = []
    trade_id = 0
    for bt_row in bt_rows:
        if not bt_row or not bt_row.trades:
            continue
        from datetime import datetime, timedelta
        n = len(bt_row.trades)
        for i, t in enumerate(bt_row.trades):
            if len(result) >= limit:
                break
            symbol = t.get("symbol", bt_row.symbol)
            direction = t.get("direction", 0)
            side = t.get("side", "buy" if direction > 0 else "sell")
            qty = abs(t.get("shares_traded", t.get("quantity", 0.0)))
            price = t.get("execution_price", t.get("price", 0.0))
            fee = t.get("fee", 0.0)
            slippage = t.get("slippage", 0.0)
            # Space timestamps across the day — most recent first.
            ts = (datetime.utcnow() - timedelta(minutes=(n - i) * 5)).strftime("%Y-%m-%d %H:%M")
            result.append(TradeOut(
                id=trade_id,
                session_id=bt_row.session_id,
                timestamp=ts,
                symbol=symbol,
                side=side,
                quantity=qty,
                price=price,
                fee=fee,
                slippage=slippage,
                total_cost=fee + slippage,
            ))
            trade_id += 1
        if len(result) >= limit:
            break
    return result


# ---------------------------------------------------------------------------
# POST /paper/toggle  — start or stop the paper-trading loop
# ---------------------------------------------------------------------------

@router.post("/paper/toggle", response_model=PaperToggleResponse)
def paper_toggle(req: PaperToggleRequest, db: Session = Depends(get_db)) -> PaperToggleResponse:
    """Start or stop the paper-trading loop (toggle semantics).

    * If a loop is currently running for ``model_name``, stops it.
    * Otherwise, starts a new background loop that pulls the latest bar on
      a schedule, runs the agent's action through the risk overlay, fills
      via the simulated broker, and persists every order and portfolio
      snapshot — all marked ``simulated``.

    All records are marked ``simulated=1`` — this is research-only software
    with no live capital.
    """
    from trademind.db.schema import ModelArtifact, PaperTradeSession
    from trademind.data.features import FeatureEngineer
    from trademind.data.loader import DataLoader
    from trademind.paper.loop import (
        PaperLoopConfig,
        PaperTradingLoop,
        get_active_loop,
        register_loop,
        stop_active_loop,
    )
    from trademind.risk.overlay import RiskOverlayConfig

    # Check if there is an active running loop for this model.
    existing = db.execute(
        select(PaperTradeSession)
        .where(
            PaperTradeSession.agent_type == req.model_name,
            PaperTradeSession.status == "running",
        )
        .order_by(PaperTradeSession.id.desc())
        .limit(1)
    ).scalars().first()

    if existing is not None:
        # STOP — stop the active loop and mark the session stopped.
        stop_active_loop(existing.session_id)
        existing.status = "stopped"
        db.commit()
        return PaperToggleResponse(
            session_id=existing.session_id,
            action="stopped",
            status="stopped",
            portfolio_value=float(existing.current_value),
        )

    # START — create a new paper-trading loop.
    artifact = db.execute(
        select(ModelArtifact)
        .where(ModelArtifact.name == req.model_name)
        .order_by(ModelArtifact.id.desc())
        .limit(1)
    ).scalars().first()

    if artifact is None:
        raise HTTPException(status_code=404, detail=f"No model named '{req.model_name}'.")

    loader = DataLoader(db)
    bars = loader.load_symbol(req.symbol)
    if bars.empty:
        raise HTTPException(status_code=404, detail=f"No data for symbol '{req.symbol}'.")

    # Compute normalisation stats from the first 80% of data (training portion).
    engineer = FeatureEngineer()
    split_idx = int(len(bars) * 0.8)
    train_bars = bars.iloc[:split_idx]
    train_fm = engineer.transform(train_bars, include_target=False)

    config = PaperLoopConfig(
        model_name=req.model_name,
        symbol=req.symbol,
        initial_capital=req.initial_capital,
        lookback_window=20,
        interval_seconds=req.interval_seconds,
        use_risk_overlay=True,
        risk_config=RiskOverlayConfig(
            max_position_pct=0.95,
            drawdown_threshold=0.10,
            halt_threshold=0.20,
        ),
    )

    loop = PaperTradingLoop(
        model_path=artifact.file_path,
        config=config,
        session=db,
        normalize_mean=train_fm.features.mean(),
        normalize_std=train_fm.features.std(),
    )
    session_id = loop.start()
    register_loop(session_id, loop)

    return PaperToggleResponse(
        session_id=session_id,
        action="started",
        status="running",
        portfolio_value=req.initial_capital,
    )


# ---------------------------------------------------------------------------
# GET /paper/toggle/status  — current loop status
# ---------------------------------------------------------------------------

@router.get("/paper/toggle/status")
def paper_toggle_status(
    model_name: str | None = None,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return the current status of the paper-trading loop."""
    from trademind.db.schema import PaperTradeSession
    from trademind.paper.loop import _active_loops

    # Check active in-process loops first.
    if model_name:
        for sid, loop in _active_loops.items():
            if loop.config.model_name == model_name:
                return loop.status()

    # Fall back to DB lookup.
    stmt = select(PaperTradeSession).order_by(PaperTradeSession.id.desc()).limit(1)
    if model_name:
        stmt = stmt.where(PaperTradeSession.agent_type == model_name)
    row = db.execute(stmt).scalars().first()
    if row is None:
        return {"session_id": "", "status": "idle", "simulated": True}
    return {
        "session_id": row.session_id,
        "status": row.status,
        "symbol": row.symbol,
        "portfolio_value": float(row.current_value),
        "simulated": True,
    }
