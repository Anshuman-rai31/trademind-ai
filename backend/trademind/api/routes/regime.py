"""Regime detection API routes.

Endpoints
---------
POST /api/regime/fit
    Fit K-Means and/or Gaussian HMM on a symbol's training window and
    persist the full regime timeline to the ``regime_timelines`` table.

GET  /api/regime/{symbol}/timeline
    Return the stored regime timeline for a symbol and method.

GET  /api/regime/{symbol}/current
    Classify the *current* (latest bar) regime using the stored model.

GET  /api/regime/{symbol}/timeline/range
    Slice of the timeline between two dates.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from trademind.api.schemas_frontend import (
    RegimeFitRequest,
    RegimeTimelineOut,
    RegimeTimelinePoint,
)
from trademind.data.loader import DataLoader
from trademind.db.database import get_db, init_db
from trademind.db.schema import RegimeTimeline
from trademind.regimes.ml_detector import MLRegimeDetector
from trademind.utils.logging import get_logger

router = APIRouter(prefix="/api/regime", tags=["regime"])
logger = get_logger(__name__)

_BARS_PER_YEAR = 252.0


# ---------------------------------------------------------------------------
# POST /api/regime/fit
# ---------------------------------------------------------------------------

@router.post("/fit", response_model=RegimeTimelineOut)
def fit_regime(
    req: RegimeFitRequest, db: Session = Depends(get_db)
) -> RegimeTimelineOut:
    """Fit the ML regime detector on *symbol*'s training window.

    The timeline is persisted to SQLite so subsequent calls to
    ``/api/regime/{symbol}/timeline`` return it without re-fitting.
    Training-window stats are used to normalise features, preventing
    any look-ahead leakage into the validation/test portion.
    """
    init_db()
    loader = DataLoader(db)
    bars = loader.load_symbol(req.symbol)
    if bars.empty:
        raise HTTPException(status_code=404, detail=f"No data for symbol '{req.symbol}'.")

    closes = bars["close"]
    split_idx = int(len(closes) * req.train_ratio)
    if split_idx < 50:
        raise HTTPException(
            status_code=422,
            detail=f"Insufficient training bars ({split_idx}); need ≥ 50.",
        )

    train_closes = closes.iloc[:split_idx]
    full_closes = closes

    detector = MLRegimeDetector(
        method=req.method,
        n_clusters=req.n_clusters,
        random_state=req.random_state,
    )
    detector.fit(train_closes)
    labels: pd.Series = detector.predict(full_closes)

    # Build cluster statistics for the response.
    cluster_stats = _compute_cluster_stats(closes, labels)

    # Timeline as list of {timestamp, label} dicts.
    timeline_dicts = [
        {"timestamp": str(ts.date() if hasattr(ts, "date") else ts), "label": str(lbl)}
        for ts, lbl in labels.items()
    ]

    # Upsert into DB.
    existing = db.execute(
        select(RegimeTimeline).where(
            RegimeTimeline.symbol == req.symbol,
            RegimeTimeline.method == req.method,
        )
    ).scalars().first()

    if existing is not None:
        existing.timeline = timeline_dicts
        existing.cluster_stats = cluster_stats
        existing.n_bars = len(timeline_dicts)
    else:
        db.add(
            RegimeTimeline(
                symbol=req.symbol,
                method=req.method,
                timeline=timeline_dicts,
                cluster_stats=cluster_stats,
                n_bars=len(timeline_dicts),
            )
        )
    db.commit()
    logger.info(
        "Regime timeline fitted: symbol=%s method=%s n_bars=%d",
        req.symbol, req.method, len(timeline_dicts),
    )

    return RegimeTimelineOut(
        symbol=req.symbol,
        method=req.method,
        n_bars=len(timeline_dicts),
        timeline=[RegimeTimelinePoint(**d) for d in timeline_dicts],
        cluster_stats=cluster_stats,
    )


# ---------------------------------------------------------------------------
# GET /api/regime/{symbol}/timeline
# ---------------------------------------------------------------------------

@router.get("/{symbol}/timeline", response_model=RegimeTimelineOut)
def get_timeline(
    symbol: str,
    method: str = "hmm",
    db: Session = Depends(get_db),
) -> RegimeTimelineOut:
    """Return the stored regime timeline for *symbol* and *method*."""
    row = _get_timeline_or_404(symbol, method, db)
    return RegimeTimelineOut(
        symbol=symbol,
        method=method,
        n_bars=row.n_bars,
        timeline=[RegimeTimelinePoint(**d) for d in (row.timeline or [])],
        cluster_stats=row.cluster_stats or {},
    )


# ---------------------------------------------------------------------------
# GET /api/regime/{symbol}/timeline/range
# ---------------------------------------------------------------------------

@router.get("/{symbol}/timeline/range", response_model=RegimeTimelineOut)
def get_timeline_range(
    symbol: str,
    start: str,
    end: str,
    method: str = "hmm",
    db: Session = Depends(get_db),
) -> RegimeTimelineOut:
    """Return a date-range slice of the regime timeline."""
    row = _get_timeline_or_404(symbol, method, db)
    tl = row.timeline or []
    sliced = [
        p for p in tl
        if start <= p.get("timestamp", "") <= end
    ]
    return RegimeTimelineOut(
        symbol=symbol,
        method=method,
        n_bars=len(sliced),
        timeline=[RegimeTimelinePoint(**d) for d in sliced],
        cluster_stats=row.cluster_stats or {},
    )


# ---------------------------------------------------------------------------
# GET /api/regime/{symbol}/current
# ---------------------------------------------------------------------------

@router.get("/{symbol}/current")
def get_current_regime(
    symbol: str,
    method: str = "hmm",
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Return the *current* (latest bar) regime label from the stored timeline."""
    row = _get_timeline_or_404(symbol, method, db)
    tl = row.timeline or []
    if not tl:
        return {"symbol": symbol, "method": method, "label": "unknown", "timestamp": None}
    last = tl[-1]
    return {
        "symbol": symbol,
        "method": method,
        "label": last.get("label", "unknown"),
        "timestamp": last.get("timestamp"),
        "cluster_stats": row.cluster_stats or {},
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_timeline_or_404(symbol: str, method: str, db: Session) -> RegimeTimeline:
    row = db.execute(
        select(RegimeTimeline).where(
            RegimeTimeline.symbol == symbol,
            RegimeTimeline.method == method,
        )
    ).scalars().first()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No regime timeline for symbol='{symbol}' method='{method}'. "
                "Call POST /api/regime/fit first."
            ),
        )
    return row


def _compute_cluster_stats(
    closes: pd.Series,
    labels: pd.Series,
) -> dict[str, object]:
    """Compute descriptive statistics per regime cluster label."""
    lr = np.log(closes / closes.shift(1)).dropna()
    vol20 = lr.rolling(20).std() * np.sqrt(_BARS_PER_YEAR)
    mom21 = lr.rolling(21).sum()

    stats: dict[str, object] = {}
    aligned_labels = labels.reindex(lr.index)
    for lbl in aligned_labels.dropna().unique():
        mask = aligned_labels == lbl
        subset_ret = lr[mask]
        subset_vol = vol20[mask].dropna()
        subset_mom = mom21[mask].dropna()
        stats[str(lbl)] = {
            "count": int(mask.sum()),
            "mean_return": float(subset_ret.mean()) if len(subset_ret) else 0.0,
            "std_return": float(subset_ret.std()) if len(subset_ret) > 1 else 0.0,
            "mean_vol": float(subset_vol.mean()) if len(subset_vol) else 0.0,
            "mean_momentum_21": float(subset_mom.mean()) if len(subset_mom) else 0.0,
        }
    return stats
