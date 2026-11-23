"""Backtest routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from trademind.api.schemas import BacktestRequest, BacktestResponse, BacktestResultOut
from trademind.backtest.engine import BacktestConfig, BacktestEngine
from trademind.data.models import SplitConfig
from trademind.db.database import get_db
from trademind.db.schema import BacktestResult as BacktestResultRow

router = APIRouter(prefix="/api/backtest", tags=["backtest"])


@router.post("/run", response_model=BacktestResponse)
def run_backtest(req: BacktestRequest, db: Session = Depends(get_db)) -> BacktestResponse:
    """Run a full end-to-end backtest and return performance metrics."""
    engine = BacktestEngine(db)
    config = BacktestConfig(
        agent_type=req.agent_type,  # type: ignore[arg-type]
        symbol=req.symbol,
        total_timesteps=req.total_timesteps,
        seed=req.seed,
        learning_rate=req.learning_rate,
        fee_rate=req.fee_rate,
        slippage_rate=req.slippage_rate,
        bars_per_year=req.bars_per_year,
        model_name=req.model_name,
    )
    try:
        result = engine.run(config)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return BacktestResponse(
        session_id=result.session_id,
        agent_type=result.agent_type,
        symbol=result.symbol,
        metrics=result.metrics,
        equity_curve=result.equity_curve,
        n_trades=int(result.metrics.get("n_trades", 0)),
    )


@router.get("/results", response_model=list[BacktestResultOut])
def list_backtest_results(db: Session = Depends(get_db)) -> list[BacktestResultOut]:
    stmt = select(BacktestResultRow).order_by(BacktestResultRow.id.desc())
    rows = db.execute(stmt).scalars().all()
    return [
        BacktestResultOut(
            session_id=r.session_id,
            agent_type=r.agent_type,
            symbol=r.symbol,
            metrics=r.metrics,
        )
        for r in rows
    ]


@router.get("/results/{session_id}", response_model=BacktestResponse)
def get_backtest_result(session_id: str, db: Session = Depends(get_db)) -> BacktestResponse:
    stmt = select(BacktestResultRow).where(BacktestResultRow.session_id == session_id)
    row = db.execute(stmt).scalars().first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"No backtest with session_id '{session_id}'.")
    return BacktestResponse(
        session_id=row.session_id,
        agent_type=row.agent_type,
        symbol=row.symbol,
        metrics=row.metrics,
        equity_curve=row.equity_curve,
        n_trades=len(row.trades) if row.trades else 0,
    )
