"""Training and prediction orchestration for PPO / SAC agents."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from stable_baselines3 import PPO, SAC
from stable_baselines3.common.callbacks import EvalCallback
from stable_baselines3.common.vec_env import DummyVecEnv

from trademind.agents.callbacks import TrainingLogger
from trademind.agents.ppo_agent import create_ppo_model
from trademind.agents.sac_agent import create_sac_model
from trademind.config import settings
from trademind.env.fees import TransactionCostModel
from trademind.env.rewards import LogReturnReward, RewardFunction
from trademind.env.trading_env import TradingEnv
from trademind.utils.seeded import set_seed


@dataclass(frozen=True)
class TrainConfig:
    """Configuration for a single training run."""

    agent_type: Literal["ppo", "sac"] = "ppo"
    total_timesteps: int = 50_000
    seed: int = 42
    learning_rate: float = 3e-4
    eval_freq: int = 5_000
    n_eval_episodes: int = 1
    hyperparams: dict[str, object] = field(default_factory=dict)
    model_name: str = "model"


@dataclass
class TrainResult:
    """Outcome of a training run."""

    model_path: str
    agent_type: str
    train_metrics: dict[str, float]
    best_mean_reward: float | None


@dataclass
class PredictResult:
    """Outcome of running a trained model over a dataset."""

    actions: np.ndarray
    equity_curve: list[float]
    trades: list[dict[str, float]]
    final_value: float
    total_return: float
    metrics: dict[str, float]


class Trainer:
    """Builds environments, trains agents, and runs deterministic predictions."""

    def __init__(
        self,
        cost_model: TransactionCostModel | None = None,
        reward_fn: RewardFunction | None = None,
        lookback_window: int | None = None,
        max_position: float | None = None,
        model_dir: str | Path | None = None,
    ) -> None:
        self.cost_model = cost_model or TransactionCostModel(
            fee_rate=settings.fee_rate, slippage_rate=settings.slippage_rate
        )
        self.reward_fn = reward_fn or LogReturnReward()
        self.lookback_window = lookback_window or settings.lookback_window
        self.max_position = max_position or settings.max_position
        self.model_dir = Path(model_dir or settings.data_dir / "models")
        self.model_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------ #
    def train(
        self,
        train_features: pd.DataFrame,
        train_prices: pd.Series,
        val_features: pd.DataFrame,
        val_prices: pd.Series,
        config: TrainConfig,
        symbol: str = "ASSET",
    ) -> TrainResult:
        """Train a PPO or SAC agent and persist it to disk.

        Normalization statistics are computed from the *training* split only
        and reused for the validation environment, guaranteeing no leakage.
        """
        set_seed(config.seed)

        mean = train_features.mean()
        std = train_features.std()

        train_env = TradingEnv(
            features=train_features,
            prices=train_prices,
            cost_model=self.cost_model,
            reward_fn=LogReturnReward(),
            lookback_window=self.lookback_window,
            max_position=self.max_position,
            normalize_mean=mean,
            normalize_std=std,
            symbol=symbol,
        )
        val_env = TradingEnv(
            features=val_features,
            prices=val_prices,
            cost_model=self.cost_model,
            reward_fn=LogReturnReward(),
            lookback_window=self.lookback_window,
            max_position=self.max_position,
            normalize_mean=mean,
            normalize_std=std,
            symbol=symbol,
        )

        vec_train = DummyVecEnv([lambda: train_env])
        vec_val = DummyVecEnv([lambda: val_env])

        if config.agent_type == "ppo":
            model = create_ppo_model(
                vec_train,
                seed=config.seed,
                learning_rate=config.learning_rate,
                hyperparams=config.hyperparams,
            )
        elif config.agent_type == "sac":
            model = create_sac_model(
                vec_train,
                seed=config.seed,
                learning_rate=config.learning_rate,
                hyperparams=config.hyperparams,
            )
        else:
            raise ValueError(f"Unknown agent_type: {config.agent_type}")

        eval_cb = EvalCallback(
            vec_val,
            best_model_save_path=str(self.model_dir / config.model_name),
            log_path=str(self.model_dir / config.model_name),
            eval_freq=max(config.eval_freq, 1),
            n_eval_episodes=config.n_eval_episodes,
            deterministic=True,
            verbose=0,
        )
        logger_cb = TrainingLogger(log_freq=max(config.eval_freq, 1))

        model.learn(
            total_timesteps=config.total_timesteps,
            callback=[eval_cb, logger_cb],
        )

        model_path = str(self.model_dir / f"{config.model_name}.zip")
        model.save(model_path)

        best_reward: float | None = None
        results_path = self.model_dir / config.model_name / "evaluations.npz"
        if results_path.exists():
            data = np.load(results_path)
            if data["results"].size > 0:
                best_reward = float(np.max(data["results"]))

        return TrainResult(
            model_path=model_path,
            agent_type=config.agent_type,
            train_metrics={"timesteps": float(config.total_timesteps)},
            best_mean_reward=best_reward,
        )

    # ------------------------------------------------------------------ #
    def predict(
        self,
        model_path: str,
        features: pd.DataFrame,
        prices: pd.Series,
        normalize_mean: pd.Series | None = None,
        normalize_std: pd.Series | None = None,
        symbol: str = "ASSET",
    ) -> PredictResult:
        """Run a trained model deterministically over ``features``/``prices``.

        Returns the action sequence, equity curve, trade log and performance
        metrics — all net of fees and slippage.
        """
        if normalize_mean is None:
            normalize_mean = features.mean()
        if normalize_std is None:
            normalize_std = features.std()

        env = TradingEnv(
            features=features,
            prices=prices,
            cost_model=self.cost_model,
            reward_fn=LogReturnReward(),
            lookback_window=self.lookback_window,
            max_position=self.max_position,
            normalize_mean=normalize_mean,
            normalize_std=normalize_std,
            symbol=symbol,
        )

        model = self._load_model(model_path)
        obs, _ = env.reset()
        actions: list[float] = []
        done = False
        while not done:
            action, _ = model.predict(obs, deterministic=True)
            obs, _reward, terminated, truncated, _info = env.step(action)
            actions.append(float(np.asarray(action).flatten()[0]))
            done = terminated or truncated

        from trademind.backtest.metrics import compute_metrics

        equity = env.equity_curve
        trades = [_trade_to_dict(t) for t in env.trade_log]
        metrics = compute_metrics(equity) if equity else {}
        initial = env.portfolio.initial_capital if env.portfolio else settings.initial_capital
        final_value = equity[-1] if equity else initial
        total_return = (final_value / initial) - 1.0 if initial > 0 else 0.0

        return PredictResult(
            actions=np.array(actions, dtype=np.float32),
            equity_curve=equity,
            trades=trades,
            final_value=final_value,
            total_return=total_return,
            metrics=metrics,
        )

    # ------------------------------------------------------------------ #
    def _load_model(self, model_path: str) -> PPO | SAC:
        """Load a saved SB3 model, inferring type from the file name."""
        p = Path(model_path)
        # Try PPO first, then SAC.
        try:
            return PPO.load(p)
        except Exception:
            return SAC.load(p)


def _trade_to_dict(t: object) -> dict[str, float]:
    """Serialise a TradeResult dataclass to a plain dict for JSON storage."""
    direction = getattr(t, "direction", 0)
    return {
        "symbol": getattr(t, "symbol"),
        "direction": direction,
        "side": "buy" if direction > 0 else "sell" if direction < 0 else "hold",
        "shares_traded": getattr(t, "shares_traded"),
        "execution_price": getattr(t, "execution_price"),
        "notional": getattr(t, "notional"),
        "fee": getattr(t, "cost").fee,
        "slippage": getattr(t, "cost").slippage,
        "total_cost": getattr(t, "cost").total,
    }
