"""Paper-trading routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from trademind.agents.manager import AgentManager
from trademind.api.schemas import PaperStartRequest, PaperStartResponse, PaperStatusOut
from trademind.data.features import FeatureEngineer
from trademind.data.loader import DataLoader
from trademind.db.database import get_db
from trademind.paper.trader import PaperTrader, PaperTraderConfig

router = APIRouter(prefix="/api/paper", tags=["paper"])


@router.post("/start", response_model=PaperStartResponse)
def start_paper_session(req: PaperStartRequest, db: Session = Depends(get_db)) -> PaperStartResponse:
    """Start a paper-trading session that runs a trained model over stored data."""
    manager = AgentManager(db)
    artifact = manager.get_model(req.model_name)
    if artifact is None:
        raise HTTPException(status_code=404, detail=f"No model named '{req.model_name}'.")

    loader = DataLoader(db)
    bars = loader.load_symbol(req.symbol)
    if bars.empty:
        raise HTTPException(status_code=404, detail=f"No data for symbol '{req.symbol}'.")

    # Use the last 20% of data for paper trading (chronologically last bars).
    split_idx = int(len(bars) * 0.8)
    paper_bars = bars.iloc[split_idx:]
    engineer = FeatureEngineer()
    fm = engineer.transform(paper_bars, include_target=False)

    # Normalisation stats from the *training* portion (first 60%) to avoid leakage.
    train_bars = bars.iloc[:split_idx]
    train_fm = engineer.transform(train_bars, include_target=False)

    trader = PaperTrader(
        model_path=artifact.file_path,
        normalize_mean=train_fm.features.mean(),
        normalize_std=train_fm.features.std(),
        session=db,
        config=PaperTraderConfig(
            model_name=req.model_name,
            symbol=req.symbol,
            initial_capital=req.initial_capital,
        ),
    )
    states = trader.run(fm.features, paper_bars["close"])
    final_value = states[-1].portfolio_value if states else req.initial_capital
    return PaperStartResponse(
        session_id=trader.session_id,
        n_steps=len(states),
        final_value=final_value,
    )


@router.get("/{session_id}/status", response_model=PaperStatusOut)
def paper_status(session_id: str, db: Session = Depends(get_db)) -> PaperStatusOut:
    """Return the current status of a paper-trading session."""
    from trademind.db.schema import PaperTradeSession

    row = db.query(PaperTradeSession).filter(PaperTradeSession.session_id == session_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"No paper session '{session_id}'.")
    return PaperStatusOut(
        session_id=row.session_id,
        status=row.status,
        portfolio_value=row.current_value,
        cash=row.initial_capital,  # cash not tracked at session level; report initial
        position=0.0,
    )
