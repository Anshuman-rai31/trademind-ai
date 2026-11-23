"""Data ingestion and retrieval routes."""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from trademind.api.schemas import CandleOut, IngestResponse, SyntheticDataRequest, SymbolList
from trademind.data.ingestor import Ingestor, generate_synthetic_candles
from trademind.data.loader import DataLoader
from trademind.db.database import get_db, init_db

router = APIRouter(prefix="/api/data", tags=["data"])


@router.post("/ingest/synthetic", response_model=IngestResponse)
def ingest_synthetic(req: SyntheticDataRequest, db: Session = Depends(get_db)) -> IngestResponse:
    """Generate synthetic OHLCV data and persist it for the given symbol."""
    init_db()
    df = generate_synthetic_candles(
        symbol=req.symbol,
        n_bars=req.n_bars,
        start_price=req.start_price,
        mu=req.mu,
        sigma=req.sigma,
        seed=req.seed,
        start_date=req.start_date,
    )
    ingestor = Ingestor(db)
    count = ingestor.ingest_dataframe(df, req.symbol)
    return IngestResponse(symbol=req.symbol, rows_ingested=count)


@router.post("/ingest/csv", response_model=IngestResponse)
async def ingest_csv(
    symbol: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> IngestResponse:
    """Upload an OHLCV CSV file and persist it for the given symbol."""
    init_db()
    suffix = Path(file.filename or "data.csv").suffix or ".csv"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name
    try:
        ingestor = Ingestor(db)
        count = ingestor.load_csv(tmp_path, symbol=symbol)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        Path(tmp_path).unlink(missing_ok=True)
    return IngestResponse(symbol=symbol, rows_ingested=count)


@router.get("/symbols", response_model=SymbolList)
def list_symbols(db: Session = Depends(get_db)) -> SymbolList:
    loader = DataLoader(db)
    return SymbolList(symbols=loader.list_symbols())


@router.get("/{symbol}", response_model=list[CandleOut])
def get_symbol_data(
    symbol: str,
    start: str | None = None,
    end: str | None = None,
    limit: int = 5000,
    db: Session = Depends(get_db),
) -> list[CandleOut]:
    loader = DataLoader(db)
    df = loader.load_symbol(symbol, start=start, end=end)
    if df.empty:
        raise HTTPException(status_code=404, detail=f"No data for symbol '{symbol}'.")
    df = df.tail(limit)
    return [
        CandleOut(
            timestamp=str(idx),
            open=float(row["open"]),
            high=float(row["high"]),
            low=float(row["low"]),
            close=float(row["close"]),
            volume=float(row["volume"]),
        )
        for idx, row in df.iterrows()
    ]
