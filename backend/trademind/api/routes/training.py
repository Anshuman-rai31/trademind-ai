"""Walk-forward training and baseline comparison routes.

Endpoints
---------
POST /api/training/walk-forward
    Kick off a walk-forward training job (synchronous, runs to completion).
    Returns the job summary. For async execution wrap in a task queue.

GET  /api/training/{job_id}
    Return job status and aggregate metrics for a completed job.

GET  /api/training/{job_id}/reward-curves
    Return the per-fold reward curves (list of [[timestep, reward]] pairs).

POST /api/training/baselines
    Evaluate buy-and-hold and MA-crossover on the same data and costs.

GET  /api/training/jobs
    List all walk-forward jobs (newest first).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from trademind.agents.baselines import BuyAndHold, MovingAverageCrossover
from trademind.agents.walk_forward import WalkForwardConfig, WalkForwardRunner
from trademind.api.schemas import (
    BaselineRequest,
    BaselineResultOut,
    FoldResultOut,
    RewardCurvesOut,
    WalkForwardJobDetailOut,
    WalkForwardJobOut,
    WalkForwardRequest,
)
from trademind.data.features import FeatureEngineer
from trademind.data.loader import DataLoader
from trademind.db.database import get_db, init_db
from trademind.db.schema import TrainingJob, TrainingJobFold
from trademind.env.fees import TransactionCostModel
from trademind.utils.logging import get_logger

router = APIRouter(prefix="/api/training", tags=["training"])
logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# POST /api/training/walk-forward
# ---------------------------------------------------------------------------

@router.post("/walk-forward", response_model=WalkForwardJobOut)
def run_walk_forward(
    req: WalkForwardRequest, db: Session = Depends(get_db)
) -> WalkForwardJobOut:
    """Run a walk-forward training job and persist results.

    This endpoint runs synchronously — the request blocks until all folds
    and seeds are complete. For long runs (large ``total_timesteps``),
    consider wrapping in a background task.
    """
    init_db()

    # Load and engineer features.
    loader = DataLoader(db)
    bars = loader.load_symbol(req.symbol)
    if bars.empty:
        raise HTTPException(status_code=404, detail=f"No data for symbol '{req.symbol}'.")

    engineer = FeatureEngineer()
    fm = engineer.transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)

    # Build config.
    cfg = WalkForwardConfig(
        agent_type=req.agent_type,  # type: ignore[arg-type]
        symbol=req.symbol,
        total_timesteps=req.total_timesteps,
        n_seeds=req.n_seeds,
        train_bars=req.train_bars,
        val_bars=req.val_bars,
        test_bars=req.test_bars,
        step_bars=req.step_bars,
        fee_rate=req.fee_rate,
        slippage_rate=req.slippage_rate,
        lookback_window=req.lookback_window,
        learning_rate=req.learning_rate,
        seeds=req.seeds,
    )

    job_id = uuid.uuid4().hex[:12]

    # Create job record (status = running).
    job_row = TrainingJob(
        job_id=job_id,
        symbol=req.symbol,
        agent_type=req.agent_type,
        status="running",
        n_seeds=len(cfg.effective_seeds),
        total_timesteps=req.total_timesteps,
        config_json=req.model_dump(),
    )
    db.add(job_row)
    db.commit()

    try:
        runner = WalkForwardRunner(cfg)
        result = runner.run(features, prices, job_id=job_id)

        # Persist fold results.
        for fr in result.fold_results:
            fold_row = TrainingJobFold(
                job_id=job_row.id,
                fold_idx=fr.fold_idx,
                seed=fr.seed,
                agent_type=fr.agent_type,
                model_path=fr.model_path,
                train_start=str(fr.train_start.date()),
                train_end=str(fr.train_end.date()),
                val_end=str(fr.val_end.date()),
                test_end=str(fr.test_end.date()),
                best_val_reward=fr.best_val_reward,
                test_metrics=fr.test_metrics,
                reward_curve=fr.reward_curve,
                status="completed",
            )
            db.add(fold_row)

        job_row.status = "completed"
        job_row.n_folds = result.n_folds
        job_row.summary = {
            "mean_metrics": result.mean_metrics,
            "std_metrics": result.std_metrics,
        }
        db.commit()

    except Exception as exc:
        logger.exception("Walk-forward job %s failed", job_id)
        job_row.status = "failed"
        job_row.error_msg = str(exc)
        db.commit()
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return WalkForwardJobOut(
        job_id=job_id,
        symbol=req.symbol,
        agent_type=req.agent_type,
        status="completed",
        n_folds=result.n_folds,
        n_seeds=result.n_seeds,
        mean_metrics=result.mean_metrics,
        std_metrics=result.std_metrics,
        fold_count_completed=len(result.fold_results),
    )


# ---------------------------------------------------------------------------
# GET /api/training/jobs
# ---------------------------------------------------------------------------

@router.get("/jobs", response_model=list[WalkForwardJobOut])
def list_jobs(db: Session = Depends(get_db)) -> list[WalkForwardJobOut]:
    """List all walk-forward jobs, newest first."""
    rows = db.execute(
        select(TrainingJob).order_by(TrainingJob.id.desc())
    ).scalars().all()
    return [
        WalkForwardJobOut(
            job_id=r.job_id,
            symbol=r.symbol,
            agent_type=r.agent_type,
            status=r.status,
            n_folds=r.n_folds,
            n_seeds=r.n_seeds,
            mean_metrics=(r.summary or {}).get("mean_metrics", {}),
            std_metrics=(r.summary or {}).get("std_metrics", {}),
            fold_count_completed=_count_completed_folds(db, r.id),
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# GET /api/training/{job_id}
# ---------------------------------------------------------------------------

@router.get("/{job_id}", response_model=WalkForwardJobDetailOut)
def get_job(job_id: str, db: Session = Depends(get_db)) -> WalkForwardJobDetailOut:
    """Return full details for a walk-forward job, including all fold results."""
    row = _get_job_or_404(job_id, db)
    folds = _load_folds(row.id, db)
    return WalkForwardJobDetailOut(
        job_id=row.job_id,
        symbol=row.symbol,
        agent_type=row.agent_type,
        status=row.status,
        n_folds=row.n_folds,
        n_seeds=row.n_seeds,
        mean_metrics=(row.summary or {}).get("mean_metrics", {}),
        std_metrics=(row.summary or {}).get("std_metrics", {}),
        fold_count_completed=len(folds),
        folds=[
            FoldResultOut(
                fold_idx=f.fold_idx,
                seed=f.seed,
                agent_type=f.agent_type,
                train_start=f.train_start or "",
                train_end=f.train_end or "",
                val_end=f.val_end or "",
                test_end=f.test_end or "",
                model_path=f.model_path or "",
                best_val_reward=f.best_val_reward,
                test_metrics=f.test_metrics or {},
                n_reward_curve_points=len(f.reward_curve or []),
            )
            for f in folds
        ],
    )


# ---------------------------------------------------------------------------
# GET /api/training/{job_id}/reward-curves
# ---------------------------------------------------------------------------

@router.get("/{job_id}/reward-curves", response_model=RewardCurvesOut)
def get_reward_curves(job_id: str, db: Session = Depends(get_db)) -> RewardCurvesOut:
    """Return the reward curves for all fold × seed combinations in a job."""
    row = _get_job_or_404(job_id, db)
    folds = _load_folds(row.id, db)
    return RewardCurvesOut(
        job_id=job_id,
        folds=[
            {
                "fold_idx": f.fold_idx,
                "seed": f.seed,
                "agent_type": f.agent_type,
                "curve": f.reward_curve or [],
            }
            for f in folds
        ],
    )


# ---------------------------------------------------------------------------
# POST /api/training/baselines
# ---------------------------------------------------------------------------

@router.post("/baselines", response_model=list[BaselineResultOut])
def run_baselines(
    req: BaselineRequest, db: Session = Depends(get_db)
) -> list[BaselineResultOut]:
    """Evaluate buy-and-hold and MA-crossover on stored data.

    Both baselines use the same fee/slippage rates as the request specifies,
    so results are directly comparable to RL agents trained under the same
    cost model.
    """
    loader = DataLoader(db)
    bars = loader.load_symbol(req.symbol)
    if bars.empty:
        raise HTTPException(status_code=404, detail=f"No data for symbol '{req.symbol}'.")

    engineer = FeatureEngineer()
    fm = engineer.transform(bars, include_target=False)
    features = fm.features
    prices = bars["close"].reindex(features.index)
    norm_mean = features.mean()
    norm_std = features.std()

    cost_model = TransactionCostModel(
        fee_rate=req.fee_rate, slippage_rate=req.slippage_rate
    )
    symbol = req.symbol

    results: list[BaselineResultOut] = []

    # --- Buy and Hold ---
    try:
        bah = BuyAndHold(
            cost_model=cost_model,
            initial_capital=req.initial_capital,
            max_position=req.max_position,
        )
        bah_result = bah.run(
            features, prices,
            normalize_mean=norm_mean, normalize_std=norm_std,
            symbol=symbol, lookback_window=req.lookback_window,
        )
        results.append(BaselineResultOut(**bah_result.as_dict()))
    except Exception as exc:
        logger.warning("BuyAndHold failed: %s", exc)

    # --- Moving Average Crossover ---
    try:
        mac = MovingAverageCrossover(
            fast_window=req.fast_window,
            slow_window=req.slow_window,
            cost_model=cost_model,
            initial_capital=req.initial_capital,
            max_position=req.max_position,
        )
        mac_result = mac.run(
            features, prices,
            normalize_mean=norm_mean, normalize_std=norm_std,
            symbol=symbol, lookback_window=req.lookback_window,
        )
        results.append(BaselineResultOut(**mac_result.as_dict()))
    except Exception as exc:
        logger.warning("MA Crossover failed: %s", exc)

    return results


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_job_or_404(job_id: str, db: Session) -> TrainingJob:
    row = db.execute(
        select(TrainingJob).where(TrainingJob.job_id == job_id)
    ).scalars().first()
    if row is None:
        raise HTTPException(status_code=404, detail=f"No training job '{job_id}'.")
    return row


def _load_folds(job_pk: int, db: Session) -> list[TrainingJobFold]:
    return list(
        db.execute(
            select(TrainingJobFold)
            .where(TrainingJobFold.job_id == job_pk)
            .order_by(TrainingJobFold.fold_idx, TrainingJobFold.seed)
        ).scalars().all()
    )


def _count_completed_folds(db: Session, job_pk: int) -> int:
    return db.execute(
        select(TrainingJobFold)
        .where(
            TrainingJobFold.job_id == job_pk,
            TrainingJobFold.status == "completed",
        )
    ).scalars().all().__len__()
