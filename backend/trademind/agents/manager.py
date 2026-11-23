"""Agent manager: orchestrates training, persists model metadata to SQLite."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from trademind.agents.trainer import PredictResult, TrainConfig, TrainResult, Trainer
from trademind.config import settings
from trademind.db.schema import ModelArtifact
from trademind.utils.logging import get_logger

logger = get_logger(__name__)


class AgentManager:
    """High-level interface tying the :class:`Trainer` to database persistence."""

    def __init__(self, session: Session | None = None, trainer: Trainer | None = None) -> None:
        self._session = session
        self.trainer = trainer or Trainer()

    @property
    def session(self) -> Session:
        if self._session is None:
            from trademind.db.database import db_session

            self._ctx = db_session()
            self._session = self._ctx.__enter__()
        return self._session

    def train(
        self,
        train_features,
        train_prices,
        val_features,
        val_prices,
        config: TrainConfig,
        symbol: str = "ASSET",
    ) -> tuple[TrainResult, ModelArtifact]:
        """Train an agent and record its metadata in the database."""
        result = self.trainer.train(
            train_features, train_prices, val_features, val_prices, config, symbol
        )
        artifact = ModelArtifact(
            name=config.model_name,
            agent_type=config.agent_type,
            symbol=symbol,
            file_path=result.model_path,
            hyperparams={
                "learning_rate": config.learning_rate,
                "total_timesteps": config.total_timesteps,
                **config.hyperparams,
            },
            best_mean_reward=result.best_mean_reward,
        )
        self.session.add(artifact)
        self.session.commit()
        logger.info("Trained %s model '%s' -> %s", config.agent_type, config.model_name, result.model_path)
        return result, artifact

    def list_models(self) -> list[ModelArtifact]:
        """Return all persisted model artifacts, newest first."""
        stmt = select(ModelArtifact).order_by(ModelArtifact.id.desc())
        return list(self.session.execute(stmt).scalars().all())

    def get_model(self, name: str) -> ModelArtifact | None:
        """Fetch a model artifact by name."""
        stmt = select(ModelArtifact).where(ModelArtifact.name == name).order_by(ModelArtifact.id.desc())
        return self.session.execute(stmt).scalars().first()

    def predict(
        self,
        model_name: str,
        features,
        prices,
        symbol: str = "ASSET",
    ) -> PredictResult:
        """Run a stored model over the given data."""
        artifact = self.get_model(model_name)
        if artifact is None:
            raise KeyError(f"No model named '{model_name}' found.")
        return self.trainer.predict(
            model_path=artifact.file_path,
            features=features,
            prices=prices,
            symbol=symbol,
        )
