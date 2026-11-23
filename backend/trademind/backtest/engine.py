"""Backtesting engine: orchestrates data -> features -> split -> train -> test."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd
from sqlalchemy.orm import Session

from trademind.agents.trainer import PredictResult, TrainConfig, Trainer
from trademind.backtest.metrics import compute_metrics, compute_trade_stats
from trademind.config import settings
from trademind.data.features import FeatureEngineer
from trademind.data.loader import DataLoader
from trademind.data.models import SplitConfig, SplitResult
from trademind.data.splitter import DataSplitter
from trademind.db.schema import BacktestResult as BacktestResultRow
from trademind.env.fees import TransactionCostModel
from trademind.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass(frozen=True)
class BacktestConfig:
    """Full configuration for an end-to-end backtest."""

    agent_type: Literal["ppo", "sac"] = "ppo"
    symbol: str = "AAPL"
    total_timesteps: int = 50_000
    seed: int = 42
    learning_rate: float = 3e-4
    split: SplitConfig = field(default_factory=SplitConfig)
    bars_per_year: int = 252
    fee_rate: float = 0.001
    slippage_rate: float = 0.0005
    lookback_window: int = 20
    max_position: float = 1.0
    model_name: str = "backtest_model"


@dataclass
class BacktestResult:
    """The full result of a backtest run."""

    session_id: str
    agent_type: str
    symbol: str
    metrics: dict[str, float]
    equity_curve: list[float]
    trades: list[dict[str, float]]
    split_sizes: tuple[int, int, int]
    train_reward: float | None


class BacktestEngine:
    """Runs the complete research backtest pipeline and persists results."""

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

    def run(self, config: BacktestConfig) -> BacktestResult:
        """Execute the full backtest: load, feature, split, train, evaluate."""
        session_id = uuid.uuid4().hex[:12]
        logger.info("Starting backtest session=%s symbol=%s", session_id, config.symbol)

        # 1. Load data.
        loader = DataLoader(self.session)
        bars = loader.load_symbol(config.symbol)
        if bars.empty:
            raise ValueError(f"No data found for symbol '{config.symbol}'.")

        # 2. Engineer features (causal, no leakage).
        engineer = FeatureEngineer()
        feature_matrix = engineer.transform(bars, include_target=False)

        # 3. Chronological split (train / val / test).
        splitter = DataSplitter(config.split)
        split = splitter.split(feature_matrix.features)

        # Align prices to each split's feature index.
        prices = bars["close"]
        train_feats, val_feats, test_feats = split.train, split.validation, split.test
        train_prices = prices.reindex(train_feats.index).dropna()
        val_prices = prices.reindex(val_feats.index).dropna()
        test_prices = prices.reindex(test_feats.index).dropna()
        # Re-align features to non-NaN price indices.
        train_feats = train_feats.loc[train_prices.index]
        val_feats = val_feats.loc[val_prices.index]
        test_feats = test_feats.loc[test_prices.index]

        # 4. Train on train split, validate on val split.
        train_config = TrainConfig(
            agent_type=config.agent_type,
            total_timesteps=config.total_timesteps,
            seed=config.seed,
            learning_rate=config.learning_rate,
            model_name=config.model_name,
        )
        train_result, _artifact = self._train(
            train_feats, train_prices, val_feats, val_prices, train_config, config.symbol
        )

        # 5. Predict on test split (net of fees & slippage).
        predict = self.trainer.predict(
            model_path=train_result.model_path,
            features=test_feats,
            prices=test_prices,
            normalize_mean=train_feats.mean(),
            normalize_std=train_feats.std(),
            symbol=config.symbol,
        )

        # 6. Compute metrics on the test equity curve.
        perf = compute_metrics(predict.equity_curve, bars_per_year=config.bars_per_year)
        trade_stats = compute_trade_stats(predict.trades)
        metrics = {**perf, **trade_stats}

        result = BacktestResult(
            session_id=session_id,
            agent_type=config.agent_type,
            symbol=config.symbol,
            metrics=metrics,
            equity_curve=predict.equity_curve,
            trades=predict.trades,
            split_sizes=split.sizes,
            train_reward=train_result.best_mean_reward,
        )

        # 7. Persist.
        self.session.add(
            BacktestResultRow(
                session_id=session_id,
                agent_type=config.agent_type,
                symbol=config.symbol,
                metrics=metrics,
                equity_curve=predict.equity_curve,
                trades=predict.trades,
            )
        )
        self.session.commit()
        logger.info("Backtest complete session=%s total_return=%.4f", session_id, metrics.get("total_return", 0))
        return result

    def _train(self, train_feats, train_prices, val_feats, val_prices, config, symbol):
        from trademind.agents.manager import AgentManager

        manager = AgentManager(self.session, self.trainer)
        return manager.train(train_feats, train_prices, val_feats, val_prices, config, symbol)
