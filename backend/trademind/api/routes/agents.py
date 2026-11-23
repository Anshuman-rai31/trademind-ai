"""Agent training and model management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from trademind.agents.manager import AgentManager
from trademind.agents.trainer import TrainConfig
from trademind.api.schemas import ModelInfo, TrainRequest, TrainResponse
from trademind.data.features import FeatureEngineer
from trademind.data.loader import DataLoader
from trademind.data.models import SplitConfig
from trademind.data.splitter import DataSplitter
from trademind.db.database import get_db

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.post("/train", response_model=TrainResponse)
def train_agent(req: TrainRequest, db: Session = Depends(get_db)) -> TrainResponse:
    """Train a PPO or SAC agent on stored data for the given symbol."""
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
    train_result, _artifact = manager.train(
        train_feats, train_prices, val_feats, val_prices, config, req.symbol
    )
    return TrainResponse(
        model_name=req.model_name,
        agent_type=req.agent_type,
        model_path=train_result.model_path,
        best_mean_reward=train_result.best_mean_reward,
    )


@router.get("/models", response_model=list[ModelInfo])
def list_models(db: Session = Depends(get_db)) -> list[ModelInfo]:
    manager = AgentManager(db)
    models = manager.list_models()
    return [
        ModelInfo(
            id=m.id,
            name=m.name,
            agent_type=m.agent_type,
            symbol=m.symbol,
            file_path=m.file_path,
            best_mean_reward=m.best_mean_reward,
        )
        for m in models
    ]
